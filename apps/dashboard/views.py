from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Count, Sum, Avg, Q
from django.conf import settings as django_settings
from django.utils import timezone
import os
import datetime

from apps.loyalty.models import CURRENCY_CHOICES, LoyaltyProgram, LoyaltyCard, StampHistory, Reward
from apps.loyalty.membership import approve_membership, reject_membership, revoke_membership
from apps.loyalty.services import get_program_analytics
from apps.accounts.models import MerchantProfile
from apps.accounts.decorators import merchant_admin_required
from apps.dashboard.utils import get_current_program, SESSION_PROGRAM_KEY
from apps.billing.views import billing, billing_checkout, billing_success, billing_cancel
from apps.billing.decorators import subscription_required, subscription_read_only

# Modular view imports
from .views_account import account, help_page
from .views_admin import (
    staff_member_required,
    super_admin_overview,
    admin_marchands,
    admin_marchand_detail,
    admin_devises,
    admin_logs,
    admin_integrations,
    admin_abonnements,
    admin_parametres,
)


def _merchant_context(request):
    merchant = request.user.merchant_profile
    program, programs = get_current_program(request, merchant)
    return merchant, program, programs


@login_required
@subscription_read_only
def overview(request):
    merchant, program, programs = _merchant_context(request)

    # Check if onboarding is needed for new merchants
    from apps.accounts.models_onboarding import OnboardingProgress
    progress, created = OnboardingProgress.objects.get_or_create(merchant=merchant)
    
    # Redirect to onboarding if not completed and merchant is new (no cards yet)
    # TEMPORAIREMENT DÉSACTIVÉ - La redirection forcée vers l'onboarding est désactivée pour permettre l'accès libre au tableau de bord.
    # if progress.percentage < 100 and (not program or program.cards.count() == 0):
    #     return redirect('dashboard:onboarding')

    stats = {
        'total_customers': 0,
        'transactions_today': 0,
        'stamps_today': 0,
        'rewards_today': 0,
    }
    daily_transactions = []
    recent_cards = []
    
    if program:
        cards = program.cards.all()
        now = timezone.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        # 1. Top Metrics
        total_customers = cards.count()
        
        today_history = StampHistory.objects.filter(
            card__program=program,
            stamped_at__gte=today_start
        )
        transactions_today = today_history.count()
        stamps_today = today_history.aggregate(total=Sum('amount'))['total'] or 0
        
        rewards_today = Reward.objects.filter(
            card__program=program,
            unlocked_at__gte=today_start
        ).count()

        stats = {
            'total_customers': total_customers,
            'transactions_today': transactions_today,
            'stamps_today': stamps_today,
            'rewards_today': rewards_today,
        }

        # 2. Activity Lists
        daily_transactions = today_history.select_related('card').order_by('-stamped_at')[:10]
        recent_cards = cards.order_by('-created_at')[:5]

    return render(request, 'dashboard/overview.html', {
        'program': program,
        'merchant': merchant,
        'stats': stats,
        'daily_transactions': daily_transactions,
        'recent_cards': recent_cards,
    })


@login_required
@subscription_read_only
def customers(request):
    merchant, program, programs = _merchant_context(request)

    cards = []
    total_customers = 0
    avg_stamps = 0
    ready_rewards_count = 0
    pending_rewards = []
    pending_cards = []
    status_filter = request.GET.get('status', 'approved')

    pending_cards = LoyaltyCard.objects.filter(
        program__merchant=merchant,
        membership_status='pending',
        is_deleted=False,
    ).select_related('program').order_by('-created_at')

    if program:
        cards_qs = program.cards.filter(is_deleted=False).select_related('program').prefetch_related('rewards')
        if status_filter == 'pending':
            cards = pending_cards.filter(program=program)
        elif status_filter == 'all':
            cards = cards_qs.order_by('-created_at')
        else:
            cards = cards_qs.filter(membership_status='approved').order_by('-created_at')

        total_customers = cards_qs.filter(membership_status='approved').count()

        approved_cards = cards_qs.filter(membership_status='approved')
        avg_stamps_agg = approved_cards.aggregate(avg=Avg('balance'))['avg']
        avg_stamps = round(float(avg_stamps_agg), 1) if avg_stamps_agg is not None else 0

        ready_rewards_count = sum(1 for card in approved_cards if card.is_reward_ready)

        pending_rewards = Reward.objects.filter(
            card__program=program, redeemed=False
        ).select_related('card')

    return render(request, 'dashboard/customers.html', {
        'program': program,
        'cards': cards,
        'total_customers': total_customers,
        'avg_stamps': avg_stamps,
        'ready_rewards_count': ready_rewards_count,
        'pending_rewards': pending_rewards,
        'pending_cards': pending_cards,
        'status_filter': status_filter,
        'pending_count': pending_cards.count(),
    })


@login_required
@require_POST
@subscription_required
def approve_membership_view(request, token):
    merchant = request.user.merchant_profile
    card = get_object_or_404(
        LoyaltyCard,
        qr_token=token,
        program__merchant=merchant,
        is_deleted=False,
    )
    approve_membership(card, request.user)
    messages.success(request, f"Adhésion de {card.customer_name} approuvée.")
    return redirect(request.POST.get('next') or 'dashboard:customers')


@login_required
@require_POST
@subscription_required
def reject_membership_view(request, token):
    merchant = request.user.merchant_profile
    card = get_object_or_404(
        LoyaltyCard,
        qr_token=token,
        program__merchant=merchant,
        is_deleted=False,
    )
    reject_membership(card)
    messages.success(request, f"Demande de {card.customer_name} refusée.")
    return redirect(request.POST.get('next') or 'dashboard:customers')


@login_required
@require_POST
@subscription_required
def revoke_membership_view(request, token):
    merchant = request.user.merchant_profile
    card = get_object_or_404(
        LoyaltyCard,
        qr_token=token,
        program__merchant=merchant,
        is_deleted=False,
    )
    revoke_membership(card)
    messages.success(request, f"Adhésion de {card.customer_name} révoquée.")
    return redirect(request.POST.get('next') or 'dashboard:customers')


@login_required
def scanner(request):
    return redirect('loyalty:stamp_scanner')


@login_required
@subscription_read_only
def stats(request):
    merchant, program, programs = _merchant_context(request)
    
    if not program:
        return render(request, 'dashboard/stats.html', {'program': None})
    
    now = timezone.now()
    period = request.GET.get('period', '30')
    start_str = request.GET.get('start')
    end_str = request.GET.get('end')
    
    # Define period delta
    if period == '1': # Aujourd'hui
        days = 1
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == '7':
        days = 7
        start_date = now - datetime.timedelta(days=7)
    elif period == '90':
        days = 90
        start_date = now - datetime.timedelta(days=90)
    elif period == '365':
        days = 365
        start_date = now - datetime.timedelta(days=365)
    elif period == 'custom' and start_str and end_str:
        try:
            start_date = datetime.datetime.strptime(start_str, '%Y-%m-%d')
            end_date = datetime.datetime.strptime(end_str, '%Y-%m-%d')
            if django_settings.USE_TZ:
                start_date = timezone.make_aware(start_date)
                end_date = timezone.make_aware(end_date.replace(hour=23, minute=59, second=59))
            days = (end_date - start_date).days + 1
            now = end_date
        except ValueError:
            days = 30
            start_date = now - datetime.timedelta(days=30)
            period = '30'
    else:
        days = 30
        period = '30'
        start_date = now - datetime.timedelta(days=30)

    end_date = now if period != 'custom' else end_date

    analytics = get_program_analytics(program, start_date, end_date, days)

    context = {
        'program': program,
        'period': period,
        'segment_members': analytics['segments'],
        'segments': analytics['segment_counts'],
        'cards_with_reward_count': analytics['completion_rate'],
        **analytics,
    }
    
    return render(request, 'dashboard/stats.html', context)


@login_required
@subscription_read_only
def transactions(request):
    merchant, program, programs = _merchant_context(request)

    if not program:
        return render(request, 'dashboard/transactions.html', {'program': None})

    # Date navigation
    date_str = request.GET.get('date')
    try:
        current_date = datetime.date.fromisoformat(date_str) if date_str else timezone.localdate()
    except (ValueError, TypeError):
        current_date = timezone.localdate()

    prev_date = current_date - datetime.timedelta(days=1)
    next_date = current_date + datetime.timedelta(days=1)
    today = timezone.localdate()

    # Get all transactions for the selected day
    day_start = timezone.make_aware(datetime.datetime.combine(current_date, datetime.time.min))
    day_end   = timezone.make_aware(datetime.datetime.combine(current_date, datetime.time.max))

    all_txs = StampHistory.objects.filter(
        card__program=program,
        stamped_at__range=(day_start, day_end)
    ).select_related('card').order_by('-stamped_at')

    # Filter tab
    tx_filter = request.GET.get('filter', 'all')
    if tx_filter == 'stamps':
        transactions_qs = all_txs.filter(amount__gt=0)
    elif tx_filter == 'rewards':
        transactions_qs = all_txs.filter(amount=0)
    else:
        transactions_qs = all_txs

    # Daily stats
    total_transactions = all_txs.count()
    stamps_given = all_txs.filter(amount__gt=0).count()
    rewards_redeemed = Reward.objects.filter(
        card__program=program,
        redeemed_at__range=(day_start, day_end)
    ).count()

    return render(request, 'dashboard/transactions.html', {
        'program': program,
        'transactions': transactions_qs,
        'current_date': current_date,
        'prev_date': prev_date,
        'next_date': next_date,
        'today': today,
        'tx_filter': tx_filter,
        'total_transactions': total_transactions,
        'stamps_given': stamps_given,
        'rewards_redeemed': rewards_redeemed,
    })


@login_required
def notifications(request):
    merchant, program, programs = _merchant_context(request)
    
    if not program:
        return render(request, 'dashboard/notifications.html', {'program': None})
    
    pending_rewards = Reward.objects.filter(
        card__program=program, redeemed=False
    ).select_related('card').order_by('-unlocked_at')
    
    return render(request, 'dashboard/notifications.html', {
        'program': program,
        'pending_rewards': pending_rewards,
    })


def _normalize_hex_color(value, fallback='#3b82f6'):
    if not value:
        return fallback
    v = value.strip().lstrip('#')
    if len(v) == 3:
        v = ''.join(c * 2 for c in v)
    if len(v) == 6 and all(c in '0123456789abcdefABCDEF' for c in v):
        return f'#{v.lower()}'
    return fallback


@login_required
@merchant_admin_required
def merchant_settings(request):
    merchant, program, programs = _merchant_context(request)

    def settings_redirect(tab):
        url = f"{request.path}?tab={tab}"
        if program:
            url += f"&program={program.id}"
        return redirect(url)
    
    if request.method == 'POST':
        form_type = request.POST.get('form_type')
        
        if form_type == 'commerce':
            merchant.business_name = request.POST.get('business_name')
            new_slug = request.POST.get('slug', '').strip()
            
            # Generate slug from business_name if not provided
            if not new_slug:
                from django.utils.text import slugify
                new_slug = slugify(merchant.business_name)
            
            # Check if slug is unique
            base_slug = new_slug
            counter = 1
            while MerchantProfile.objects.filter(slug=new_slug).exclude(id=merchant.id).exists():
                new_slug = f"{base_slug}-{counter}"
                counter += 1
            
            merchant.slug = new_slug

            if request.POST.get('delete_logo') == '1':
                if merchant.logo:
                    merchant.logo.delete(save=False)
                merchant.logo = None

            elif 'logo' in request.FILES:
                merchant.logo = request.FILES['logo']

            merchant.save()

            return settings_redirect('commerce')

        elif form_type == 'membership':
            merchant.require_membership_approval = request.POST.get('require_membership_approval') == 'on'
            merchant.save(update_fields=['require_membership_approval'])
            messages.success(request, "Paramètres d'adhésion mis à jour.")
            return settings_redirect('partage')
            
        elif form_type == 'programme' and program:
            program.reward_description = request.POST.get('reward_description')
            currency = request.POST.get('currency', 'XOF')
            valid_codes = {code for code, _ in CURRENCY_CHOICES}
            if currency in valid_codes:
                program.currency = currency
            ends_at_raw = request.POST.get('ends_at', '').strip()
            if ends_at_raw:
                from django.utils.dateparse import parse_datetime
                parsed = parse_datetime(ends_at_raw)
                if not parsed:
                    try:
                        parsed = datetime.datetime.strptime(ends_at_raw, '%Y-%m-%d')
                        parsed = timezone.make_aware(parsed.replace(hour=23, minute=59, second=59))
                    except ValueError:
                        parsed = None
                program.ends_at = parsed
            else:
                program.ends_at = None
            program.expire_if_needed()
            program.save()
            messages.success(request, "Programme mis à jour.")
            return settings_redirect('programme')
            
        elif form_type == 'design' and program:
            color_p = request.POST.get('color_primary')
            color_s = request.POST.get('color_secondary')
            is_solid = request.POST.get('color_solid') == 'on'
            
            # Custom HTML fields
            program.use_custom_design = request.POST.get('use_custom_design') == 'on'
            program.custom_html = request.POST.get('custom_html', '')
            
            # Advanced design fields
            program.gradient_direction = request.POST.get('gradient_direction', '135deg')
            program.gradient_intensity = int(request.POST.get('gradient_intensity', 50))
            program.font_family = request.POST.get('font_family', 'sans-serif')
            program.font_size = request.POST.get('font_size', 'medium')
            program.font_style = request.POST.get('font_style', 'normal')
            
            if color_p:
                program.color_primary = _normalize_hex_color(color_p, program.color_primary)
                if is_solid:
                    program.color_secondary = program.color_primary
                elif color_s:
                    program.color_secondary = _normalize_hex_color(color_s, program.color_secondary)
                program.save()
            else:
                program.save()
            return settings_redirect('design')

        elif form_type == 'api_generate':
            merchant.generate_api_key()
            messages.success(request, "Clé API générée avec succès.")
            return settings_redirect('api')

        elif form_type == 'api_revoke':
            merchant.revoke_api_key()
            messages.success(request, "Clé API révoquée.")
            return settings_redirect('api')

        elif form_type == 'whatsapp':
            # WhatsApp is now managed via dedicated views in accounts/views_whatsapp.py
            # Only handle the enabled toggle here if needed
            merchant.whatsapp_enabled = request.POST.get('whatsapp_enabled') == 'on'
            merchant.save(update_fields=['whatsapp_enabled'])
            messages.success(request, "Paramètres WhatsApp mis à jour.")
            return settings_redirect('whatsapp')

    preset_colors = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#06b6d4", "#64748b", "#111827"]

    # Get team members for the merchant
    from apps.accounts.models import TeamMember
    team_members = TeamMember.objects.filter(merchant=merchant).order_by('-invitation_sent_at', '-joined_at')

    return render(request, 'dashboard/settings.html', {
        'program': program,
        'merchant': merchant,
        'preset_colors': preset_colors,
        'currency_choices': CURRENCY_CHOICES,
        'team_members': team_members,
    })
@login_required
def customer_detail_ajax(request, card_id):
    merchant = request.user.merchant_profile
    card = get_object_or_404(LoyaltyCard, qr_token=card_id, program__merchant=merchant)
    
    # 1. Transaction History (StampHistory)
    history_qs = card.history.all().order_by('-stamped_at')[:20]
    history = [{
        'amount': float(h.amount),
        'date': h.stamped_at.strftime('%d %b %Y'),
        'time': h.stamped_at.strftime('%H:%M'),
        'note': h.note or ""
    } for h in history_qs]
    
    # 2. Rewards
    rewards_qs = card.rewards.all().order_by('-unlocked_at')
    rewards = [{
        'id': r.id,
        'redeemed': r.redeemed,
        'unlocked_at': r.unlocked_at.strftime('%d %b %Y'),
        'redeemed_at': r.redeemed_at.strftime('%d %b %Y') if r.redeemed_at else None
    } for r in rewards_qs]
    
    data = {
        'id': str(card.qr_token),
        'customer_name': card.customer_name,
        'customer_phone': card.customer_phone,
        'customer_email': getattr(card, 'customer_email', ""),
        'created_at': card.created_at.strftime('%d %b %Y'),
        'balance': float(card.balance),
        'total_accumulated': float(card.total_accumulated),
        'progress_percent': card.progress_percent,
        'threshold': card.program.reward_threshold,
        'unit_label': card.program.unit_label,
        'history': history,
        'rewards': rewards,
        'total_transactions': card.history.count(),
        'rewards_redeemed_count': card.rewards.filter(redeemed=True).count(),
    }
    
    return JsonResponse(data)


@login_required
def programs(request):
    """Liste et gestion des programmes de fidélité du marchand."""
    merchant, program, _ = _merchant_context(request)
    all_programs = merchant.programs.filter(active=True).order_by('-created_at')
    for p in all_programs:
        p.expire_if_needed()
    program_rows = []
    for p in all_programs:
        program_rows.append({
            'program': p,
            'clients_count': p.cards.filter(is_deleted=False).count(),
            'is_active': program and p.id == program.id,
            'is_running': p.active and not p.is_expired,
        })

    return render(request, 'dashboard/programs.html', {
        'program': program,
        'program_rows': program_rows,
    })


@login_required
def switch_program(request):
    """Change le programme actif (session) et redirige."""
    merchant = request.user.merchant_profile
    program_id = request.GET.get('program')
    next_url = request.GET.get('next') or '/dashboard/'
    selected = merchant.get_program(program_id)
    if selected:
        request.session[SESSION_PROGRAM_KEY] = selected.id
    return redirect(next_url)
