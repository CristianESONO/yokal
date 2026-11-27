from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from apps.accounts.models import MerchantProfile
from apps.loyalty.models import LoyaltyProgram


class AccountSecurityTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.initial_password = "SecretPassword123!"
        self.user = User.objects.create_user(
            username="merchant@example.com",
            email="merchant@example.com",
            password=self.initial_password,
            first_name="Amadou",
            last_name="Diallo"
        )
        self.merchant = MerchantProfile.objects.create(
            user=self.user,
            business_name="Boutique Test",
            phone="221770000000"
        )
        self.program = LoyaltyProgram.objects.create(
            merchant=self.merchant,
            name="Programme Test",
            program_type="visits"
        )
        self.account_url = reverse('dashboard:account')

    def test_update_email_success(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'email',
            'new_email': 'new_email@example.com',
            'current_password': self.initial_password,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertRedirects(response, f"{self.account_url}?tab=securite")

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new_email@example.com")
        self.assertEqual(self.user.username, "new_email@example.com")

        # Verify messages
        messages = list(response.context['messages'])
        self.assertTrue(any("mise à jour avec succès" in str(m) for m in messages))

        # Verify user can log in with new email
        authenticated_user = authenticate(username="new_email@example.com", password=self.initial_password)
        self.assertIsNotNone(authenticated_user)

    def test_update_email_wrong_password(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'email',
            'new_email': 'wrongpass@example.com',
            'current_password': 'WrongPassword!',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "merchant@example.com")
        messages = list(response.context['messages'])
        self.assertTrue(any("mot de passe actuel est incorrect" in str(m).lower() for m in messages))

    def test_update_email_already_taken(self):
        User.objects.create_user(
            username="other@example.com",
            email="other@example.com",
            password="OtherPassword123!"
        )
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'email',
            'new_email': 'other@example.com',
            'current_password': self.initial_password,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "merchant@example.com")
        messages = list(response.context['messages'])
        self.assertTrue(any("déjà associée" in str(m).lower() or "déjà utilisée" in str(m).lower() for m in messages))

    def test_update_password_success(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        new_password = "BrandNewPassword456!"
        response = self.client.post(self.account_url, {
            'form_type': 'password',
            'current_password': self.initial_password,
            'new_password': new_password,
            'confirm_password': new_password,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertRedirects(response, f"{self.account_url}?tab=securite")

        # Verify user password was changed in DB
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

        # Verify messages
        messages = list(response.context['messages'])
        self.assertTrue(any("modifié avec succès" in str(m) for m in messages))

        # Verify authenticate works with new password
        authenticated_user = authenticate(username="merchant@example.com", password=new_password)
        self.assertIsNotNone(authenticated_user)

    def test_update_password_wrong_current(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'password',
            'current_password': 'IncorrectPassword!',
            'new_password': 'NewPassword123!',
            'confirm_password': 'NewPassword123!',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.initial_password))
        messages = list(response.context['messages'])
        self.assertTrue(any("mot de passe actuel est incorrect" in str(m).lower() for m in messages))

    def test_update_password_mismatch(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'password',
            'current_password': self.initial_password,
            'new_password': 'NewPassword123!',
            'confirm_password': 'DifferentPassword456!',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.initial_password))
        messages = list(response.context['messages'])
        self.assertTrue(any("ne correspondent pas" in str(m).lower() for m in messages))

    def test_update_password_too_short(self):
        self.client.login(username="merchant@example.com", password=self.initial_password)
        response = self.client.post(self.account_url, {
            'form_type': 'password',
            'current_password': self.initial_password,
            'new_password': '123',
            'confirm_password': '123',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.initial_password))
        messages = list(response.context['messages'])
        self.assertTrue(any("au moins 6 caractères" in str(m).lower() for m in messages))
