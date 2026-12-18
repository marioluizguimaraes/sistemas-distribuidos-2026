"""
Tabelas de domínio do StrategiFood. A api-rest é a dona delas (cria via migrate);
a api-soap lê e grava nelas com models managed = False e os mesmos db_table.

Qualquer usuário pode vender (cadastrar pratos) e comprar (fazer pedidos).
Um pedido pode ter pratos de vários vendedores: ele é dividido em uma venda
por vendedor, e cada venda é confirmada pelo seu vendedor e tem o seu recibo.

Os ids de usuário (vendedor_id, comprador_id) são do auth_user do gateway.
Sem ForeignKey porque essa tabela é de outro projeto.
"""

from django.db import models


class Prato(models.Model):
    vendedor_id = models.IntegerField(db_index=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField(max_digits=8, decimal_places=2)
    disponivel = models.BooleanField(default=True)

    class Meta:
        db_table = "prato"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Pedido(models.Model):
    comprador_id = models.IntegerField(db_index=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pedido"
        ordering = ["-id"]


class Venda(models.Model):
    """A parte de um pedido que cabe a um vendedor."""

    CRIADO = "CRIADO"
    CONFIRMADO = "CONFIRMADO"
    CANCELADO = "CANCELADO"
    STATUS = [(CRIADO, "Criado"), (CONFIRMADO, "Confirmado"), (CANCELADO, "Cancelado")]

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="vendas")
    vendedor_id = models.IntegerField(db_index=True)
    status = models.CharField(max_length=10, choices=STATUS, default=CRIADO)

    class Meta:
        db_table = "venda"
        ordering = ["-id"]


class ItemPedido(models.Model):
    venda = models.ForeignKey(Venda, on_delete=models.CASCADE, related_name="itens")
    prato = models.ForeignKey(Prato, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField()
    # Copiado do prato no momento do pedido, para o valor não mudar se o prato mudar.
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        db_table = "item_pedido"


class Recibo(models.Model):
    """Criada aqui, mas gravada pela api-soap na operação emitirRecibo."""

    venda = models.OneToOneField(Venda, on_delete=models.CASCADE, related_name="recibo")
    numero = models.CharField(max_length=20, unique=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    taxa_servico = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    emitido_em = models.DateTimeField()

    class Meta:
        db_table = "recibo"
