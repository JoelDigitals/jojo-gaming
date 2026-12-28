#!/usr/bin/env bash
# Build Command auf Render: bash build.sh
set -o errexit

pip install -r requirements.txt
python manage.py migrate --no-input
python manage.py admin_anlegen
