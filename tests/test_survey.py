import json

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from apps.survey.models import SurveyResponse


class SurveyEndpointTests(TestCase):
    def setUp(self):
        self.host = settings.ENQUETE_HOST
        self.payload = {
            'code': 'LK50-AAAAAA',
            'produit_choisi': 'LinkUp Card : carte NFC en PVC, métal ou bois',
            'contact': {
                'prenom': 'Awa',
                'nom': 'Diop',
                'email': 'awa@example.sn',
                'telephone': '771234567',
            },
            'reponses': {
                **{f'q{number}': 'Réponse' for number in range(1, 16)},
                'q17': ['Le prix'],
                'q18': 'Gratuit uniquement',
                'q19': 'Oui',
                'reward': 'LinkUp Card : carte NFC en PVC, métal ou bois',
            },
            'source': self.host,
        }
        self.staff = User.objects.create_user(
            username='survey-staff',
            password='SurveyPassword123!',
            is_staff=True,
        )
        self.member = User.objects.create_user(
            username='survey-member',
            password='SurveyPassword123!',
        )

    def post_response(self, client=None, secure=False, **headers):
        client = client or Client()
        return client.post(
            reverse('survey_response_create'),
            data=json.dumps(self.payload),
            content_type='application/json',
            HTTP_HOST=self.host,
            secure=secure,
            **headers,
        )

    def test_submit_generates_and_persists_a_server_side_code(self):
        response = self.post_response()

        self.assertEqual(response.status_code, 201)
        code = response.json()['code']
        self.assertRegex(code, r'^LK50-[A-HJ-NP-Z2-9]{6}$')
        saved = SurveyResponse.objects.get(code=code)
        self.assertEqual(saved.contact['email'], 'awa@example.sn')
        self.assertEqual(saved.answers, self.payload['reponses'])
        self.assertNotEqual(code, self.payload['code'])

    def test_survey_subdomain_serves_the_form_and_csrf_cookie(self):
        response = self.client.get('/', secure=True, HTTP_HOST=self.host)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<form id="f"')
        self.assertIn('csrftoken', response.cookies)

    def test_submit_rejects_invalid_contact_data(self):
        self.payload['contact']['email'] = 'not-an-email'

        response = self.post_response()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(SurveyResponse.objects.count(), 0)

    def test_submission_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)

        response = self.post_response(client, secure=True)

        self.assertEqual(response.status_code, 403)

    def test_survey_submission_accepts_its_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.get('/', secure=True, HTTP_HOST=self.host)

        response = self.post_response(
            client,
            secure=True,
            HTTP_ORIGIN=f'https://{self.host}',
            HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value,
        )

        self.assertEqual(response.status_code, 201)

    def test_admin_responses_are_restricted_to_staff(self):
        url = reverse('survey_responses')
        self.assertEqual(self.client.get(url, secure=True).status_code, 401)

        self.client.force_login(self.member)
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)

    def test_survey_admin_page_requires_staff_login(self):
        response = self.client.get('/admin/', HTTP_HOST=self.host)

        self.assertEqual(response.status_code, 302)

    def test_staff_can_list_responses_and_update_status(self):
        response = SurveyResponse.objects.create(
            code='LK50-ABC234',
            product_choice=self.payload['produit_choisi'],
            contact=self.payload['contact'],
            answers=self.payload['reponses'],
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        page = client.get('/admin/', secure=True, HTTP_HOST=self.host)

        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Données en direct')
        listing = client.get(
            reverse('survey_responses'),
            secure=True,
            HTTP_HOST=self.host,
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()[0]['code'], response.code)

        csrf_token = client.cookies['csrftoken'].value
        updated = client.patch(
            reverse('survey_response_status', args=[response.code]),
            data=json.dumps({'statut': SurveyResponse.STATUS_USED}),
            content_type='application/json',
            secure=True,
            HTTP_HOST=self.host,
            HTTP_ORIGIN=f'https://{self.host}',
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(updated.status_code, 200)
        response.refresh_from_db()
        self.assertEqual(response.status, SurveyResponse.STATUS_USED)
