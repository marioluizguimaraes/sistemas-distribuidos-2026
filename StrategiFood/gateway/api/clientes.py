"""
Acesso às duas APIs internas. O gateway fala JSON com a api-rest e SOAP com a api-soap,
e traduz os erros de cada uma para respostas HTTP com {"erro": ..., "codigo": ...}.
"""

import requests
import zeep
from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import APIException
from zeep.transports import Transport


class ErroServico(APIException):
    """Erro vindo de uma API interna, já no formato que o gateway devolve ao cliente."""

    def __init__(self, status_code, erro, codigo=None, detalhes=None):
        self.status_code = status_code
        corpo = {"erro": erro}
        if codigo:
            corpo["codigo"] = codigo
        if detalhes:
            corpo["detalhes"] = detalhes
        super().__init__(corpo)


def _indisponivel(servico):
    return ErroServico(
        status.HTTP_503_SERVICE_UNAVAILABLE, f"O serviço {servico} está indisponível no momento.", "ServicoIndisponivel"
    )


def nao_achado(recurso):
    """404 padrão. Também usado quando o recurso existe mas é de outro usuário, para não revelá-lo."""
    artigo = "a" if recurso.endswith("a") else "o"
    return ErroServico(404, f"{recurso} não encontrad{artigo}.", f"{recurso}NaoEncontrad{artigo}")


# ---------------------------------------------------------------- api-rest (JSON)

def rest(metodo, caminho, nao_encontrado="Recurso", **kwargs):
    """Chama a api-rest. nao_encontrado é o nome do recurso usado na mensagem de 404 (ex.: "Venda")."""
    try:
        resposta = requests.request(metodo, settings.API_REST_URL + caminho, timeout=5, **kwargs)
    except requests.RequestException:
        raise _indisponivel("de pratos e pedidos (api-rest)")

    if resposta.status_code < 400:
        return resposta.json()

    try:
        corpo = resposta.json()
    except ValueError:
        corpo = {}
    if resposta.status_code == 404:
        raise nao_achado(nao_encontrado)
    if "erro" in corpo:
        raise ErroServico(resposta.status_code, corpo["erro"])
    raise ErroServico(resposta.status_code, "Dados inválidos.", "DadosInvalidos", detalhes=corpo)


# ---------------------------------------------------------------- api-soap (SOAP/XML)

# Faults de regra de negócio que merecem um status HTTP mais específico que 400.
STATUS_POR_FAULT = {
    "VendaNaoEncontrada": status.HTTP_404_NOT_FOUND,
    "VendaNaoConfirmada": status.HTTP_409_CONFLICT,
    "ReciboJaEmitido": status.HTTP_409_CONFLICT,
}

_cliente_soap = None


def _servico_soap():
    """Lê o WSDL na primeira chamada e reaproveita o cliente. Se o serviço estiver
    fora do ar, tenta de novo na próxima chamada."""
    global _cliente_soap
    if _cliente_soap is None:
        _cliente_soap = zeep.Client(settings.API_SOAP_WSDL, transport=Transport(timeout=5, operation_timeout=10))
    return _cliente_soap.service


def soap(operacao, **parametros):
    try:
        return getattr(_servico_soap(), operacao)(**parametros)
    except zeep.exceptions.Fault as fault:
        # faultcode chega como "soap11env:Client.PeriodoInvalido": fica só "PeriodoInvalido".
        codigo = (fault.code or "").split(":")[-1]
        origem, _, nome = codigo.partition(".")
        if origem == "Server":
            raise ErroServico(status.HTTP_502_BAD_GATEWAY, "Erro interno no serviço financeiro.", codigo)
        raise ErroServico(STATUS_POR_FAULT.get(nome, status.HTTP_400_BAD_REQUEST), fault.message, nome or codigo)
    except requests.RequestException:
        raise _indisponivel("financeiro (api-soap)")
