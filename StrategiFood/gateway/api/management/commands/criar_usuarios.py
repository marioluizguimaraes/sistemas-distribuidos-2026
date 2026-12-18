from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

SENHA_PADRAO = "strategi123"
USUARIOS = ["aluno", "professor"]


class Command(BaseCommand):
    help = f"Cria os usuários de teste {USUARIOS} com a senha '{SENHA_PADRAO}'. Não altera os que já existem."

    def handle(self, *args, **options):
        for username in USUARIOS:
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"Usuário '{username}' já existe.")
            else:
                User.objects.create_user(username=username, password=SENHA_PADRAO)
                self.stdout.write(self.style.SUCCESS(f"Usuário '{username}' criado (senha: {SENHA_PADRAO})."))
