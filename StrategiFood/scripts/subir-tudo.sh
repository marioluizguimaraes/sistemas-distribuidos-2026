#!/usr/bin/env bash
# Sobe os três serviços do StrategiFood. Ctrl+C encerra todos.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python

(cd api-rest && ../$PY manage.py runserver 127.0.0.1:8001) &
(cd api-soap && ../$PY manage.py runserver 127.0.0.1:8002) &
(cd gateway  && ../$PY manage.py runserver 0.0.0.0:8000) &

trap 'kill 0' INT TERM EXIT
wait
