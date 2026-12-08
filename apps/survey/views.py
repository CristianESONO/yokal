import json
import re
import secrets
import unicodedata
from pathlib import Path

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, Http404, JsonResponse
from django.utils import timezone
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from .models import SurveyResponse


CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
REQUIRED_ANSWERS = {
    *(f'q{number}' for number in range(1, 16)),
    'q17',
    'q18',
    'q19',
    'reward',
}
PRODUCT_CHOICES = {
    'LinkUp Card : carte NFC en PVC, métal ou bois',
    'LinkUp Key : porte-clés connecté',
    'LinkUp Plaque : QR code pour table, cuisine ou caisse',
    'LinkUp Nano : tag NFC transportable partout',
    'LinkUp Store : boutique en ligne livrée en 24 h',
    'LinkUp Resto : menu QR, caisse et cuisine',
    'Je choisirai plus tard',
}


def is_survey_host(request):
    hostname = request.get_host().split(':', 1)[0]
    return hostname.encode('idna').decode('ascii').lower() == settings.ENQUETE_HOST.lower()


def _document_response(filename):
    documents = Path(settings.BASE_DIR) / 'documents'
    if not documents.is_dir():
        raise Http404('Page d’enquête introuvable.')
    wanted = unicodedata.normalize('NFC', filename)
    for path in documents.iterdir():
        if unicodedata.normalize('NFC', path.name) == wanted and path.is_file():
            return FileResponse(path.open('rb'), content_type='text/html; charset=utf-8')
    raise Http404('Page d’enquête introuvable.')


def survey_page(request):
    if is_survey_host(request):
        get_token(request)
        return _document_response('Enquête fidélisation LinkUp.html')
    return None


@ensure_csrf_cookie
@staff_member_required(login_url='accounts:login')
def survey_admin_page(request):
    return _document_response('admin.html')


def _json_body(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _new_code():
    return 'LK50-' + ''.join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def _response_json(response):
    return {
        'code': response.code,
        'offre': response.offer,
        'produit_choisi': response.product_choice,
        'soumis_le': timezone.localtime(response.submitted_at).isoformat(),
        'statut': response.status,
        'contact': response.contact,
        'reponses': response.answers,
    }


@require_http_methods(['POST'])
def create_response(request):
    if not is_survey_host(request):
        return JsonResponse({'error': 'Cette enquête n’est pas disponible sur ce domaine.'}, status=404)
    if len(request.body) > 65536:
        return JsonResponse({'error': 'La réponse dépasse la taille autorisée.'}, status=413)

    data = _json_body(request)
    if data is None:
        return JsonResponse({'error': 'Corps JSON invalide.'}, status=400)

    contact = data.get('contact')
    answers = data.get('reponses')
    product = data.get('produit_choisi')
    if not isinstance(contact, dict) or not isinstance(answers, dict):
        return JsonResponse({'error': 'Les réponses et les coordonnées sont requises.'}, status=400)
    if not REQUIRED_ANSWERS.issubset(answers):
        return JsonResponse({'error': 'Certaines questions obligatoires sont manquantes.'}, status=400)

    clean_contact = {
        key: contact.get(key, '').strip()
        for key in ('prenom', 'nom', 'email', 'telephone')
        if isinstance(contact.get(key, ''), str)
    }
    if any(not clean_contact.get(key) for key in ('prenom', 'nom', 'email', 'telephone')):
        return JsonResponse({'error': 'Le prénom, le nom, l’e-mail et le téléphone sont requis.'}, status=400)
    if any(len(value) > limit for value, limit in (
        (clean_contact['prenom'], 150),
        (clean_contact['nom'], 150),
        (clean_contact['email'], 254),
        (clean_contact['telephone'], 30),
    )):
        return JsonResponse({'error': 'Une coordonnée dépasse la longueur autorisée.'}, status=400)
    try:
        validate_email(clean_contact['email'])
    except ValidationError:
        return JsonResponse({'error': 'Adresse e-mail invalide.'}, status=400)
    if len(re.sub(r'\D', '', clean_contact['telephone'])) < 9:
        return JsonResponse({'error': 'Numéro de téléphone invalide.'}, status=400)

    if not isinstance(product, str):
        return JsonResponse({'error': 'Le produit choisi est invalide.'}, status=400)
    product = ' '.join(product.split())
    if product not in PRODUCT_CHOICES:
        return JsonResponse({'error': 'Le produit choisi est invalide.'}, status=400)

    source = data.get('source', '')
    if not isinstance(source, str):
        return JsonResponse({'error': 'La source de la réponse est invalide.'}, status=400)

    for _ in range(5):
        code = _new_code()
        if not SurveyResponse.objects.filter(code=code).exists():
            response = SurveyResponse.objects.create(
                code=code,
                product_choice=product.strip(),
                contact=clean_contact,
                answers=answers,
                source=source[:255],
            )
            return JsonResponse({'code': response.code}, status=201)

    return JsonResponse({'error': 'Impossible de générer un code. Réessayez.'}, status=503)


def _staff_api_error(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Authentification requise.'}, status=401)
    if not request.user.is_staff:
        return JsonResponse({'error': 'Accès réservé au personnel.'}, status=403)
    return None


@require_http_methods(['GET'])
def list_responses(request):
    error = _staff_api_error(request)
    if error:
        return error
    return JsonResponse([_response_json(response) for response in SurveyResponse.objects.all()], safe=False)


@require_http_methods(['PATCH'])
def update_response_status(request, code):
    error = _staff_api_error(request)
    if error:
        return error

    data = _json_body(request)
    if data is None or data.get('statut') not in (
        SurveyResponse.STATUS_TO_USE,
        SurveyResponse.STATUS_USED,
    ):
        return JsonResponse({'error': 'Statut de code invalide.'}, status=400)

    response = SurveyResponse.objects.filter(code=code).first()
    if response is None:
        return JsonResponse({'error': 'Code introuvable.'}, status=404)
    response.status = data['statut']
    response.save(update_fields=['status'])
    return JsonResponse({'statut': response.status})
