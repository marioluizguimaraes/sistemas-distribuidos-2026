"""
Configuração da api-soap do StrategiFood (recibo e extrato via SOAP/Spyne).

API interna: escuta só em 127.0.0.1. Não cria tabelas nem roda migrate:
lê e grava nas tabelas criadas pela api-rest, com models managed = False.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("API_SOAP_SECRET_KEY", "dev-strategifood-api-soap-troque-em-producao")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "financeiro",
]

MIDDLEWARE = []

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

# Pelo SOAP 1.1, todo Fault volta com HTTP 500. Sem este ajuste, cada chamada inválida
# (que é esperada, ex.: na demonstração) imprimiria um stack trace no terminal.
# Erros reais do servidor continuam aparecendo pelo logger "spyne.application".
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "loggers": {
        "spyne.application.client": {"level": "CRITICAL"},
        "django.request": {"level": "CRITICAL"},
    },
}
