"""
Commande de seed de données de démonstration pour Yokalma.

IMPORTANT : Cette commande NE crée PAS de nouveaux utilisateurs.
Elle enrichit un compte existant (par défaut test@linkup.sn) avec des
programmes de fidélité, des cartes clients fictives, de l'historique
et des récompenses.

Usage :
    python manage.py seed_demo                          # Enrichit test@linkup.sn
    python manage.py seed_demo --email autre@ex.com     # Enrichit un autre compte
    python manage.py seed_demo --clear                  # Supprime et recrée les données démo du compte
"""

import random
import uuid as _uuid
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import MerchantProfile
from apps.billing.models import MerchantSubscription, SubscriptionPlan
from apps.billing.services import seed_default_plans
from apps.loyalty.models import LoyaltyCard, LoyaltyProgram, Reward, StampHistory


# ---------------------------------------------------------------------------
# Données fictives — Afrique de l'Ouest
# ---------------------------------------------------------------------------

PROGRAMMES = [
    {
        "name": "Carte Fidélité Boulangerie",
        "program_type": "visits",
        "reward_threshold": 10,
        "reward_description": "1 baguette offerte",
        "reward_value": 250,
        "color_primary": "#7B3F00",
        "color_secondary": "#FFD700",
        "card_template": "classic",
        "nb_cards": 22,
        "description": "Accumulez 10 tampons et obtenez votre baguette offerte !",
    },
    {
        "name": "My Coffee Club",
        "program_type": "visits",
        "reward_threshold": 8,
        "reward_description": "1 café offert",
        "reward_value": 1500,
        "color_primary": "#1A1A2E",
        "color_secondary": "#E94560",
        "card_template": "glass",
        "nb_cards": 18,
        "description": "8 cafés achetés = 1 café offert",
    },
    {
        "name": "Points Fidélité Premium",
        "program_type": "points",
        "reward_threshold": 100,
        "reward_description": "Remise de 5 000 FCFA",
        "reward_value": 5000,
        "color_primary": "#0A3D62",
        "color_secondary": "#82CCDD",
        "card_template": "luxury",
        "nb_cards": 15,
        "description": "Cumulez vos points à chaque achat et profitez de remises exclusives.",
    },
    {
        "name": "Table d'Or — Restaurant",
        "program_type": "visits",
        "reward_threshold": 10,
        "reward_description": "Repas offert pour 2",
        "reward_value": 15000,
        "color_primary": "#8B0000",
        "color_secondary": "#FFD700",
        "card_template": "luxury",
        "nb_cards": 14,
        "description": "10 déjeuners = 1 repas offert pour 2 personnes.",
    },
    {
        "name": "Coiffure Express",
        "program_type": "visits",
        "reward_threshold": 5,
        "reward_description": "1 coupe offerte",
        "reward_value": 3000,
        "color_primary": "#4A235A",
        "color_secondary": "#F8C471",
        "card_template": "bold",
        "nb_cards": 12,
        "description": "5 passages = une coupe gratuite.",
    },
]

# Noms fictifs d'Afrique de l'Ouest
FAKE_CUSTOMERS = [
    ("Ousmane", "Ba"),
    ("Mariama", "Diop"),
    ("Cheikh", "Ndiaye"),
    ("Rokhaya", "Fall"),
    ("Alioune", "Diouf"),
    ("Khadija", "Sy"),
    ("Babacar", "Mbaye"),
    ("Ndèye", "Thiam"),
    ("Modou", "Sarr"),
    ("Aissatou", "Diallo"),
    ("Pape", "Wade"),
    ("Coumba", "Faye"),
    ("Lamine", "Gueye"),
    ("Sokhna", "Seck"),
    ("Omar", "Toure"),
    ("Yaye", "Dème"),
    ("Serigne", "Mbacké"),
    ("Adja", "Kane"),
    ("Boubacar", "Balde"),
    ("Fatoumata", "Camara"),
    ("Ibou", "Niang"),
    ("Binta", "Diatta"),
    ("Tidiane", "Cissé"),
    ("Ndeye Fatou", "Diouf"),
    ("Mamadou", "Lamine"),
    ("Awa", "Koné"),
    ("Youssou", "Faye"),
    ("Khady", "Mboup"),
    ("Abdoulaye", "Traoré"),
    ("Dieynaba", "Sall"),
    ("Mame Diarra", "Ndiaye"),
    ("El Hadji", "Mbodj"),
    ("Marième", "Cissé"),
    ("Cheikh Tidiane", "Diouf"),
    ("Aminata", "Coulibaly"),
]

# Numéros fictifs (format Sénégal — ne correspondent à aucun abonné réel)
FAKE_PHONES = ["+22177{:07d}".format(i) for i in range(1000000, 1000100)]


class Command(BaseCommand):
    help = "Enrichit un compte existant avec des données de démonstration fictives"

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            type=str,
            default="test@linkup.sn",
            help="Email du compte à enrichir (défaut : test@linkup.sn)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Supprime les programmes/cartes/historiques démo existants avant de recréer",
        )

    def handle(self, *args, **options):
        email = options["email"]
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"\n🌱 Seed Yokalma — Données de démonstration pour : {email}\n"
        ))

        # Trouver l'utilisateur
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            raise CommandError(
                f"Aucun utilisateur trouvé avec l'email '{email}'.\n"
                f"Vérifiez l'email ou créez d'abord le compte via la page d'inscription."
            )

        # Trouver le profil marchand
        try:
            merchant = user.merchant_profile
        except MerchantProfile.DoesNotExist:
            raise CommandError(
                f"L'utilisateur '{email}' n'a pas de profil marchand.\n"
                f"Connectez-vous d'abord et complétez l'inscription."
            )

        self.stdout.write(f"✓ Compte trouvé : {merchant.business_name} (#{merchant.id})")

        if options["clear"]:
            self._clear_demo_data(merchant)

        # 1. Plans d'abonnement
        self._seed_plans()

        # 2. Mettre à jour l'abonnement du compte
        self._seed_subscription(merchant)

        # 3. Mettre à jour le téléphone si vide (pour l'onboarding)
        self._ensure_phone(merchant)

        # 4. Programmes + cartes + historique
        for prog_data in PROGRAMMES:
            self._seed_programme(merchant, user, dict(prog_data))

        # 5. Synchroniser l'onboarding
        self._sync_onboarding(merchant)

        self.stdout.write(self.style.SUCCESS(
            "\n✅ Seed terminé ! Le tableau de bord devrait maintenant être riche en données.\n"
        ))

    # ------------------------------------------------------------------
    # Nettoyage (uniquement les programmes créés par ce seed)
    # ------------------------------------------------------------------

    def _clear_demo_data(self, merchant):
        self.stdout.write("\n🗑️  Suppression des données démo existantes...")
        noms_demo = [p["name"] for p in PROGRAMMES]
        programmes = LoyaltyProgram.objects.filter(merchant=merchant, name__in=noms_demo)
        total_prog = programmes.count()
        total_cards = LoyaltyCard.objects.filter(program__in=programmes).count()
        programmes.delete()
        self.stdout.write(f"   → {total_prog} programme(s) et {total_cards} carte(s) supprimé(s)")

    # ------------------------------------------------------------------
    # Plans d'abonnement
    # ------------------------------------------------------------------

    def _seed_plans(self):
        self.stdout.write("\n📦 Plans d'abonnement...")
        seed_default_plans()
        self.stdout.write(self.style.SUCCESS("   ✓ Plans créés/mis à jour (Essai, Standard, Premium)"))

    # ------------------------------------------------------------------
    # Abonnement du compte
    # ------------------------------------------------------------------

    def _seed_subscription(self, merchant):
        now = timezone.now()
        try:
            plan = SubscriptionPlan.objects.get(slug="premium")
        except SubscriptionPlan.DoesNotExist:
            plan = SubscriptionPlan.objects.filter(is_active=True).order_by("sort_order").first()
            if not plan:
                self.stdout.write(self.style.WARNING("   ⚠ Aucun plan trouvé, abonnement non créé"))
                return

        sub, created = MerchantSubscription.objects.get_or_create(
            merchant=merchant,
            defaults={
                "plan": plan,
                "status": "active",
                "current_period_start": now - timedelta(days=20),
                "current_period_end": now + timedelta(days=10),
                "auto_renew": True,
            },
        )
        if not created:
            # Mettre à jour vers Premium si ce n'est pas déjà le cas
            if sub.plan != plan or sub.status != "active":
                sub.plan = plan
                sub.status = "active"
                sub.current_period_start = now - timedelta(days=20)
                sub.current_period_end = now + timedelta(days=10)
                sub.save()
            self.stdout.write(f"   ✓ Abonnement mis à jour → Premium (actif)")
        else:
            self.stdout.write(f"   ✓ Abonnement créé → Premium (actif)")

    # ------------------------------------------------------------------
    # Téléphone (pour onboarding "profil")
    # ------------------------------------------------------------------

    def _ensure_phone(self, merchant):
        if not merchant.phone:
            merchant.phone = "+221771234567"
            merchant.save(update_fields=["phone"])
            self.stdout.write("   ✓ Téléphone demo ajouté au profil")

    # ------------------------------------------------------------------
    # Programme de fidélité + cartes
    # ------------------------------------------------------------------

    def _seed_programme(self, merchant, user, prog_data):
        nb_cards = prog_data.pop("nb_cards")

        programme, created = LoyaltyProgram.objects.get_or_create(
            merchant=merchant,
            name=prog_data["name"],
            defaults={
                "program_type": prog_data["program_type"],
                "reward_threshold": prog_data["reward_threshold"],
                "reward_description": prog_data["reward_description"],
                "reward_value": prog_data["reward_value"],
                "color_primary": prog_data["color_primary"],
                "color_secondary": prog_data["color_secondary"],
                "card_template": prog_data["card_template"],
                "description": prog_data.get("description", ""),
                "active": True,
                "currency": "XOF",
            },
        )

        label = "créé" if created else "déjà existant"
        self.stdout.write(f"\n   📋 Programme '{programme.name}' — {label}")

        if not created:
            existing = programme.cards.count()
            self.stdout.write(f"      ↩ {existing} carte(s) existante(s), skip")
            return

        # Mélanger les clients fictifs
        customers = random.sample(FAKE_CUSTOMERS, min(nb_cards, len(FAKE_CUSTOMERS)))
        phones = random.sample(FAKE_PHONES, min(nb_cards, len(FAKE_PHONES)))

        cartes_a_creer = []
        threshold = programme.reward_threshold

        for i, (prenom, nom) in enumerate(customers):
            customer_name = f"{prenom} {nom}"
            email_local = (
                f"{prenom.lower().replace(' ', '').replace('è', 'e').replace('é', 'e')}"
                f".{nom.lower()}_{random.randint(10, 99)}"
            )
            customer_email = f"{email_local}@demo.sn"
            phone = phones[i]

            # Balance aléatoire (certains ont atteint le seuil)
            max_balance = int(threshold * 1.5)
            balance = random.randint(0, max_balance)

            qr = _uuid.uuid4()
            slug_base = slugify(f"{programme.name}-{customer_name}")
            if not slug_base:
                slug_base = "carte"
            slug = f"{slug_base}-{str(qr)[:6]}"

            cartes_a_creer.append(
                LoyaltyCard(
                    program=programme,
                    customer_name=customer_name,
                    customer_phone=phone,
                    customer_email=customer_email,
                    membership_status="approved",
                    approved_at=timezone.now() - timedelta(days=random.randint(5, 90)),
                    approved_by=user,
                    balance=balance,
                    total_accumulated=balance,
                    qr_token=qr,
                    slug=slug,
                    is_active=True,
                )
            )

        # Bulk create pour éviter le custom save() (qui déclenche auto-reward)
        LoyaltyCard.objects.bulk_create(cartes_a_creer)
        cartes_creees = LoyaltyCard.objects.filter(
            program=programme,
            customer_email__endswith="@demo.sn"
        )

        # Historique + récompenses
        historiques = []
        recompenses = []

        for carte in cartes_creees:
            historiques += self._generer_historique(carte, user, int(carte.balance), programme)
            if float(carte.balance) >= threshold:
                recompenses.append(
                    Reward(
                        card=carte,
                        redeemed=random.choice([True, False]),
                    )
                )

        StampHistory.objects.bulk_create(historiques)

        # Créer les récompenses (le code unique est géré par le save() individuel)
        for r in recompenses:
            r.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"      ✓ {len(cartes_a_creer)} cartes | "
                f"{len(historiques)} transactions | "
                f"{len(recompenses)} récompense(s)"
            )
        )

    # ------------------------------------------------------------------
    # Historique de transactions
    # ------------------------------------------------------------------

    def _generer_historique(self, card, user, total, programme):
        entries = []
        remaining = total
        base_date = timezone.now() - timedelta(days=90)

        while remaining > 0:
            if programme.program_type == "visits":
                amount = 1
            elif programme.program_type == "points":
                amount = random.choice([5, 10, 15, 20])
            else:
                amount = random.choice([5000, 10000, 15000, 25000])

            amount = min(amount, remaining)
            remaining -= amount

            jours = random.randint(0, 90)
            heures = random.randint(8, 20)
            stamp_date = base_date + timedelta(days=jours, hours=heures)

            entries.append(
                StampHistory(
                    card=card,
                    amount=amount,
                    transaction_type="add",
                    stamped_by=user,
                    note="",
                    stamped_at=stamp_date,
                )
            )

        entries.sort(key=lambda e: e.stamped_at)
        return entries

    # ------------------------------------------------------------------
    # Synchronisation onboarding
    # ------------------------------------------------------------------

    def _sync_onboarding(self, merchant):
        from apps.accounts.models_onboarding import OnboardingStep, OnboardingProgress
        from apps.dashboard.views_onboarding import check_onboarding_progress

        self.stdout.write("\n🎯 Synchronisation de l'onboarding...")

        # Créer toutes les étapes si elles n'existent pas
        for step_type, _ in OnboardingStep.STEP_CHOICES:
            OnboardingStep.objects.get_or_create(merchant=merchant, step_type=step_type)

        # Recalculer
        check_onboarding_progress(merchant)

        progress, _ = OnboardingProgress.objects.get_or_create(merchant=merchant)
        self.stdout.write(
            self.style.SUCCESS(f"   ✓ Onboarding : {progress.percentage}% complété")
        )
