import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Legt das erste Admin-Konto aus ADMIN_USERNAME und ADMIN_PASSWORD an.'

    def handle(self, *args, **options):
        users = get_user_model().objects
        if users.filter(is_superuser=True).exists():
            self.stdout.write('Admin-Konto ist schon vorhanden, nichts geändert.')
            return
        username = os.environ.get('ADMIN_USERNAME')
        password = os.environ.get('ADMIN_PASSWORD')
        if not username or not password:
            self.stdout.write('ADMIN_USERNAME und ADMIN_PASSWORD fehlen, kein Admin-Konto angelegt.')
            return
        if users.filter(username=username).exists():
            raise CommandError('ADMIN_USERNAME ist schon vergeben. Bitte einen anderen Namen wählen.')
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError('ADMIN_PASSWORD ist zu schwach: ' + ' '.join(error.messages))
        users.create_superuser(username, password=password)
        self.stdout.write(self.style.SUCCESS('Admin-Konto angelegt.'))
