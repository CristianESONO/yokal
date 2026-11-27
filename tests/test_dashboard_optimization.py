from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
import datetime

from apps.accounts.models import MerchantProfile
from apps.loyalty.models import LoyaltyProgram, LoyaltyCard, StampHistory
from apps.loyalty.services import get_program_analytics, get_daily_activity_series


class DashboardOptimizationTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.staff_user = User.objects.create_superuser(
            username="admin@yokalma.sn",
            email="admin@yokalma.sn",
            password="AdminPassword123!"
        )
        self.merchant_user = User.objects.create_user(
            username="merchant_test@yokalma.sn",
            email="merchant_test@yokalma.sn",
            password="MerchantPassword123!"
        )
        self.merchant = MerchantProfile.objects.create(
            user=self.merchant_user,
            business_name="Boutique Dakar",
            phone="221770001122"
        )
        self.program = LoyaltyProgram.objects.create(
            merchant=self.merchant,
            name="Programme Fidelite Dakar",
            reward_threshold=10,
            program_type="visits"
        )
        # Create some loyalty cards
        self.card1 = LoyaltyCard.objects.create(
            program=self.program,
            customer_name="Fatou Ndiaye",
            customer_phone="221771112233",
            balance=5,
            membership_status="approved",
            is_active=True
        )
        self.card2 = LoyaltyCard.objects.create(
            program=self.program,
            customer_name="Moussa Diop",
            customer_phone="221772223344",
            balance=10,
            membership_status="approved",
            is_active=True
        )
        # Create stamp history
        StampHistory.objects.create(
            card=self.card1,
            amount=2,
            stamped_at=timezone.now()
        )
        StampHistory.objects.create(
            card=self.card2,
            amount=5,
            stamped_at=timezone.now()
        )

    def test_loyalty_service_analytics(self):
        now = timezone.now()
        start_date = now - datetime.timedelta(days=30)
        analytics = get_program_analytics(self.program, start_date, now, 30)

        self.assertEqual(analytics['total_customers'], 2)
        self.assertEqual(analytics['total_transactions'], 2)
        self.assertEqual(analytics['points_accumulated'], 7)
        self.assertEqual(len(analytics['daily_activity']), 30)

    def test_admin_marchands_annotated(self):
        self.client.login(username="admin@yokalma.sn", password="AdminPassword123!")
        response = self.client.get(reverse('admin_marchands'))
        self.assertEqual(response.status_code, 200)

        # Ensure card_count annotation exists and is accurate
        merchants = response.context['merchants']
        dakar_merchant = next(m for m in merchants if m.id == self.merchant.id)
        self.assertEqual(dakar_merchant.card_count, 2)

    def test_customers_view_avg_balance(self):
        self.client.login(username="merchant_test@yokalma.sn", password="MerchantPassword123!")
        response = self.client.get(reverse('dashboard:customers'))
        self.assertEqual(response.status_code, 200)
        # card1 has balance 5, card2 has balance 10 -> avg is 7.5
        self.assertEqual(response.context['avg_stamps'], 7.5)
        self.assertEqual(response.context['total_customers'], 2)

    def test_stats_view_runs_optimized(self):
        self.client.login(username="merchant_test@yokalma.sn", password="MerchantPassword123!")
        response = self.client.get(reverse('dashboard:stats'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_customers'], 2)
        self.assertEqual(response.context['points_accumulated'], 7)
        self.assertEqual(len(response.context['daily_activity']), 30)
