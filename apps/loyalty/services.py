import datetime
from django.db.models import Sum, Count, Max, Avg
from django.db.models.functions import TruncDate, ExtractHour, ExtractWeekDay
from django.utils import timezone

from .models import StampHistory, Reward, LoyaltyCard


def get_daily_activity_series(program, start_date, end_date, days):
    """
    Optimisé : Récupère les métriques journalières pour le graphique en 3 requêtes SQL
    groupées avec TruncDate au lieu de (3 x jours) requêtes séquentielles.
    """
    # 1. Tampons groupés par jour
    stamps_qs = (
        StampHistory.objects.filter(card__program=program, stamped_at__gte=start_date, stamped_at__lte=end_date)
        .annotate(day=TruncDate('stamped_at'))
        .values('day')
        .annotate(total=Count('id'))
    )
    stamps_by_day = {item['day']: item['total'] for item in stamps_qs}

    # 2. Nouvelles cartes créées par jour
    cards_qs = (
        LoyaltyCard.objects.filter(program=program, created_at__gte=start_date, created_at__lte=end_date)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Count('id'))
    )
    cards_by_day = {item['day']: item['total'] for item in cards_qs}

    # 3. Récompenses débloquées par jour
    rewards_qs = (
        Reward.objects.filter(card__program=program, unlocked_at__gte=start_date, unlocked_at__lte=end_date)
        .annotate(day=TruncDate('unlocked_at'))
        .values('day')
        .annotate(total=Count('id'))
    )
    rewards_by_day = {item['day']: item['total'] for item in rewards_qs}

    daily_activity = []
    now = timezone.now()
    for i in range(days - 1, -1, -1):
        target_date = (now - datetime.timedelta(days=i)).date()
        daily_activity.append({
            'date': target_date.strftime('%d/%m'),
            'stamps': stamps_by_day.get(target_date, 0),
            'new_clients': cards_by_day.get(target_date, 0),
            'rewards': rewards_by_day.get(target_date, 0),
        })

    return daily_activity


def get_program_analytics(program, start_date, end_date, days):
    """Calcule l'ensemble des analyses pour un programme donné."""
    now = timezone.now()
    prev_start_date = start_date - datetime.timedelta(days=days)

    cards = program.cards.all()
    total_customers = cards.count()

    # Croissance des nouveaux clients
    new_clients_current = cards.filter(created_at__gte=start_date).count()
    new_clients_prev = cards.filter(created_at__range=(prev_start_date, start_date)).count()
    if new_clients_prev > 0:
        new_clients_diff = ((new_clients_current - new_clients_prev) / new_clients_prev) * 100
    else:
        new_clients_diff = 100 if new_clients_current > 0 else 0

    total_transactions = StampHistory.objects.filter(card__program=program, stamped_at__gte=start_date).count()
    rewards_count = Reward.objects.filter(card__program=program, unlocked_at__gte=start_date).count()

    # Segmentation client
    card_activity = StampHistory.objects.filter(card__program=program).values('card').annotate(last_activity=Max('stamped_at'))
    last_activity_map = {item['card']: item['last_activity'] for item in card_activity}

    segments = {'active': [], 'hibernating': [], 'inactive': [], 'lost': []}
    for card in cards:
        last_date = last_activity_map.get(card.id)
        if not last_date:
            segments['lost'].append(card)
            continue
        diff_days = (now - last_date).days
        if diff_days < 7:
            segments['active'].append(card)
        elif diff_days < 30:
            segments['hibernating'].append(card)
        elif diff_days < 90:
            segments['inactive'].append(card)
        else:
            segments['lost'].append(card)

    segment_counts = {k: len(v) for k, v in segments.items()}
    segment_total = sum(segment_counts.values()) or 1
    segments_pct = {k: (v / segment_total) * 100 for k, v in segment_counts.items()}

    # Points & Métriques avancées
    total_points_period = StampHistory.objects.filter(
        card__program=program, stamped_at__gte=start_date
    ).aggregate(total=Sum('amount'))['total'] or 0

    avg_points_client = round(float(total_points_period) / total_customers, 1) if total_customers > 0 else 0
    points_accumulated = StampHistory.objects.filter(card__program=program).aggregate(total=Sum('amount'))['total'] or 0

    cards_with_reward = cards.annotate(num_rewards=Count('rewards')).filter(num_rewards__gt=0).count()
    completion_rate = round((cards_with_reward / total_customers * 100), 1) if total_customers > 0 else 0

    # Délai moyen de récompense
    reward_records = Reward.objects.filter(card__program=program).select_related('card')
    if reward_records.exists():
        time_diffs = [(r.unlocked_at - r.card.created_at).total_seconds() for r in reward_records]
        avg_reward_time = round(sum(time_diffs) / len(time_diffs) / 86400, 1)
    else:
        avg_reward_time = 0

    # Graphiques d'activité
    daily_activity = get_daily_activity_series(program, start_date, end_date, days)

    # Heures d'affluence
    hourly = (
        StampHistory.objects.filter(card__program=program, stamped_at__gte=start_date)
        .annotate(hour=ExtractHour('stamped_at'))
        .values('hour')
        .annotate(count=Count('id'))
        .order_by('hour')
    )
    hour_data = [0] * 24
    for h in hourly:
        if h['hour'] is not None:
            hour_data[h['hour']] = h['count']

    # Jours d'affluence (Django 1=Dimanche, 2=Lundi...)
    daily_dist = (
        StampHistory.objects.filter(card__program=program, stamped_at__gte=start_date)
        .annotate(weekday=ExtractWeekDay('stamped_at'))
        .values('weekday')
        .annotate(count=Count('id'))
        .order_by('weekday')
    )
    weekday_data = [0] * 7
    for d in daily_dist:
        if d['weekday'] is not None:
            weekday_data[d['weekday'] - 1] = d['count']

    # Top 10 clients
    top_clients = cards.order_by('-balance')[:10]

    return {
        'total_customers': total_customers,
        'new_clients_current': new_clients_current,
        'new_clients_diff': round(new_clients_diff, 1),
        'total_transactions': total_transactions,
        'rewards_count': rewards_count,
        'segments': segments,
        'segment_counts': segment_counts,
        'segments_pct': segments_pct,
        'avg_points_client': avg_points_client,
        'points_accumulated': points_accumulated,
        'completion_rate': completion_rate,
        'avg_reward_time': avg_reward_time,
        'daily_activity': daily_activity,
        'hour_data': hour_data,
        'weekday_data': weekday_data,
        'top_clients': top_clients,
    }
