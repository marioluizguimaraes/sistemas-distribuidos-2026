"""
Rotas públicas do gateway. Cada rota decide para qual API interna repassar:
cardápio e pedidos -> api-rest (JSON); recibo e extrato -> api-soap (SOAP).
O usuario_id enviado às APIs vem sempre do token, nunca do corpo da requisição.
"""

from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenViewBase

from . import serializers as s
from .clientes import ErroServico, rest, soap
from .hateoas import com_links_pedido, link, links_raiz

ERRO_PADRAO = {
    401: OpenApiResponse(s.ErroSaida, "Token ausente, inválido ou expirado."),
    503: OpenApiResponse(s.ErroSaida, "Serviço interno fora do ar."),
}


def _pedido_do_usuario(request, pedido_id):
    """Busca o pedido na api-rest e garante que pertence ao usuário do token."""
    pedido = rest("GET", f"/pedidos/{pedido_id}/")
    if pedido["usuario_id"] != request.user.id:
        raise ErroServico(404, "Pedido não encontrado.", "PedidoNaoEncontrado")  # não revela pedidos de outros
    return pedido


def _mudar_status(pedido_id, novo):
    return rest("PATCH", f"/pedidos/{pedido_id}/", json={"status": novo})


class RaizView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Início"], auth=[], summary="Ponto de entrada: links para tudo o que dá para fazer",
                   responses=s.RaizSaida)
    def get(self, request):
        autenticado = request.user.is_authenticated
        mensagem = f"Olá, {request.user.username}." if autenticado else "Faça login para acessar o StrategiFood."
        return Response({"mensagem": mensagem, "_links": links_raiz(autenticado)})


class LoginView(TokenViewBase):
    serializer_class = s.LoginSerializer

    @extend_schema(tags=["Autenticação"], auth=[], summary="Login: devolve o token JWT (validade de 2 horas)",
                   responses={200: s.LoginSaida, 401: OpenApiResponse(s.ErroSaida, "Usuário ou senha inválidos.")})
    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        resposta.data["_links"] = links_raiz(autenticado=True)
        return resposta


class PratosView(APIView):
    @extend_schema(tags=["Cardápio"], summary="Cardápio (api-rest)", responses={200: s.ListaPratosSaida, **ERRO_PADRAO})
    def get(self, request):
        return Response({
            "pratos": rest("GET", "/pratos/"),
            "_links": {"self": link("pratos"), "criar_pedido": link("pedidos", "POST"), "raiz": link("raiz")},
        })


class PedidosView(APIView):
    @extend_schema(tags=["Pedidos"], operation_id="pedidos_listar", summary="Meus pedidos (api-rest)", responses={200: s.ListaPedidosSaida, **ERRO_PADRAO})
    def get(self, request):
        pedidos = rest("GET", "/pedidos/", params={"usuario_id": request.user.id})
        return Response({
            "pedidos": [com_links_pedido(p) for p in pedidos],
            "_links": {
                "self": link("pedidos"),
                "criar_pedido": link("pedidos", "POST"),
                "pratos": link("pratos"),
                "extrato": link("extrato"),
            },
        })

    @extend_schema(tags=["Pedidos"], summary="Fazer pedido (api-rest)", request=s.PedidoEntrada,
                   responses={201: s.PedidoSaida, 400: OpenApiResponse(s.ErroSaida, "Itens inválidos."), **ERRO_PADRAO})
    def post(self, request):
        entrada = s.PedidoEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = rest("POST", "/pedidos/", json={"usuario_id": request.user.id, **entrada.validated_data})
        return Response(com_links_pedido(pedido), status=status.HTTP_201_CREATED)


class PedidoView(APIView):
    @extend_schema(tags=["Pedidos"], operation_id="pedidos_detalhe", summary="Detalhe do pedido, com recibo se houver (api-rest)",
                   responses={200: s.PedidoSaida, 404: OpenApiResponse(s.ErroSaida, "Pedido não encontrado."), **ERRO_PADRAO})
    def get(self, request, id):
        return Response(com_links_pedido(_pedido_do_usuario(request, id)))


class ConfirmarPedidoView(APIView):
    @extend_schema(
        tags=["Pedidos"], request=None,
        summary="Confirmar pedido e emitir o recibo (api-rest + api-soap emitirRecibo)",
        description="Marca o pedido como CONFIRMADO na api-rest e chama a operação SOAP emitirRecibo. "
                    "Se o serviço financeiro estiver fora do ar, o pedido fica confirmado sem recibo e o link "
                    "'emitir_recibo' permite tentar de novo.",
        responses={200: s.PedidoSaida, 404: OpenApiResponse(s.ErroSaida, "Pedido não encontrado."),
                   409: OpenApiResponse(s.ErroSaida, "Pedido cancelado ou recibo já emitido."), **ERRO_PADRAO},
    )
    def post(self, request, id):
        pedido = _pedido_do_usuario(request, id)
        if pedido["status"] == "CANCELADO":
            raise ErroServico(409, "Pedido cancelado não pode ser confirmado.", "PedidoCancelado")
        if pedido["status"] == "CRIADO":
            _mudar_status(id, "CONFIRMADO")
        soap("emitirRecibo", pedidoId=id)  # o recibo é gravado no banco pela api-soap
        return Response(com_links_pedido(rest("GET", f"/pedidos/{id}/")))


class CancelarPedidoView(APIView):
    @extend_schema(tags=["Pedidos"], request=None, summary="Cancelar pedido (api-rest)",
                   responses={200: s.PedidoSaida, 404: OpenApiResponse(s.ErroSaida, "Pedido não encontrado."),
                              409: OpenApiResponse(s.ErroSaida, "Pedido já confirmado ou cancelado."), **ERRO_PADRAO})
    def post(self, request, id):
        _pedido_do_usuario(request, id)
        return Response(com_links_pedido(_mudar_status(id, "CANCELADO")))


class ExtratoView(APIView):
    @extend_schema(tags=["Financeiro"], parameters=[s.ExtratoParametros],
                   summary="Extrato de gastos no período (api-soap consultarExtrato)",
                   responses={200: s.ExtratoSaida, 400: OpenApiResponse(s.ErroSaida, "Período inválido."), **ERRO_PADRAO})
    def get(self, request):
        parametros = s.ExtratoParametros(data=request.query_params)
        parametros.is_valid(raise_exception=True)
        hoje = timezone.localdate()
        inicio = parametros.validated_data.get("inicio", hoje.replace(day=1))
        fim = parametros.validated_data.get("fim", hoje)

        extrato = soap("consultarExtrato", usuarioId=request.user.id, dataInicio=inicio, dataFim=fim)
        recibos = extrato.recibos.Recibo if extrato.recibos is not None else []
        return Response({
            "data_inicio": extrato.dataInicio,
            "data_fim": extrato.dataFim,
            "quantidade_pedidos": extrato.quantidadePedidos,
            "total_gasto": extrato.totalGasto,
            "recibos": [
                {
                    "numero": r.numero,
                    "pedido_id": r.pedidoId,
                    "subtotal": r.subtotal,
                    "taxa_servico": r.taxaServico,
                    "total": r.total,
                    "emitido_em": r.emitidoEm,
                    "_links": {"pedido": link("pedido", id=r.pedidoId)},
                }
                for r in recibos
            ],
            "_links": {"self": link("extrato"), "pedidos": link("pedidos")},
        })
