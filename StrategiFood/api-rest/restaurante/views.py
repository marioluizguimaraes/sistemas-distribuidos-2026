"""
Rotas internas de cardápio e pedidos. Quem chama é só o gateway, que já
validou o JWT e repassa o usuario_id tirado do token.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Pedido, Prato
from .serializers import PedidoNovoSerializer, PedidoSerializer, PratoSerializer

# Transições permitidas: só um pedido CRIADO pode ser confirmado ou cancelado.
NOVOS_STATUS = {Pedido.CONFIRMADO, Pedido.CANCELADO}


def _pedidos():
    return Pedido.objects.select_related("recibo").prefetch_related("itens__prato")


@api_view(["GET"])
def pratos(request):
    cardapio = Prato.objects.filter(disponivel=True)
    return Response(PratoSerializer(cardapio, many=True).data)


@api_view(["GET", "POST"])
def pedidos(request):
    if request.method == "GET":
        usuario_id = request.query_params.get("usuario_id")
        if not usuario_id:
            return Response({"erro": "Informe usuario_id."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PedidoSerializer(_pedidos().filter(usuario_id=usuario_id), many=True).data)

    entrada = PedidoNovoSerializer(data=request.data)
    entrada.is_valid(raise_exception=True)
    with transaction.atomic():
        pedido = entrada.save()
    return Response(PedidoSerializer(_pedidos().get(pk=pedido.pk)).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH"])
def pedido_detalhe(request, pedido_id):
    pedido = get_object_or_404(_pedidos(), pk=pedido_id)

    if request.method == "PATCH":
        novo = request.data.get("status")
        if novo not in NOVOS_STATUS:
            return Response(
                {"erro": f"status deve ser um de {sorted(NOVOS_STATUS)}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if pedido.status != Pedido.CRIADO:
            return Response(
                {"erro": f"Pedido já está {pedido.status} e não pode mais mudar de status."},
                status=status.HTTP_409_CONFLICT,
            )
        pedido.status = novo
        pedido.save(update_fields=["status"])

    return Response(PedidoSerializer(pedido).data)
