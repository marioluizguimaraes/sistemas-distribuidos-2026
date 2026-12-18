#!/usr/bin/env bash
# Cria ou atualiza o banco único em database/ com tabelas, usuários de teste e cardápio.
# Pode ser rodado mais de uma vez: não duplica nada.
set -e
cd "$(dirname "$0")/.."
PY="$PWD/.venv/bin/python"

echo "== gateway: tabelas de usuário";       (cd gateway  && "$PY" manage.py migrate --noinput)
echo "== api-rest: tabelas de domínio";      (cd api-rest && "$PY" manage.py migrate --noinput)
echo "== gateway: usuários de teste";        (cd gateway  && "$PY" manage.py criar_usuarios)
echo "== api-rest: cardápio";                (cd api-rest && "$PY" manage.py seed)
