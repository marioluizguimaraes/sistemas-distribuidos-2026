"""
Serviço SOAP financeiro do StrategiFood (Spyne, SOAP 1.1).

Contrato (WSDL em /ws/financeiro/?wsdl), namespace http://strategifood.com/financeiro:
  - emitirRecibo(pedidoId)                          -> Recibo
  - consultarExtrato(usuarioId, dataInicio, dataFim) -> Extrato

Entradas fora do contrato (campo faltando, data mal formatada, id < 1) são
barradas pelo validador lxml antes de chegar aqui, com Fault Client.SchemaValidationError.
Regras de negócio violadas geram os Faults Client.* abaixo.
"""

from decimal import ROUND_HALF_UP, Decimal as Dec

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from spyne import Array, ComplexModel, Date, DateTime, Decimal, Integer, ServiceBase, Unicode, rpc
from spyne.model.fault import Fault

from .models import Pedido, Recibo as ReciboDB

NS = "http://strategifood.com/financeiro"
TAXA_SERVICO = Dec("0.10")
CENTAVOS = Dec("0.01")

# Tipos de entrada obrigatórios: o WSDL publica minOccurs=1 e o lxml rejeita o que faltar.
# type_name e __namespace__ dão a esses tipos um nome próprio no XSD do WSDL, no namespace do serviço.
IdObrigatorio = Integer(min_occurs=1, nillable=False, ge=1, type_name="IdPositivo", __namespace__=NS)
DataObrigatoria = Date(min_occurs=1, nillable=False)
# Dinheiro só aparece na saída e sempre vem preenchido, por isso já nasce obrigatório.
Dinheiro = Decimal(fraction_digits=2, min_occurs=1, nillable=False, type_name="Dinheiro", __namespace__=NS)


def sempre(tipo):
    """Campo de saída que sempre vem preenchido: minOccurs=1 e sem nillable no WSDL.
    Sem isso, clientes gerados (ex.: wsimport) tratam cada campo como opcional e anulável."""
    return tipo.customize(min_occurs=1, nillable=False)


class Recibo(ComplexModel):
    __namespace__ = NS
    _type_info = [
        ("numero", sempre(Unicode)),
        ("pedidoId", sempre(Integer)),
        ("subtotal", Dinheiro),
        ("taxaServico", Dinheiro),
        ("total", Dinheiro),
        ("emitidoEm", sempre(DateTime)),
    ]


class Extrato(ComplexModel):
    __namespace__ = NS
    _type_info = [
        ("usuarioId", sempre(Integer)),
        ("dataInicio", sempre(Date)),
        ("dataFim", sempre(Date)),
        ("quantidadePedidos", sempre(Integer)),
        ("totalGasto", Dinheiro),
        ("recibos", sempre(Array(Recibo))),
    ]


def _para_soap(recibo):
    return Recibo(
        numero=recibo.numero,
        pedidoId=recibo.pedido_id,
        subtotal=recibo.subtotal,
        taxaServico=recibo.taxa_servico,
        total=recibo.total,
        emitidoEm=timezone.localtime(recibo.emitido_em),  # horário de Brasília, não UTC
    )


class FinanceiroService(ServiceBase):
    @rpc(IdObrigatorio, _returns=Recibo)
    def emitirRecibo(ctx, pedidoId):
        pedido = Pedido.objects.filter(pk=pedidoId).first()
        if pedido is None:
            raise Fault("Client.PedidoNaoEncontrado", f"Pedido {pedidoId} não existe.")
        if pedido.status != "CONFIRMADO":
            raise Fault(
                "Client.PedidoNaoConfirmado",
                f"Pedido {pedidoId} está {pedido.status}. Só pedidos CONFIRMADO geram recibo.",
            )
        if ReciboDB.objects.filter(pedido_id=pedidoId).exists():
            raise Fault("Client.ReciboJaEmitido", f"O recibo do pedido {pedidoId} já foi emitido.")

        subtotal = sum((i.quantidade * i.preco_unitario for i in pedido.itens.all()), Dec("0"))
        taxa = (subtotal * TAXA_SERVICO).quantize(CENTAVOS, ROUND_HALF_UP)
        agora = timezone.now()
        try:
            with transaction.atomic():
                recibo = ReciboDB.objects.create(
                    pedido=pedido,
                    numero=f"SF-{agora.year}-{pedido.id:06d}",
                    subtotal=subtotal,
                    taxa_servico=taxa,
                    total=subtotal + taxa,
                    emitido_em=agora,
                )
        except IntegrityError:  # duas chamadas ao mesmo tempo para o mesmo pedido
            raise Fault("Client.ReciboJaEmitido", f"O recibo do pedido {pedidoId} já foi emitido.")
        return _para_soap(recibo)

    @rpc(IdObrigatorio, DataObrigatoria, DataObrigatoria, _returns=Extrato)
    def consultarExtrato(ctx, usuarioId, dataInicio, dataFim):
        if dataInicio > dataFim:
            raise Fault(
                "Client.PeriodoInvalido",
                f"dataInicio ({dataInicio}) é posterior a dataFim ({dataFim}).",
            )
        recibos = ReciboDB.objects.filter(
            pedido__usuario_id=usuarioId,
            emitido_em__date__gte=dataInicio,
            emitido_em__date__lte=dataFim,
        ).order_by("emitido_em")
        return Extrato(
            usuarioId=usuarioId,
            dataInicio=dataInicio,
            dataFim=dataFim,
            quantidadePedidos=recibos.count(),
            # A soma no SQLite perde a precisão decimal: arredonda de volta para centavos.
            totalGasto=(recibos.aggregate(t=Sum("total"))["t"] or Dec("0")).quantize(CENTAVOS),
            recibos=[_para_soap(r) for r in recibos],
        )
