"""
Rotas públicas do gateway. Cada rota decide para qual API interna repassar:
pratos, pedidos e vendas -> api-rest (JSON); recibo e extrato -> api-soap (SOAP).
Os ids de usuário enviados às APIs vêm sempre do token, nunca do corpo da requisição.

Qualquer usuário vende (cadastra pratos) e compra (faz pedidos). Um pedido é dividido
em uma venda por vendedor; o vendedor confirma a venda e o recibo é emitido pelo SOAP.
"""

from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenViewBase

from . import serializers as s
from .clientes import ErroServico, nao_achado, rest, soap
from .hateoas import com_links_meu_prato, com_links_pedido, com_links_venda, link, links_raiz, nomes, prato_publico

ERRO_PADRAO = {
    401: OpenApiResponse(s.ErroSaida, "Token ausente, inválido ou expirado."),
    503: OpenApiResponse(s.ErroSaida, "Serviço interno fora do ar."),
}
NAO_ENCONTRADA = {404: OpenApiResponse(s.ErroSaida, "Não existe ou não é do usuário.")}


# ---------------------------------------------------------------- acesso aos recursos do usuário


def _meu_prato(request, prato_id):
    prato = rest("GET", f"/pratos/{prato_id}/", nao_encontrado="Prato")
    if prato["vendedor_id"] != request.user.id:
        raise nao_achado("Prato")  # não revela pratos de outros
    return prato


def _venda_visivel(request, venda_id):
    """A venda só é visível para o comprador e o vendedor dela."""
    venda = rest("GET", f"/vendas/{venda_id}/", nao_encontrado="Venda")
    if request.user.id not in (venda["comprador_id"], venda["vendedor_id"]):
        raise nao_achado("Venda")
    return venda


def _resposta_venda(request, venda):
    usuarios = nomes([venda["comprador_id"], venda["vendedor_id"]])
    return Response(com_links_venda(venda, request.user.id, usuarios))


def _mudar_status(venda_id, novo):
    return rest("PATCH", f"/vendas/{venda_id}/", nao_encontrado="Venda", json={"status": novo})


# ---------------------------------------------------------------- início e autenticação


class RaizView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Início"], auth=[], summary="Ponto de entrada: links para tudo o que dá para fazer",
                   responses=s.RaizSaida)
    def get(self, request):
        autenticado = request.user.is_authenticated
        mensagem = f"Olá, {request.user.username}." if autenticado else "Entre ou crie uma conta para comprar e vender."
        return Response({"mensagem": mensagem, "_links": links_raiz(autenticado)})


class LoginView(TokenViewBase):
    serializer_class = s.LoginSerializer

    @extend_schema(tags=["Autenticação"], auth=[], summary="Login: devolve o token JWT (validade de 2 horas)",
                   responses={200: s.LoginSaida, 401: OpenApiResponse(s.ErroSaida, "Usuário ou senha inválidos.")})
    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        resposta.data["_links"] = links_raiz(autenticado=True)
        return resposta


class CadastroView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Autenticação"], auth=[], request=s.CadastroEntrada,
                   summary="Criar conta: já devolve o token, sem precisar fazer login",
                   responses={201: s.LoginSaida, 400: OpenApiResponse(s.ErroSaida, "Usuário já existe ou dados inválidos.")})
    def post(self, request):
        entrada = s.CadastroEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = entrada.save()
        return Response({**s.token_para(usuario), "_links": links_raiz(autenticado=True)}, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------- pratos (api-rest)


class PratosView(APIView):
    @extend_schema(tags=["Pratos"], summary="Cardápio: pratos à venda de outros usuários (api-rest)",
                   responses={200: s.ListaPratosSaida, **ERRO_PADRAO})
    def get(self, request):
        pratos = rest("GET", "/pratos/", params={"exceto_vendedor": request.user.id})
        usuarios = nomes(p["vendedor_id"] for p in pratos)
        return Response({
            "pratos": [prato_publico(p, usuarios) for p in pratos],
            "_links": {"self": link("pratos"), "criar_pedido": link("pedidos", "POST"), "raiz": link("raiz")},
        })

    @extend_schema(tags=["Pratos"], summary="Cadastrar um prato para vender (api-rest)", request=s.PratoEntrada,
                   responses={201: s.MeuPratoSaida, 400: OpenApiResponse(s.ErroSaida, "Dados inválidos."), **ERRO_PADRAO})
    def post(self, request):
        entrada = s.PratoEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = {**entrada.validated_data, "preco": str(entrada.validated_data["preco"])}  # Decimal não vai em JSON
        prato = rest("POST", "/pratos/", json={**dados, "vendedor_id": request.user.id})
        return Response(com_links_meu_prato(prato), status=status.HTTP_201_CREATED)


class MeusPratosView(APIView):
    @extend_schema(tags=["Pratos"], summary="Meus pratos à venda e pausados (api-rest)",
                   responses={200: s.ListaMeusPratosSaida, **ERRO_PADRAO})
    def get(self, request):
        pratos = rest("GET", "/pratos/", params={"vendedor_id": request.user.id})
        return Response({
            "pratos": [com_links_meu_prato(p) for p in pratos],
            "_links": {"self": link("meus-pratos"), "cadastrar_prato": link("pratos", "POST"), "vendas": link("vendas")},
        })


class PausarPratoView(APIView):
    disponivel = False

    @extend_schema(tags=["Pratos"], request=None, summary="Pausar a venda de um prato meu (api-rest)",
                   responses={200: s.MeuPratoSaida, **NAO_ENCONTRADA, **ERRO_PADRAO})
    def post(self, request, id):
        _meu_prato(request, id)
        prato = rest("PATCH", f"/pratos/{id}/", nao_encontrado="Prato", json={"disponivel": self.disponivel})
        return Response(com_links_meu_prato(prato))


class ReativarPratoView(PausarPratoView):
    disponivel = True

    @extend_schema(tags=["Pratos"], request=None, summary="Voltar a vender um prato meu (api-rest)",
                   responses={200: s.MeuPratoSaida, **NAO_ENCONTRADA, **ERRO_PADRAO})
    def post(self, request, id):
        return super().post(request, id)


# ---------------------------------------------------------------- pedidos: o lado de quem compra (api-rest)


class PedidosView(APIView):
    @extend_schema(tags=["Compras"], operation_id="pedidos_listar", summary="Meus pedidos, como comprador (api-rest)",
                   responses={200: s.ListaPedidosSaida, **ERRO_PADRAO})
    def get(self, request):
        pedidos = rest("GET", "/pedidos/", params={"comprador_id": request.user.id})
        return Response({
            "pedidos": [com_links_pedido(p, request.user.id) for p in pedidos],
            "_links": {"self": link("pedidos"), "criar_pedido": link("pedidos", "POST"), "pratos": link("pratos")},
        })

    @extend_schema(tags=["Compras"], summary="Fazer pedido, com pratos de um ou mais vendedores (api-rest)",
                   description="O pedido é dividido em uma venda por vendedor. Cada vendedor confirma a sua.",
                   request=s.PedidoEntrada,
                   responses={201: s.PedidoSaida, 400: OpenApiResponse(s.ErroSaida, "Itens inválidos ou prato próprio."), **ERRO_PADRAO})
    def post(self, request):
        entrada = s.PedidoEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = rest("POST", "/pedidos/", json={"comprador_id": request.user.id, **entrada.validated_data})
        return Response(com_links_pedido(pedido, request.user.id), status=status.HTTP_201_CREATED)


class PedidoView(APIView):
    @extend_schema(tags=["Compras"], operation_id="pedidos_detalhe", summary="Detalhe do pedido e das suas vendas (api-rest)",
                   responses={200: s.PedidoSaida, **NAO_ENCONTRADA, **ERRO_PADRAO})
    def get(self, request, id):
        pedido = rest("GET", f"/pedidos/{id}/", nao_encontrado="Pedido")
        if pedido["comprador_id"] != request.user.id:
            raise nao_achado("Pedido")
        return Response(com_links_pedido(pedido, request.user.id))


# ---------------------------------------------------------------- vendas: o lado de quem vende


class VendasView(APIView):
    @extend_schema(tags=["Vendas"], operation_id="vendas_listar", summary="Minhas vendas, como vendedor (api-rest)",
                   responses={200: s.ListaVendasSaida, **ERRO_PADRAO})
    def get(self, request):
        vendas = rest("GET", "/vendas/", params={"vendedor_id": request.user.id})
        usuarios = nomes([v["comprador_id"] for v in vendas] + [request.user.id])
        return Response({
            "vendas": [com_links_venda(v, request.user.id, usuarios) for v in vendas],
            "_links": {"self": link("vendas"), "meus_pratos": link("meus-pratos"), "extrato": link("extrato")},
        })


class VendaView(APIView):
    @extend_schema(tags=["Vendas"], operation_id="vendas_detalhe",
                   summary="Detalhe da venda, para o comprador ou o vendedor (api-rest)",
                   responses={200: s.VendaSaida, **NAO_ENCONTRADA, **ERRO_PADRAO})
    def get(self, request, id):
        return _resposta_venda(request, _venda_visivel(request, id))


class ConfirmarVendaView(APIView):
    @extend_schema(
        tags=["Vendas"], request=None,
        summary="Vendedor confirma a venda e o recibo é emitido (api-rest + api-soap emitirRecibo)",
        description="Marca a venda como CONFIRMADO na api-rest e chama a operação SOAP emitirRecibo. "
                    "Se o serviço financeiro estiver fora do ar, a venda fica confirmada sem recibo e o link "
                    "'emitir_recibo' permite tentar de novo.",
        responses={200: s.VendaSaida, 403: OpenApiResponse(s.ErroSaida, "Só o vendedor confirma."), **NAO_ENCONTRADA,
                   409: OpenApiResponse(s.ErroSaida, "Venda cancelada ou recibo já emitido."), **ERRO_PADRAO},
    )
    def post(self, request, id):
        venda = _venda_visivel(request, id)
        if venda["vendedor_id"] != request.user.id:
            raise ErroServico(403, "Só o vendedor pode confirmar a venda.", "ApenasVendedor")
        if venda["status"] == "CANCELADO":
            raise ErroServico(409, "Venda cancelada não pode ser confirmada.", "VendaCancelada")
        if venda["status"] == "CRIADO":
            _mudar_status(id, "CONFIRMADO")
        soap("emitirRecibo", vendaId=id)  # o recibo é gravado no banco pela api-soap
        return _resposta_venda(request, rest("GET", f"/vendas/{id}/", nao_encontrado="Venda"))


class CancelarVendaView(APIView):
    @extend_schema(tags=["Vendas"], request=None, summary="Comprador ou vendedor cancela a venda (api-rest)",
                   responses={200: s.VendaSaida, **NAO_ENCONTRADA,
                              409: OpenApiResponse(s.ErroSaida, "Venda já confirmada ou cancelada."), **ERRO_PADRAO})
    def post(self, request, id):
        _venda_visivel(request, id)
        return _resposta_venda(request, _mudar_status(id, "CANCELADO"))


# ---------------------------------------------------------------- financeiro (api-soap)


class ExtratoView(APIView):
    @extend_schema(tags=["Financeiro"], parameters=[s.ExtratoParametros],
                   summary="Extrato de compras e vendas no período (api-soap consultarExtrato)",
                   responses={200: s.ExtratoSaida, 400: OpenApiResponse(s.ErroSaida, "Período inválido."), **ERRO_PADRAO})
    def get(self, request):
        parametros = s.ExtratoParametros(data=request.query_params)
        parametros.is_valid(raise_exception=True)
        hoje = timezone.localdate()
        inicio = parametros.validated_data.get("inicio", hoje.replace(day=1))
        fim = parametros.validated_data.get("fim", hoje)

        extrato = soap("consultarExtrato", usuarioId=request.user.id, dataInicio=inicio, dataFim=fim)
        lancamentos = extrato.lancamentos.Lancamento if extrato.lancamentos is not None else []
        return Response({
            "data_inicio": extrato.dataInicio,
            "data_fim": extrato.dataFim,
            "quantidade_compras": extrato.quantidadeCompras,
            "quantidade_vendas": extrato.quantidadeVendas,
            "total_gasto": extrato.totalGasto,
            "total_recebido": extrato.totalRecebido,
            "lancamentos": [
                {
                    "tipo": l.tipo,
                    "numero": l.numero,
                    "pedido_id": l.pedidoId,
                    "venda_id": l.vendaId,
                    "subtotal": l.subtotal,
                    "taxa_servico": l.taxaServico,
                    "total": l.total,
                    "emitido_em": l.emitidoEm,
                    "_links": {"venda": link("venda", id=l.vendaId)},
                }
                for l in lancamentos
            ],
            "_links": {"self": link("extrato"), "pedidos": link("pedidos"), "vendas": link("vendas")},
        })
