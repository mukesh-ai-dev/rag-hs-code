from pathlib import Path
from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent  # Use Path for consistency

# Secret key for production (keep it secret!)
SECRET_KEY = 'django-insecure-sq&cr&4ay18k@ukfv^30jh$m5!mu^o9vx-y7a_76kog3qeda%c'

# Debug mode should be False in production for security
DEBUG = os.environ.get('DEBUG').lower() == 'true'

# Replace with the actual URL of your walletmanager.js hosted on the CDN
CDN_URL = os.getenv('CDN_URL') # Correct CDN URL
EXTENSTION_URL = os.getenv('EXTENSTION_URL')
EXTENSION_ID = os.getenv('EXTENSION_ID')
IAM_URL = os.getenv('IAM_URL')
SOCKET_IO_SERVER = os.getenv('SOCKET_IO_SERVER')
GRAPHQL_URL = os.getenv('GRAPHQL_URL')
EXTENSION_DOWNLOAD_LINK = os.getenv('EXTENSION_DOWNLOAD_LINK')
DESKTOP_WALLET_URL = os.getenv('DESKTOP_WALLET_URL')
DESKTOP_WALLET_PORTS = os.getenv('DESKTOP_WALLET_PORTS', '3000,3001,3002')
DESKTOP_WALLET_PROTOCOL = os.getenv('DESKTOP_WALLET_PROTOCOL', 'http')

STATIC_URL = '/static/'
MEDIA_URL = '/media/'

STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "static"),
]
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Allow all hosts (adjust in production)
ALLOWED_HOSTS = ['*']  # For production, change this to a list of allowed domains.
CSRF_TRUSTED_ORIGINS = [
    "https://octa.dubaicustoms.ai"
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'ai_training_platform_app',
    'rest_framework',
    'corsheaders',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    # 'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'ai_training_platform.urls'
ASGI_APPLICATION = 'ai_training_platform.asgi.application'

# Channel layers configuration (ensure Redis is running)
# CHANNEL_LAYERS = {
#     'default': {
#         'BACKEND': 'channels_redis.core.RedisChannelLayer',
#         'CONFIG': {
#             "hosts": [('127.0.0.1', 6379)],
#         },
#     },
# }

# REST framework configuration
REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
}

# **Fixed Templates Configuration**
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],  # This is now correct
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'ai_training_platform_app.context_processors.get_extension_id',

            ],
        },
    },
]

# WSGI application configuration
WSGI_APPLICATION = 'ai_training_platform.wsgi.application'

# Database configuration using environment variables (make sure .env has these values)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DATABASE_NAME'),
        'USER': os.getenv('DATABASE_USER'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD'),
        'HOST': os.getenv('DATABASE_HOST'),
        'PORT': os.getenv('DATABASE_PORT'),
    }
}

# Password validation configuration
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Localization settings
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Default auto field for new models
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOWED_ORIGINS = [
    os.getenv('SOCKET_IO_SERVER')
]