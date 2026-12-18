"""
Visão da api-soap sobre as tabelas criadas pela api-rest.

managed = False: o Django não cria nem altera essas tabelas, só lê e grava.
Aqui ficam só as colunas que o serviço financeiro usa.
"""

from django.db import models


class Pedido(models.Model):
    comprador_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = "pedido"


class Venda(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.DO_NOTHING, related_name="vendas")
    vendedor_id = models.IntegerField()
    status = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = "venda"


class ItemPedido(models.Model):
    venda = models.ForeignKey(Venda, on_delete=models.DO_NOTHING, related_name="itens")
    quantidade = models.PositiveIntegerField()
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        managed = False
        db_table = "item_pedido"


class Recibo(models.Model):
    venda = models.OneToOneField(Venda, on_delete=models.DO_NOTHING, related_name="recibo")
    numero = models.CharField(max_length=20, unique=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    taxa_servico = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    emitido_em = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "recibo"
