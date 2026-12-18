from rest_framework import serializers

from .models import ItemPedido, Pedido, Prato, Recibo


class PratoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prato
        fields = ["id", "nome", "descricao", "preco"]


class ItemPedidoSerializer(serializers.ModelSerializer):
    prato_id = serializers.IntegerField(source="prato.id")
    prato = serializers.CharField(source="prato.nome")

    class Meta:
        model = ItemPedido
        fields = ["prato_id", "prato", "quantidade", "preco_unitario"]


class ReciboSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recibo
        fields = ["numero", "subtotal", "taxa_servico", "total", "emitido_em"]


class PedidoSerializer(serializers.ModelSerializer):
    itens = ItemPedidoSerializer(many=True)
    total_itens = serializers.SerializerMethodField()
    recibo = serializers.SerializerMethodField()

    class Meta:
        model = Pedido
        fields = ["id", "usuario_id", "status", "criado_em", "itens", "total_itens", "recibo"]

    def get_total_itens(self, pedido):
        return sum(item.quantidade * item.preco_unitario for item in pedido.itens.all())

    def get_recibo(self, pedido):
        recibo = getattr(pedido, "recibo", None)  # OneToOne inexistente levanta exceção, getattr devolve None
        return ReciboSerializer(recibo).data if recibo else None


class ItemNovoSerializer(serializers.Serializer):
    prato_id = serializers.IntegerField()
    quantidade = serializers.IntegerField(min_value=1)


class PedidoNovoSerializer(serializers.Serializer):
    usuario_id = serializers.IntegerField(min_value=1)
    itens = ItemNovoSerializer(many=True, allow_empty=False)

    def validate_itens(self, itens):
        ids = {item["prato_id"] for item in itens}
        disponiveis = set(Prato.objects.filter(id__in=ids, disponivel=True).values_list("id", flat=True))
        faltando = sorted(ids - disponiveis)
        if faltando:
            raise serializers.ValidationError(f"Pratos inexistentes ou indisponíveis: {faltando}")
        return itens

    def create(self, dados):
        pratos = Prato.objects.in_bulk({item["prato_id"] for item in dados["itens"]})
        pedido = Pedido.objects.create(usuario_id=dados["usuario_id"])
        ItemPedido.objects.bulk_create(
            ItemPedido(
                pedido=pedido,
                prato=pratos[item["prato_id"]],
                quantidade=item["quantidade"],
                preco_unitario=pratos[item["prato_id"]].preco,
            )
            for item in dados["itens"]
        )
        return pedido
