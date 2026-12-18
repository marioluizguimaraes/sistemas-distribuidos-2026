from rest_framework.exceptions import ValidationError
from rest_framework.views import exception_handler

# Mensagens do simplejwt que não têm tradução para o português.
MENSAGENS = {
    "token_not_valid": "Token inválido ou expirado. Faça login de novo.",
}


def tratar_erros(exc, context):
    """Deixa todo erro do gateway no mesmo formato: {"erro": ..., "codigo": ..., "detalhes": ...}."""
    resposta = exception_handler(exc, context)
    if resposta is None:
        return None

    if isinstance(exc, ValidationError):
        resposta.data = {"erro": "Dados inválidos.", "codigo": "DadosInvalidos", "detalhes": resposta.data}
    elif isinstance(resposta.data, dict) and "detail" in resposta.data:
        codigo = getattr(resposta.data["detail"], "code", None) or getattr(exc, "default_code", None)
        resposta.data = {"erro": MENSAGENS.get(codigo, str(resposta.data["detail"])), "codigo": codigo}
    return resposta
