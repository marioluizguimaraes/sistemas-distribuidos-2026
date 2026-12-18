"""
Serializers do gateway. Os de entrada validam o que o cliente envia; os de saída
existem para descrever as respostas no Swagger (os dados vêm das APIs internas).
"""

from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.auth.validators import UnicodeUsernameValidator
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainSerializer
from rest_framework_simplejwt.tokens import AccessToken

# ---------------------------------------------------------------- entrada


def token_para(usuario):
    """Só o token de acesso (2 horas, sem refresh)."""
    return {"access": str(AccessToken.for_user(usuario)), "usuario": usuario.username}


class LoginSerializer(TokenObtainSerializer):
    """Valida usuário e senha e devolve o token de acesso."""

    token_class = AccessToken
    default_error_messages = {"no_active_account": "Usuário ou senha inválidos."}

    def validate(self, attrs):
        super().validate(attrs)  # autentica e preenche self.user
        return token_para(self.user)


class CadastroEntrada(serializers.Serializer):
    username = serializers.CharField(
        min_length=3, max_length=30, validators=[UnicodeUsernameValidator()],
        help_text="Letras, números e @ . + - _",
    )
    password = serializers.CharField(min_length=6, write_only=True)

    def validate_username(self, valor):
        if User.objects.filter(username__iexact=valor).exists():
            raise serializers.ValidationError("Este nome de usuário já está em uso.")
        return valor

    def create(self, dados):
        return User.objects.create_user(username=dados["username"], password=dados["password"])


class PratoEntrada(serializers.Serializer):
    nome = serializers.CharField(max_length=100)
    descricao = serializers.CharField(required=False, allow_blank=True, default="")
    preco = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal("0.01"),
                                     error_messages={"min_value": "O preço deve ser maior que zero."})


class ItemEntrada(serializers.Serializer):
    prato_id = serializers.IntegerField(min_value=1)
    quantidade = serializers.IntegerField(min_value=1)


class PedidoEntrada(serializers.Serializer):
    itens = ItemEntrada(many=True, allow_empty=False, error_messages={"empty": "Informe ao menos um item."})


class ExtratoParametros(serializers.Serializer):
    inicio = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: primeiro dia do mês atual.")
    fim = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: hoje.")


# ---------------------------------------------------------------- saída (documentação)

DINHEIRO = dict(max_digits=10, decimal_places=2, coerce_to_string=False)
STATUS_VENDA = ["CRIADO", "CONFIRMADO", "CANCELADO"]


class LinkSaida(serializers.Serializer):
    href = serializers.CharField()
    method = serializers.CharField()


class ComLinks(serializers.Serializer):
    _links = serializers.DictField(child=LinkSaida(), help_text="Ações disponíveis a partir deste recurso.")


class RaizSaida(ComLinks):
    mensagem = serializers.CharField()


class LoginSaida(ComLinks):
    access = serializers.CharField(help_text="Envie como 'Authorization: Bearer <access>'.")
    usuario = serializers.CharField()


class PratoSaida(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    descricao = serializers.CharField()
    preco = serializers.DecimalField(**DINHEIRO)
    vendedor = serializers.CharField()


class ListaPratosSaida(ComLinks):
    pratos = PratoSaida(many=True)


class MeuPratoSaida(ComLinks):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    descricao = serializers.CharField()
    preco = serializers.DecimalField(**DINHEIRO)
    disponivel = serializers.BooleanField(help_text="false: pausado, não aparece no cardápio.")


class ListaMeusPratosSaida(ComLinks):
    pratos = MeuPratoSaida(many=True)


class ItemSaida(serializers.Serializer):
    prato_id = serializers.IntegerField()
    prato = serializers.CharField()
    quantidade = serializers.IntegerField()
    preco_unitario = serializers.DecimalField(**DINHEIRO)


class ReciboSaida(serializers.Serializer):
    numero = serializers.CharField()
    subtotal = serializers.DecimalField(**DINHEIRO)
    taxa_servico = serializers.DecimalField(**DINHEIRO)
    total = serializers.DecimalField(**DINHEIRO)
    emitido_em = serializers.DateTimeField()


class VendaSaida(ComLinks):
    id = serializers.IntegerField()
    pedido_id = serializers.IntegerField()
    comprador = serializers.CharField()
    vendedor = serializers.CharField()
    status = serializers.ChoiceField(choices=STATUS_VENDA)
    criado_em = serializers.DateTimeField()
    itens = ItemSaida(many=True)
    total_itens = serializers.DecimalField(**DINHEIRO)
    recibo = ReciboSaida(allow_null=True, help_text="Preenchido quando o vendedor confirma a venda.")


class ListaVendasSaida(ComLinks):
    vendas = VendaSaida(many=True)


class PedidoSaida(ComLinks):
    id = serializers.IntegerField()
    criado_em = serializers.DateTimeField()
    total_itens = serializers.DecimalField(**DINHEIRO)
    vendas = VendaSaida(many=True, help_text="Uma venda por vendedor dos pratos do pedido.")


class ListaPedidosSaida(ComLinks):
    pedidos = PedidoSaida(many=True)


class LancamentoSaida(ReciboSaida, ComLinks):
    tipo = serializers.ChoiceField(choices=["COMPRA", "VENDA"])
    pedido_id = serializers.IntegerField()
    venda_id = serializers.IntegerField()


class ExtratoSaida(ComLinks):
    data_inicio = serializers.DateField()
    data_fim = serializers.DateField()
    quantidade_compras = serializers.IntegerField()
    quantidade_vendas = serializers.IntegerField()
    total_gasto = serializers.DecimalField(**DINHEIRO, help_text="Soma do total (subtotal + taxa) das compras.")
    total_recebido = serializers.DecimalField(**DINHEIRO, help_text="Soma do subtotal das vendas; a taxa fica com a plataforma.")
    lancamentos = LancamentoSaida(many=True)


class ErroSaida(serializers.Serializer):
    erro = serializers.CharField()
    codigo = serializers.CharField(required=False)
    detalhes = serializers.DictField(required=False)
