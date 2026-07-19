"""Django settings for alfred — single-user personal chief-of-staff."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    'ALFRED_SECRET_KEY',
    'dev-key-not-for-prod-this-is-a-single-user-local-tool',
)

DEBUG = os.environ.get('ALFRED_DEBUG', '1') == '1'

ALLOWED_HOSTS = ['localhost', '127.0.0.1']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'alfred_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'alfred_project.wsgi.application'

if os.environ.get('ALFRED_SQLITE') == '1':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('ALFRED_DB_NAME', str(BASE_DIR / 'data' / 'test.sqlite3')),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('ALFRED_DB_NAME', 'alfred'),
            'USER': os.environ.get('ALFRED_DB_USER', 'bahram'),
            'PASSWORD': os.environ.get('ALFRED_DB_PASSWORD', ''),
            'HOST': os.environ.get('ALFRED_DB_HOST', ''),
            'PORT': os.environ.get('ALFRED_DB_PORT', '5432'),
        }
    }

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Tehran'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

ALFRED_OWNER_NAME = 'Bahram'
ALFRED_WORK_WEEK = [5, 6, 0, 1, 2]
ALFRED_DATA_DIR = BASE_DIR / 'data'
ALFRED_SECOND_BRAIN = Path(os.environ.get('ALFRED_SECOND_BRAIN', '~/second-brain')).expanduser()
