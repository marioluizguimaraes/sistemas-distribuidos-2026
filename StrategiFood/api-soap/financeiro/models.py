"""
Visão da api-soap sobre as tabelas criadas pela api-rest.

managed = False: o Django não cria nem altera essas tabelas, só lê e grava.
Aqui ficam só as colunas que o serviço financeiro usa.
"""

from django.db import models


class Pedido(models.Model):
    usuario_id = models.IntegerField()
    status = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = "pedido"


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.DO_NOTHING, related_name="itens")
    quantidade = models.PositiveIntegerField()
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        managed = False
        db_table = "item_pedido"


class Recibo(models.Model):
    pedido = models.OneToOneField(Pedido, on_delete=models.DO_NOTHING, related_name="recibo")
    numero = models.CharField(max_length=20, unique=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    taxa_servico = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    emitido_em = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "recibo"
