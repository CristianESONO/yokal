"""Verrouillage du câblage des URL entre la vitrine Next.js et l'app Django.

Contexte : une mise en production a envoyé les visiteurs vers `localhost` parce que
`VITRINE_URL` et `NEXT_PUBLIC_APP_URL` n'étaient pas définies sur le serveur et que
le code retombait sur ses valeurs de développement. Ces tests interdisent le retour
de cette panne.

Architecture testée : un seul domaine (yokalma.com). nginx sert la vitrine Next.js
sur `/` et route tout le reste vers Django.

Aucun accès base de données ni rendu de gabarit n'est nécessaire : tout tourne en
SimpleTestCase, ce qui rend la suite rapide et robuste.

Lancement :
    python manage.py test tests
"""

import json
import os
import subprocess
import sys
from urllib.parse import urlparse

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import Resolver404, resolve


# Modules de réglages à auditer en configuration de production. Le projet en contient
# deux (héritage d'une refonte) et on ignore lequel tourne réellement sur le VPS :
# les deux doivent donc être sûrs.
PROD_SETTINGS_MODULES = [
    ('config.settings.prod', {}),
    ('yokal.settings', {'DEBUG': 'False'}),
]

# Routes vers lesquelles la vitrine Next.js envoie les visiteurs (frontend/src/lib/appLinks.ts).
# Si elles disparaissent côté Django, les boutons de la vitrine tombent en 404.
ROUTES_LIEES_DEPUIS_LA_VITRINE = [
    '/accounts/login/',
    '/accounts/register/',
]


def load_prod_settings(module, extra_env):
    """Charge un module de réglages en sous-processus et renvoie ses valeurs clés.

    On passe par un sous-processus parce que les réglages Django sont figés une fois
    chargés : c'est le seul moyen d'observer réellement ce que produit la
    configuration de production depuis une suite qui tourne en configuration de test.
    """
    script = (
        'import django; django.setup();'
        'from django.conf import settings as s;'
        'import json;'
        'print(json.dumps({'
        '"VITRINE_URL": s.VITRINE_URL,'
        '"SITE_URL": getattr(s, "SITE_URL", None),'
        '"ALLOWED_HOSTS": list(s.ALLOWED_HOSTS),'
        '"CSRF_TRUSTED_ORIGINS": list(getattr(s, "CSRF_TRUSTED_ORIGINS", [])),'
        '"DEBUG": s.DEBUG,'
        '}))'
    )
    env = {
        'DJANGO_SETTINGS_MODULE': module,
        'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
        'HOME': os.environ.get('HOME', ''),
        **extra_env,
    }
    result = subprocess.run(
        [sys.executable, '-c', script],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(settings.BASE_DIR),
    )
    if result.returncode != 0:
        raise AssertionError(f'Impossible de charger {module} :\n{result.stderr[-2000:]}')
    return json.loads(result.stdout.strip().splitlines()[-1])


class LandingRedirectTests(SimpleTestCase):
    """Comportement de la vue `landing`, montée sur le '/' de Django."""

    def test_landing_redirige_vers_la_vitrine(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response['Location'].rstrip('/'),
            settings.VITRINE_URL.rstrip('/'),
        )

    @override_settings(VITRINE_URL='https://yokalma.com')
    def test_landing_suit_le_reglage_vitrine_url(self):
        response = self.client.get('/')
        self.assertEqual(response['Location'], 'https://yokalma.com')

    @override_settings(VITRINE_URL='http://localhost:3000')
    def test_le_bug_dorigine_est_bien_reproductible(self):
        """Test de contrôle : si VITRINE_URL vaut localhost, la panne revient.

        Sa raison d'être est de prouver que les autres tests mesurent bien quelque
        chose — c'est exactement le comportement observé en production avant correctif.
        """
        response = self.client.get('/')
        self.assertEqual(response['Location'], 'http://localhost:3000')


class RoutesLieesDepuisLaVitrineTests(SimpleTestCase):
    """Le contrat entre la vitrine et l'app : ces routes doivent exister.

    On résout l'URL sans exécuter la vue : pas de base de données, pas de rendu de
    gabarit, donc pas de dépendance à l'environnement.
    """

    def test_les_routes_ciblees_par_la_vitrine_existent(self):
        for route in ROUTES_LIEES_DEPUIS_LA_VITRINE:
            with self.subTest(route=route):
                try:
                    resolve(route)
                except Resolver404:
                    self.fail(
                        f"{route} ne correspond à aucune URL Django alors que la "
                        f"vitrine y envoie les visiteurs (frontend/src/lib/appLinks.ts)."
                    )


class ProductionUrlTests(SimpleTestCase):
    """Audit des réglages tels qu'ils seront réellement chargés en production."""

    def test_vitrine_url_jamais_localhost_en_production(self):
        for module, env in PROD_SETTINGS_MODULES:
            with self.subTest(settings=module):
                conf = load_prod_settings(module, env)
                self.assertFalse(conf['DEBUG'], f'{module} doit avoir DEBUG=False')
                self.assertNotIn(
                    'localhost',
                    conf['VITRINE_URL'],
                    f'{module} : VITRINE_URL retombe sur localhost.',
                )
                self.assertNotIn('127.0.0.1', conf['VITRINE_URL'])
                self.assertTrue(conf['VITRINE_URL'].startswith('https://'))

    def test_site_url_jamais_localhost_en_production(self):
        """SITE_URL fabrique les callbacks PayTech et les liens des passes Wallet."""
        for module, env in PROD_SETTINGS_MODULES:
            with self.subTest(settings=module):
                conf = load_prod_settings(module, env)
                if conf['SITE_URL'] is None:
                    continue  # cette arborescence n'utilise pas SITE_URL
                self.assertNotIn('localhost', conf['SITE_URL'])
                self.assertNotIn('127.0.0.1', conf['SITE_URL'])
                self.assertTrue(conf['SITE_URL'].startswith('https://'))

    def test_le_domaine_public_est_autorise(self):
        """Le domaine servant Django doit être dans ALLOWED_HOSTS, sinon 400."""
        for module, env in PROD_SETTINGS_MODULES:
            with self.subTest(settings=module):
                conf = load_prod_settings(module, env)
                site_host = urlparse(conf['SITE_URL'] or '').hostname
                if site_host:
                    self.assertIn(site_host, conf['ALLOWED_HOSTS'])

    def test_origines_csrf_declarees_en_https(self):
        """Sans CSRF_TRUSTED_ORIGINS, les POST de login échouent derrière nginx."""
        for module, env in PROD_SETTINGS_MODULES:
            with self.subTest(settings=module):
                conf = load_prod_settings(module, env)
                origins = conf['CSRF_TRUSTED_ORIGINS']
                self.assertTrue(origins, f'{module} : CSRF_TRUSTED_ORIGINS est vide')
                for origin in origins:
                    self.assertTrue(
                        origin.startswith('https://'),
                        f'{origin} doit inclure le schéma https://',
                    )
                site_host = urlparse(conf['SITE_URL'] or '').hostname
                if site_host:
                    self.assertIn(f'https://{site_host}', origins)

    def test_vitrine_et_app_partagent_le_domaine(self):
        """Architecture retenue : un seul domaine pour la vitrine et l'app.

        Ce test documente le choix et signalerait un retour non intentionnel à un
        découpage en sous-domaine — lequel invaliderait les passes Wallet déjà
        installées chez les clients, dont le webServiceURL contient SITE_URL.
        """
        for module, env in PROD_SETTINGS_MODULES:
            with self.subTest(settings=module):
                conf = load_prod_settings(module, env)
                if conf['SITE_URL'] is None:
                    continue  # cette arborescence n'utilise pas SITE_URL
                self.assertEqual(
                    urlparse(conf['SITE_URL']).hostname,
                    urlparse(conf['VITRINE_URL']).hostname,
                )
