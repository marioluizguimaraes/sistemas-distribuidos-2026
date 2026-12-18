from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from spyne import Application
from spyne.protocol.soap import Soap11
from spyne.server.django import DjangoApplication

from financeiro.service import NS, FinanceiroService

# SOAP 1.1 na entrada e na saída. validator="lxml" confere cada envelope contra o XSD do WSDL.
financeiro = DjangoApplication(
    Application(
        [FinanceiroService],
        tns=NS,
        name="FinanceiroService",
        in_protocol=Soap11(validator="lxml"),
        out_protocol=Soap11(),
    )
)

urlpatterns = [
    path("ws/financeiro/", csrf_exempt(financeiro)),
]
