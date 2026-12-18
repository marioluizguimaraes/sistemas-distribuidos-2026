"""
Configuração da api-rest do StrategiFood (cardápio e pedidos).

API interna: escuta só em 127.0.0.1 e é chamada apenas pelo gateway,
por isso não tem autenticação. É a dona das tabelas de domínio do banco.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("API_REST_SECRET_KEY", "dev-strategifood-api-rest-troque-em-producao")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "rest_framework",
    "restaurante",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Banco único, compartilhado pelos três projetos (ver PLANEJAMENTO.md, seção 2).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("STRATEGIFOOD_DB", BASE_DIR.parent / "database" / "strategifood.sqlite3"),
        "OPTIONS": {"timeout": 20},
    }
}

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Sem django.contrib.auth instalado: o DRF não pode tentar identificar usuário.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
    # Valores monetários saem como número no JSON, não como texto.
    "COERCE_DECIMAL_TO_STRING": False,
}
