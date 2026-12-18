"""
Serviço SOAP financeiro do StrategiFood (Spyne, SOAP 1.1).

Contrato (WSDL em /ws/financeiro/?wsdl), namespace http://strategifood.com/financeiro:
  - emitirRecibo(vendaId)                           -> Recibo
  - consultarExtrato(usuarioId, dataInicio, dataFim) -> Extrato (compras e vendas)

Um pedido é dividido em uma venda por vendedor; cada venda confirmada tem um recibo.
O comprador paga o total (subtotal + taxa de serviço de 10%); o vendedor recebe o
subtotal, e a taxa fica com a plataforma.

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

from .models import Recibo as ReciboDB, Venda

NS = "http://strategifood.com/financeiro"
TAXA_SERVICO = Dec("0.10")
CENTAVOS = Dec("0.01")

# Tipos de entrada obrigatórios: o WSDL publica minOccurs=1 e o lxml rejeita o que faltar.
# type_name e __namespace__ dão a esses tipos um nome próprio no XSD do WSDL, no namespace do serviço.
IdObrigatorio = Integer(min_occurs=1, nillable=False, ge=1, type_name="IdPositivo", __namespace__=NS)
DataObrigatoria = Date(min_occurs=1, nillable=False)
# Dinheiro e TipoLancamento só aparecem na saída e sempre vêm preenchidos, por isso já nascem obrigatórios.
Dinheiro = Decimal(fraction_digits=2, min_occurs=1, nillable=False, type_name="Dinheiro", __namespace__=NS)
TipoLancamento = Unicode(
    values=["COMPRA", "VENDA"], min_occurs=1, nillable=False, type_name="TipoLancamento", __namespace__=NS
)


def sempre(tipo):
    """Campo de saída que sempre vem preenchido: minOccurs=1 e sem nillable no WSDL.
    Sem isso, clientes gerados (ex.: wsimport) tratam cada campo como opcional e anulável."""
    return tipo.customize(min_occurs=1, nillable=False)


CAMPOS_RECIBO = [
    ("numero", sempre(Unicode)),
    ("pedidoId", sempre(Integer)),
    ("vendaId", sempre(Integer)),
    ("subtotal", Dinheiro),
    ("taxaServico", Dinheiro),
    ("total", Dinheiro),
    ("emitidoEm", sempre(DateTime)),
]


class Recibo(ComplexModel):
    __namespace__ = NS
    _type_info = CAMPOS_RECIBO


class Lancamento(ComplexModel):
    """Um recibo visto por um usuário: COMPRA se ele comprou, VENDA se ele vendeu."""

    __namespace__ = NS
    _type_info = [("tipo", TipoLancamento)] + CAMPOS_RECIBO


class Extrato(ComplexModel):
    __namespace__ = NS
    _type_info = [
        ("usuarioId", sempre(Integer)),
        ("dataInicio", sempre(Date)),
        ("dataFim", sempre(Date)),
        ("quantidadeCompras", sempre(Integer)),
        ("quantidadeVendas", sempre(Integer)),
        ("totalGasto", Dinheiro),
        ("totalRecebido", Dinheiro),
        ("lancamentos", sempre(Array(Lancamento))),
    ]


def _campos(recibo):
    return dict(
        numero=recibo.numero,
        pedidoId=recibo.venda.pedido_id,
        vendaId=recibo.venda_id,
        subtotal=recibo.subtotal,
        taxaServico=recibo.taxa_servico,
        total=recibo.total,
        emitidoEm=timezone.localtime(recibo.emitido_em),  # horário de Brasília, não UTC
    )


def _soma(recibos, campo):
    # A soma no SQLite perde a precisão decimal: arredonda de volta para centavos.
    return (recibos.aggregate(t=Sum(campo))["t"] or Dec("0")).quantize(CENTAVOS)


class FinanceiroService(ServiceBase):
    @rpc(IdObrigatorio, _returns=Recibo)
    def emitirRecibo(ctx, vendaId):
        venda = Venda.objects.filter(pk=vendaId).first()
        if venda is None:
            raise Fault("Client.VendaNaoEncontrada", f"Venda {vendaId} não existe.")
        if venda.status != "CONFIRMADO":
            raise Fault(
                "Client.VendaNaoConfirmada",
                f"Venda {vendaId} está {venda.status}. Só vendas CONFIRMADO geram recibo.",
            )
        if ReciboDB.objects.filter(venda_id=vendaId).exists():
            raise Fault("Client.ReciboJaEmitido", f"O recibo da venda {vendaId} já foi emitido.")

        subtotal = sum((i.quantidade * i.preco_unitario for i in venda.itens.all()), Dec("0"))
        taxa = (subtotal * TAXA_SERVICO).quantize(CENTAVOS, ROUND_HALF_UP)
        agora = timezone.now()
        try:
            with transaction.atomic():
                recibo = ReciboDB.objects.create(
                    venda=venda,
                    numero=f"SF-{agora.year}-{venda.id:06d}",
                    subtotal=subtotal,
                    taxa_servico=taxa,
                    total=subtotal + taxa,
                    emitido_em=agora,
                )
        except IntegrityError:  # duas chamadas ao mesmo tempo para a mesma venda
            raise Fault("Client.ReciboJaEmitido", f"O recibo da venda {vendaId} já foi emitido.")
        return Recibo(**_campos(recibo))

    @rpc(IdObrigatorio, DataObrigatoria, DataObrigatoria, _returns=Extrato)
    def consultarExtrato(ctx, usuarioId, dataInicio, dataFim):
        if dataInicio > dataFim:
            raise Fault(
                "Client.PeriodoInvalido",
                f"dataInicio ({dataInicio}) é posterior a dataFim ({dataFim}).",
            )
        periodo = ReciboDB.objects.select_related("venda").filter(
            emitido_em__date__gte=dataInicio, emitido_em__date__lte=dataFim
        )
        compras = periodo.filter(venda__pedido__comprador_id=usuarioId)
        vendas = periodo.filter(venda__vendedor_id=usuarioId)
        lancamentos = sorted(
            [("COMPRA", r) for r in compras] + [("VENDA", r) for r in vendas],
            key=lambda par: par[1].emitido_em,
        )
        return Extrato(
            usuarioId=usuarioId,
            dataInicio=dataInicio,
            dataFim=dataFim,
            quantidadeCompras=compras.count(),
            quantidadeVendas=vendas.count(),
            totalGasto=_soma(compras, "total"),  # o comprador paga subtotal + taxa
            totalRecebido=_soma(vendas, "subtotal"),  # o vendedor recebe o subtotal
            lancamentos=[Lancamento(tipo=tipo, **_campos(r)) for tipo, r in lancamentos],
        )
