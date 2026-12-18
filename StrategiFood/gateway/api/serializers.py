"""
Serializers do gateway. Os de entrada validam o que o cliente envia; os de saída
existem para descrever as respostas no Swagger (os dados vêm das APIs internas).
"""

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainSerializer
from rest_framework_simplejwt.tokens import AccessToken

# ---------------------------------------------------------------- entrada


class LoginSerializer(TokenObtainSerializer):
    """Valida usuário e senha e devolve só o token de acesso (2 horas, sem refresh)."""

    token_class = AccessToken
    default_error_messages = {"no_active_account": "Usuário ou senha inválidos."}

    def validate(self, attrs):
        super().validate(attrs)  # autentica e preenche self.user
        return {"access": str(self.get_token(self.user)), "usuario": self.user.username}


class ItemEntrada(serializers.Serializer):
    prato_id = serializers.IntegerField(min_value=1)
    quantidade = serializers.IntegerField(min_value=1)


class PedidoEntrada(serializers.Serializer):
    itens = ItemEntrada(many=True, allow_empty=False, error_messages={"empty": "Informe ao menos um item."})


class ExtratoParametros(serializers.Serializer):
    inicio = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: primeiro dia do mês atual.")
    fim = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: hoje.")


# ---------------------------------------------------------------- saída (documentação)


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
    preco = serializers.DecimalField(max_digits=8, decimal_places=2, coerce_to_string=False)


class ListaPratosSaida(ComLinks):
    pratos = PratoSaida(many=True)


class ItemSaida(serializers.Serializer):
    prato_id = serializers.IntegerField()
    prato = serializers.CharField()
    quantidade = serializers.IntegerField()
    preco_unitario = serializers.DecimalField(max_digits=8, decimal_places=2, coerce_to_string=False)


class ReciboSaida(serializers.Serializer):
    numero = serializers.CharField()
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    taxa_servico = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    emitido_em = serializers.DateTimeField()


class PedidoSaida(ComLinks):
    id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=["CRIADO", "CONFIRMADO", "CANCELADO"])
    criado_em = serializers.DateTimeField()
    itens = ItemSaida(many=True)
    total_itens = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    recibo = ReciboSaida(allow_null=True, help_text="Preenchido quando o pedido é confirmado.")


class ListaPedidosSaida(ComLinks):
    pedidos = PedidoSaida(many=True)


class ReciboExtratoSaida(ReciboSaida, ComLinks):
    pedido_id = serializers.IntegerField()


class ExtratoSaida(ComLinks):
    data_inicio = serializers.DateField()
    data_fim = serializers.DateField()
    quantidade_pedidos = serializers.IntegerField()
    total_gasto = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    recibos = ReciboExtratoSaida(many=True)


class ErroSaida(serializers.Serializer):
    erro = serializers.CharField()
    codigo = serializers.CharField(required=False)
    detalhes = serializers.DictField(required=False)
