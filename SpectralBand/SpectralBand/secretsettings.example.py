# Copy this file to secretsettings.py and set values for your environment.
# Do not commit secretsettings.py (it is in .gitignore).

import os

# Required: Django secret key (generate with: python -c "import secrets; print(secrets.token_urlsafe(50))")
SECRET_KEY = os.environ.get('SECRET_KEY', 'your-secret-key-here')

# Optional: debug mode (set False on production VM)
DEBUG = os.environ.get('DEBUG', 'False').lower() in ('1', 'true', 'yes')

# Comma-separated list of host/domain names (e.g. 'localhost,127.0.0.1' or 'spectralband.example.org')
ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Optional: override media URL/root if using external storage
# MEDIA_URL = '/media/'
# MEDIA_ROOT = '/var/www/spectralband/media'

# Optional: Google OAuth (for "Login with Google")
# Get credentials at https://console.cloud.google.com/apis/credentials
# SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = os.environ.get('GOOGLE_OAUTH2_KEY', '')
# SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = os.environ.get('GOOGLE_OAUTH2_SECRET', '')

# GraphDB is configured in analyseSpectralBand.specialParameters (or set GRAPHDB_ENDPOINT in env).
