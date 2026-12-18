from collections import defaultdict
from decimal import Decimal

from rest_framework import serializers

from .models import ItemPedido, Pedido, Prato, Recibo, Venda


class PratoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prato
        fields = ["id", "vendedor_id", "nome", "descricao", "preco", "disponivel"]
        read_only_fields = ["id", "disponivel"]
        extra_kwargs = {"preco": {"min_value": Decimal("0.01")}}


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


def _total(itens):
    return sum(item.quantidade * item.preco_unitario for item in itens)


class VendaSerializer(serializers.ModelSerializer):
    pedido_id = serializers.IntegerField()
    comprador_id = serializers.IntegerField(source="pedido.comprador_id")
    criado_em = serializers.DateTimeField(source="pedido.criado_em")
    itens = ItemPedidoSerializer(many=True)
    total_itens = serializers.SerializerMethodField()
    recibo = serializers.SerializerMethodField()

    class Meta:
        model = Venda
        fields = ["id", "pedido_id", "comprador_id", "vendedor_id", "status", "criado_em", "itens", "total_itens", "recibo"]

    def get_total_itens(self, venda):
        return _total(venda.itens.all())

    def get_recibo(self, venda):
        recibo = getattr(venda, "recibo", None)  # OneToOne inexistente levanta exceção, getattr devolve None
        return ReciboSerializer(recibo).data if recibo else None


class PedidoSerializer(serializers.ModelSerializer):
    vendas = VendaSerializer(many=True)
    total_itens = serializers.SerializerMethodField()

    class Meta:
        model = Pedido
        fields = ["id", "comprador_id", "criado_em", "total_itens", "vendas"]

    def get_total_itens(self, pedido):
        return sum(_total(venda.itens.all()) for venda in pedido.vendas.all())


class ItemNovoSerializer(serializers.Serializer):
    prato_id = serializers.IntegerField()
    quantidade = serializers.IntegerField(min_value=1)


class PedidoNovoSerializer(serializers.Serializer):
    comprador_id = serializers.IntegerField(min_value=1)
    itens = ItemNovoSerializer(many=True, allow_empty=False)

    def validate(self, dados):
        ids = {item["prato_id"] for item in dados["itens"]}
        pratos = Prato.objects.filter(id__in=ids, disponivel=True).in_bulk()
        faltando = sorted(ids - set(pratos))
        if faltando:
            raise serializers.ValidationError({"itens": f"Pratos inexistentes ou indisponíveis: {faltando}"})
        proprios = sorted(p.id for p in pratos.values() if p.vendedor_id == dados["comprador_id"])
        if proprios:
            raise serializers.ValidationError({"itens": f"Você não pode comprar o próprio prato: {proprios}"})
        dados["pratos"] = pratos
        return dados

    def create(self, dados):
        """Cria o pedido e uma venda para cada vendedor envolvido."""
        pratos = dados["pratos"]
        por_vendedor = defaultdict(list)
        for item in dados["itens"]:
            por_vendedor[pratos[item["prato_id"]].vendedor_id].append(item)

        pedido = Pedido.objects.create(comprador_id=dados["comprador_id"])
        for vendedor_id, itens in por_vendedor.items():
            venda = Venda.objects.create(pedido=pedido, vendedor_id=vendedor_id)
            ItemPedido.objects.bulk_create(
                ItemPedido(
                    venda=venda,
                    prato=pratos[item["prato_id"]],
                    quantidade=item["quantidade"],
                    preco_unitario=pratos[item["prato_id"]].preco,
                )
                for item in itens
            )
        return pedido
