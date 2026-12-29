"""Wird von gunicorn automatisch gelesen."""
import os

# Mehrere Anfragen gleichzeitig beantworten. Sonst warten alle Bilder einer Seite aufeinander.
threads = int(os.environ.get('GUNICORN_THREADS', 4))
