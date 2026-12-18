from decimal import Decimal

from django.core.management.base import BaseCommand

from restaurante.models import Prato

CARDAPIO = [
    ("Feijoada", "Feijoada completa com arroz, couve, farofa e laranja.", "42.90"),
    ("Moqueca de peixe", "Peixe no leite de coco e dendê, com arroz e pirão.", "54.90"),
    ("Strogonoff de frango", "Com arroz branco e batata palha.", "32.50"),
    ("Parmegiana de carne", "Filé empanado com molho de tomate e queijo, arroz e fritas.", "45.00"),
    ("Salada Caesar", "Alface, frango grelhado, croutons e molho caesar.", "28.00"),
    ("Escondidinho de carne seca", "Purê de mandioca gratinado com carne seca.", "36.90"),
    ("Pudim de leite", "Sobremesa da casa.", "12.00"),
    ("Suco natural", "Laranja, limão ou maracujá, 500 ml.", "9.50"),
]


class Command(BaseCommand):
    help = "Cadastra o cardápio inicial. Não duplica pratos já existentes."

    def handle(self, *args, **options):
        criados = 0
        for nome, descricao, preco in CARDAPIO:
            _, novo = Prato.objects.get_or_create(
                nome=nome, defaults={"descricao": descricao, "preco": Decimal(preco)}
            )
            criados += novo
        self.stdout.write(self.style.SUCCESS(f"Cardápio pronto: {criados} prato(s) novo(s), {Prato.objects.count()} no total."))
