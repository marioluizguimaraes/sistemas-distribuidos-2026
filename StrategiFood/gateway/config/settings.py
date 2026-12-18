"""
Configuração do API Gateway do StrategiFood.

É o único serviço exposto na rede: valida o JWT, monta os links HATEOAS
e repassa as chamadas para a api-rest (JSON) e a api-soap (SOAP/XML).
Neste banco, o gateway só é dono das tabelas de usuário do Django.
"""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("GATEWAY_SECRET_KEY", "dev-strategifood-gateway-troque-em-producao")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "api",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    },
]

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

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# O token vai no cabeçalho Authorization, sem cookies, então liberar
# qualquer origem não expõe sessão e evita problema com o IP do laboratório.
CORS_ALLOW_ALL_ORIGINS = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "api.erros.tratar_erros",
    # Respostas montadas à mão (dados das APIs internas) podem ter Decimal: sai como número.
    "COERCE_DECIMAL_TO_STRING": False,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=2),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "StrategiFood API Gateway",
    "DESCRIPTION": "Ponto único de acesso ao StrategiFood, onde qualquer usuário compra e vende pratos: cadastro, pratos, pedidos, vendas, recibo e extrato.",
    "VERSION": "1.0.0",
    "COMPONENT_SPLIT_REQUEST": True,
    "SERVE_INCLUDE_SCHEMA": False,
    # Arquivos do Swagger UI servidos pelo próprio gateway: funciona sem internet no laboratório.
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
    "TAGS": [
        {"name": "Início"},
        {"name": "Autenticação", "description": "Crie uma conta ou faça login e use o botão Authorize com o token."},
        {"name": "Pratos", "description": "Qualquer usuário cadastra pratos para vender."},
        {"name": "Compras", "description": "Pedidos do comprador. Cada pedido vira uma venda por vendedor."},
        {"name": "Vendas", "description": "O vendedor confirma a venda e o recibo é emitido pelo serviço SOAP."},
        {"name": "Financeiro", "description": "Repassado ao serviço SOAP (api-soap)."},
    ],
}

# Endereços das APIs internas, que só escutam em 127.0.0.1.
API_REST_URL = os.environ.get("API_REST_URL", "http://127.0.0.1:8001")
API_SOAP_WSDL = os.environ.get("API_SOAP_WSDL", "http://127.0.0.1:8002/ws/financeiro/?wsdl")
