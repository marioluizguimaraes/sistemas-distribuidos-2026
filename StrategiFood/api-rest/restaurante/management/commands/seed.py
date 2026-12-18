from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from restaurante.models import Prato

# Pratos iniciais de cada usuário de teste: qualquer usuário pode vender.
CARDAPIO = {
    "aluno": [
        ("Feijoada", "Feijoada completa com arroz, couve, farofa e laranja.", "42.90"),
        ("Strogonoff de frango", "Com arroz branco e batata palha.", "32.50"),
        ("Escondidinho de carne seca", "Purê de mandioca gratinado com carne seca.", "36.90"),
        ("Pudim de leite", "Receita da família.", "12.00"),
    ],
    "professor": [
        ("Moqueca de peixe", "Peixe no leite de coco e dendê, com arroz e pirão.", "54.90"),
        ("Parmegiana de carne", "Filé empanado com molho de tomate e queijo, arroz e fritas.", "45.00"),
        ("Salada Caesar", "Alface, frango grelhado, croutons e molho caesar.", "28.00"),
        ("Suco natural", "Laranja, limão ou maracujá, 500 ml.", "9.50"),
    ],
}


class Command(BaseCommand):
    help = "Cadastra os pratos iniciais dos usuários de teste. Não duplica pratos já existentes."

    def handle(self, *args, **options):
        # auth_user é do gateway (mesmo banco): lido direto, sem model, para achar os ids.
        with connection.cursor() as cursor:
            cursor.execute("SELECT username, id FROM auth_user WHERE username IN (%s, %s)", list(CARDAPIO))
            ids = dict(cursor.fetchall())
        if len(ids) < len(CARDAPIO):
            raise CommandError("Usuários de teste não encontrados. Rode antes: gateway/manage.py criar_usuarios")

        criados = 0
        for usuario, pratos in CARDAPIO.items():
            for nome, descricao, preco in pratos:
                _, novo = Prato.objects.get_or_create(
                    nome=nome,
                    vendedor_id=ids[usuario],
                    defaults={"descricao": descricao, "preco": Decimal(preco)},
                )
                criados += novo
        self.stdout.write(self.style.SUCCESS(f"Pratos prontos: {criados} novo(s), {Prato.objects.count()} no total."))
