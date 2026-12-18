"""
Rotas internas de pratos, pedidos e vendas. Quem chama é só o gateway, que já
validou o JWT e repassa os ids de usuário tirados do token.
"""

from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Pedido, Prato, Venda
from .serializers import PedidoNovoSerializer, PedidoSerializer, PratoSerializer, VendaSerializer

# Transições permitidas: só uma venda CRIADO pode ser confirmada ou cancelada.
NOVOS_STATUS = {Venda.CONFIRMADO, Venda.CANCELADO}


def _vendas():
    return Venda.objects.select_related("pedido", "recibo").prefetch_related("itens__prato")


def _pedidos():
    return Pedido.objects.prefetch_related(Prefetch("vendas", queryset=_vendas()))


def _obrigatorio(request, nome):
    valor = request.query_params.get(nome)
    if not valor:
        return None, Response({"erro": f"Informe {nome}."}, status=status.HTTP_400_BAD_REQUEST)
    return valor, None


@api_view(["GET", "POST"])
def pratos(request):
    if request.method == "POST":
        entrada = PratoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        return Response(PratoSerializer(entrada.save()).data, status=status.HTTP_201_CREATED)

    # ?vendedor_id=X: todos os pratos do vendedor (para ele gerenciar).
    # Sem filtro: o cardápio, só pratos disponíveis; ?exceto_vendedor=X tira os do próprio usuário.
    vendedor_id = request.query_params.get("vendedor_id")
    if vendedor_id:
        lista = Prato.objects.filter(vendedor_id=vendedor_id)
    else:
        lista = Prato.objects.filter(disponivel=True)
        if request.query_params.get("exceto_vendedor"):
            lista = lista.exclude(vendedor_id=request.query_params["exceto_vendedor"])
    return Response(PratoSerializer(lista, many=True).data)


@api_view(["GET", "PATCH"])
def prato_detalhe(request, prato_id):
    prato = get_object_or_404(Prato, pk=prato_id)
    if request.method == "PATCH":
        disponivel = request.data.get("disponivel")
        if not isinstance(disponivel, bool):
            return Response({"erro": "disponivel deve ser true ou false."}, status=status.HTTP_400_BAD_REQUEST)
        prato.disponivel = disponivel
        prato.save(update_fields=["disponivel"])
    return Response(PratoSerializer(prato).data)


@api_view(["GET", "POST"])
def pedidos(request):
    if request.method == "GET":
        comprador_id, erro = _obrigatorio(request, "comprador_id")
        return erro or Response(PedidoSerializer(_pedidos().filter(comprador_id=comprador_id), many=True).data)

    entrada = PedidoNovoSerializer(data=request.data)
    entrada.is_valid(raise_exception=True)
    with transaction.atomic():
        pedido = entrada.save()
    return Response(PedidoSerializer(_pedidos().get(pk=pedido.pk)).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def pedido_detalhe(request, pedido_id):
    return Response(PedidoSerializer(get_object_or_404(_pedidos(), pk=pedido_id)).data)


@api_view(["GET"])
def vendas(request):
    vendedor_id, erro = _obrigatorio(request, "vendedor_id")
    return erro or Response(VendaSerializer(_vendas().filter(vendedor_id=vendedor_id), many=True).data)


@api_view(["GET", "PATCH"])
def venda_detalhe(request, venda_id):
    venda = get_object_or_404(_vendas(), pk=venda_id)

    if request.method == "PATCH":
        novo = request.data.get("status")
        if novo not in NOVOS_STATUS:
            return Response({"erro": f"status deve ser um de {sorted(NOVOS_STATUS)}."}, status=status.HTTP_400_BAD_REQUEST)
        if venda.status != Venda.CRIADO:
            return Response(
                {"erro": f"Venda já está {venda.status} e não pode mais mudar de status."},
                status=status.HTTP_409_CONFLICT,
            )
        venda.status = novo
        venda.save(update_fields=["status"])

    return Response(VendaSerializer(venda).data)
