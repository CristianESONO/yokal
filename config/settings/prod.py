from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = [
    "yokalma.com",
    "www.yokalma.com",
    "yokalma.linkup.sn",
    os.getenv('ENQUETE_HOST', 'enquête.linkup.sn').encode('idna').decode('ascii'),
]

# Sans cette ligne, VITRINE_URL garderait le repli dev de base.py (localhost:3000)
# et le '/' de Django redirigerait les visiteurs vers leur propre machine.
VITRINE_URL = os.getenv('VITRINE_URL', 'https://yokalma.com').rstrip('/')  # noqa: F405

# Email configuration for production
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@yokalma.com')
