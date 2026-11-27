"""
Commande de seed de données de démonstration pour Yokalma.

Usage :
    python manage.py seed_demo            # Crée les données si elles n'existent pas
    python manage.py seed_demo --clear    # Supprime et recrée toutes les données démo

NB : Toutes les données sont fictives — aucune information réelle de client.
"""

import random
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import MerchantProfile
from apps.billing.models import MerchantSubscription, SubscriptionPlan
from apps.billing.services import seed_default_plans
from apps.loyalty.models import LoyaltyCard, LoyaltyProgram, Reward, StampHistory


# ---------------------------------------------------------------------------
# Données fictives — commerçants d'Afrique de l'Ouest
# ---------------------------------------------------------------------------

MERCHANTS = [
    {
        "email": "boulangerie.demo@yokalma.sn",
        "password": "Demo@2025!",
        "first_name": "Moussa",
        "last_name": "Diallo",
        "business_name": "Boulangerie Ngor",
        "phone": "+221771110001",
        "country": "Sénégal",
        "programs": [
            {
                "name": "Carte Fidélité Pain",
                "program_type": "visits",
                "reward_threshold": 10,
                "reward_description": "1 baguette offerte",
                "reward_value": 250,
                "color_primary": "#7B3F00",
                "color_secondary": "#FFD700",
                "card_template": "classic",
                "nb_cards": 25,
            },
            {
                "name": "Viennoiserie VIP",
                "program_type": "points",
                "reward_threshold": 100,
                "reward_description": "Plateau viennoiserie offert",
                "reward_value": 3500,
                "color_primary": "#2C1810",
                "color_secondary": "#F5DEB3",
                "card_template": "luxury",
                "nb_cards": 12,
            },
        ],
        "subscription_slug": "standard",
        "subscription_status": "active",
    },
    {
        "email": "cafe.demo@yokalma.sn",
        "password": "Demo@2025!",
        "first_name": "Fatou",
        "last_name": "Ndiaye",
        "business_name": "Café de la Paix",
        "phone": "+221776660002",
        "country": "Sénégal",
        "programs": [
            {
                "name": "My Coffee Club",
                "program_type": "visits",
                "reward_threshold": 8,
                "reward_description": "1 café offert",
                "reward_value": 1500,
                "color_primary": "#1A1A2E",
                "color_secondary": "#E94560",
                "card_template": "glass",
                "nb_cards": 30,
            },
        ],
        "subscription_slug": "premium",
        "subscription_status": "active",
    },
    {
        "email": "pharmacie.demo@yokalma.sn",
        "password": "Demo@2025!",
        "first_name": "Ibrahima",
        "last_name": "Sow",
        "business_name": "Pharmacie du Plateau",
        "phone": "+221785550003",
        "country": "Sénégal",
        "programs": [
            {
                "name": "Fidélité Santé",
                "program_type": "spend",
                "reward_threshold": 50000,
                "reward_description": "5% de remise sur votre prochaine commande",
                "reward_value": 2500,
                "color_primary": "#006400",
                "color_secondary": "#90EE90",
                "card_template": "bold",
                "nb_cards": 20,
            },
        ],
        "subscription_slug": "standard",
        "subscription_status": "trialing",
    },
    {
        "email": "restaurant.demo@yokalma.sn",
        "password": "Demo@2025!",
        "first_name": "Aminata",
        "last_name": "Coulibaly",
        "business_name": "Restaurant Le Baobab",
        "phone": "+221778880004",
        "country": "Sénégal",
        "programs": [
            {
                "name": "Table d'Or",
                "program_type": "visits",
                "reward_threshold": 10,
                "reward_description": "Repas offert pour 2 personnes",
                "reward_value": 15000,
                "color_primary": "#8B0000",
                "color_secondary": "#FFD700",
                "card_template": "luxury",
                "nb_cards": 18,
            },
            {
                "name": "Déjeuner Express",
                "program_type": "points",
                "reward_threshold": 50,
                "reward_description": "Dessert offert",
                "reward_value": 2000,
                "color_primary": "#FF6600",
                "color_secondary": "#FFF3CD",
                "card_template": "bold",
                "nb_cards": 15,
            },
        ],
        "subscription_slug": "premium",
        "subscription_status": "active",
    },
]

# Noms fictifs d'Afrique de l'Ouest (prénom + nom)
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
    ("Youssou", "Ndour"),
    ("Khady", "Mboup"),
    ("Abdoulaye", "Traoré"),
    ("Dieynaba", "Sall"),
]

# Numéros fictifs (format Sénégal — ne correspondent à aucun abonné réel)
FAKE_PHONES = [
    "+221770000{:03d}".format(i) for i in range(100, 200)
]


class Command(BaseCommand):
    help = "Génère des données de démonstration fictives pour Yokalma"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Supprime les données démo existantes avant de recréer",
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("\n🌱 Seed Yokalma — Données de démonstration\n"))

        if options["clear"]:
            self._clear_demo_data()

        # 1. Plans d'abonnement
        self._seed_plans()

        # 2. Commerçants + programmes + cartes
        for merchant_data in MERCHANTS:
            self._seed_merchant(merchant_data)

        self.stdout.write(self.style.SUCCESS("\n✅ Seed terminé avec succès !\n"))

    # ------------------------------------------------------------------
    # Nettoyage
    # ------------------------------------------------------------------

    def _clear_demo_data(self):
        self.stdout.write("🗑️  Suppression des données démo existantes...")
        demo_emails = [m["email"] for m in MERCHANTS]
        users = User.objects.filter(email__in=demo_emails)
        count = users.count()
        users.delete()
        self.stdout.write(f"   → {count} commerçant(s) démo supprimé(s)")

    # ------------------------------------------------------------------
    # Plans d'abonnement
    # ------------------------------------------------------------------

    def _seed_plans(self):
        self.stdout.write("\n📦 Plans d'abonnement...")
        seed_default_plans()
        self.stdout.write(self.style.SUCCESS("   ✓ Plans créés/mis à jour (Essai, Standard, Premium)"))

    # ------------------------------------------------------------------
    # Commerçant complet
    # ------------------------------------------------------------------

    def _seed_merchant(self, data):
        self.stdout.write(f"\n🏪 Commerçant : {data['business_name']}")

        # --- User Django ---
        user, created = User.objects.get_or_create(
            email=data["email"],
            defaults={
                "username": data["email"].lower(),
                "first_name": data["first_name"],
                "last_name": data["last_name"],
                "is_active": True,
            },
        )
        if created:
            user.set_password(data["password"])
            user.save()
            self.stdout.write(f"   ✓ Utilisateur créé : {data['email']}")
        else:
            self.stdout.write(f"   ↩ Utilisateur déjà existant : {data['email']}")

        # --- MerchantProfile ---
        merchant, _ = MerchantProfile.objects.get_or_create(
            user=user,
            defaults={
                "business_name": data["business_name"],
                "phone": data["phone"],
                "country": data["country"],
            },
        )

        # --- Abonnement ---
        self._seed_subscription(merchant, data["subscription_slug"], data["subscription_status"])

        # --- Programmes de fidélité ---
        for prog_data in data["programs"]:
            self._seed_program(merchant, user, prog_data)

    # ------------------------------------------------------------------
    # Abonnement
    # ------------------------------------------------------------------

    def _seed_subscription(self, merchant, plan_slug, status):
        try:
            plan = SubscriptionPlan.objects.get(slug=plan_slug)
        except SubscriptionPlan.DoesNotExist:
            self.stdout.write(self.style.WARNING(f"   ⚠ Plan '{plan_slug}' introuvable, utilisation du plan Essai"))
            plan = SubscriptionPlan.objects.filter(is_trial=True).first()
            if not plan:
                self.stdout.write(self.style.ERROR("   ✗ Aucun plan disponible"))
                return

        now = timezone.now()
        sub, created = MerchantSubscription.objects.get_or_create(
            merchant=merchant,
            defaults={
                "plan": plan,
                "status": status,
                "current_period_start": now - timedelta(days=15),
                "current_period_end": now + timedelta(days=15),
                "trial_ends_at": now + timedelta(days=30) if status == "trialing" else None,
                "auto_renew": True,
            },
        )
        label = "créé" if created else "déjà existant"
        self.stdout.write(f"   ✓ Abonnement {plan.name} ({status}) — {label}")

    # ------------------------------------------------------------------
    # Programme de fidélité + cartes
    # ------------------------------------------------------------------

    def _seed_program(self, merchant, user, prog_data):
        nb_cards = prog_data.pop("nb_cards")

        program, created = LoyaltyProgram.objects.get_or_create(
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
                "active": True,
                "currency": "XOF",
            },
        )

        label = "créé" if created else "déjà existant"
        self.stdout.write(f"   📋 Programme '{program.name}' — {label}")

        if not created:
            # Ne pas dupliquer les cartes si le programme existe déjà
            existing = program.cards.count()
            self.stdout.write(f"      ↩ {existing} carte(s) déjà présente(s), skip")
            # Remettre nb_cards dans prog_data pour ne pas le perdre
            prog_data["nb_cards"] = nb_cards
            return

        prog_data["nb_cards"] = nb_cards

        # Cartes clients
        customers = random.sample(FAKE_CUSTOMERS, min(nb_cards, len(FAKE_CUSTOMERS)))
        phones = random.sample(FAKE_PHONES, min(nb_cards, len(FAKE_PHONES)))

        cards_created = 0
        for i, (prenom, nom) in enumerate(customers):
            card = self._create_card(program, user, prenom, nom, phones[i])
            if card:
                cards_created += 1

        self.stdout.write(
            self.style.SUCCESS(f"      ✓ {cards_created} carte(s) créée(s)")
        )

    # ------------------------------------------------------------------
    # Carte client + historique + récompenses
    # ------------------------------------------------------------------

    def _create_card(self, program, user, prenom, nom, phone):
        """Crée une carte de fidélité avec historique réaliste."""
        customer_name = f"{prenom} {nom}"
        # Email fictif non-réel
        email_local = f"{prenom.lower().replace(' ', '')}.{nom.lower()}_{random.randint(10,99)}"
        customer_email = f"{email_local}@demo.sn"

        # Nombre de tampons/points aléatoire (0 à threshold * 1.5 pour avoir des récompenses)
        threshold = program.reward_threshold
        max_balance = int(threshold * 1.5)
        nb_stamps = random.randint(0, max_balance)

        # Créer la carte directement sans passer par save() pour éviter auto-reward
        # on le gère manuellement ci-dessous
        from django.utils.text import slugify
        import uuid as _uuid

        qr = _uuid.uuid4()
        slug_base = slugify(f"{program.name}-{customer_name}")
        slug = f"{slug_base}-{str(qr)[:6]}"

        card = LoyaltyCard(
            program=program,
            customer_name=customer_name,
            customer_phone=phone,
            customer_email=customer_email,
            membership_status="approved",
            approved_at=timezone.now() - timedelta(days=random.randint(10, 90)),
            approved_by=user,
            balance=0,  # on part de 0, on incrémente via historique
            total_accumulated=0,
            qr_token=qr,
            slug=slug,
            is_active=True,
        )
        # Utiliser save() de base (pas le custom) pour l'initialisation
        LoyaltyCard.objects.bulk_create([card])  # évite le custom save()
        # Recharger pour avoir l'ID
        card = LoyaltyCard.objects.get(qr_token=qr)

        # Générer l'historique sur les 90 derniers jours
        self._create_stamp_history(card, user, nb_stamps, program)

        # Mettre à jour le solde final
        LoyaltyCard.objects.filter(pk=card.pk).update(
            balance=nb_stamps,
            total_accumulated=nb_stamps,
        )

        # Récompenses pour les cartes qui ont atteint le seuil
        if nb_stamps >= threshold:
            redeemed = random.choice([True, False])
            reward, r_created = Reward.objects.get_or_create(
                card=card,
                defaults={"redeemed": redeemed},
            )
            if redeemed and not reward.redeemed_at:
                Reward.objects.filter(pk=reward.pk).update(
                    redeemed_at=timezone.now() - timedelta(days=random.randint(1, 15))
                )

        return card

    def _create_stamp_history(self, card, user, total_stamps, program):
        """Crée des entrées d'historique réparties sur les 90 derniers jours."""
        if total_stamps <= 0:
            return

        entries = []
        remaining = total_stamps
        base_date = timezone.now() - timedelta(days=90)

        while remaining > 0:
            # Montant par visite : 1 pour visits, aléatoire sinon
            if program.program_type == "visits":
                amount = 1
            elif program.program_type == "points":
                amount = random.choice([5, 10, 15, 20])
            else:  # spend
                amount = random.choice([5000, 10000, 15000, 25000])

            amount = min(amount, remaining)
            remaining -= amount

            # Date aléatoire dans les 90 jours
            days_offset = random.randint(0, 90)
            stamp_date = base_date + timedelta(days=days_offset)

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

        # Trier par date croissante
        entries.sort(key=lambda e: e.stamped_at)
        StampHistory.objects.bulk_create(entries)
