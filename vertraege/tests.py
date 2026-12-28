import base64
import io
import os
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image, ImageDraw

from .models import Contract
from .richtext import sanitize


def drawn(blank=False):
    image = Image.new('RGBA', (600, 180), (0, 0, 0, 0))
    if not blank:
        ImageDraw.Draw(image).line([(20, 120), (200, 40), (400, 140)], fill=(16, 26, 92, 255), width=4)
    out = io.BytesIO()
    image.save(out, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()


class SanitizeTests(TestCase):
    def test_removes_scripts_and_attributes(self):
        self.assertEqual(
            sanitize('<p onclick="x()">Hi<script>alert(1)</script><img src=x onerror=y> <b>da</b></p>'),
            '<p>Hi <strong>da</strong></p>')
        self.assertEqual(sanitize('&lt;script&gt;'), '<p>&lt;script&gt;</p>')

    def test_repairs_structure(self):
        self.assertEqual(sanitize('<ul><li>a<li><p>b</p></ul>c'), '<ul><li>a</li><li>b</li></ul><p>c</p>')
        self.assertEqual(sanitize('<p><b>a<p>b'), '<p><strong>a</strong></p><p>b</p>')
        self.assertEqual(sanitize('<ol><li>a<ul><li>b</li></ul></li></ol>'),
                         '<ol><li>a<ul><li>b</li></ul></li></ol>')


class ContractFlowTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.staff = users.create_user('mia', password='x', is_staff=True, first_name='Mia', last_name='M')
        self.client.force_login(self.staff)

    def create(self, **extra):
        self.client.post(reverse('vertraege:create'), {
            'title': 'Streamervertrag', 'signer_first_name': 'Łukasz', 'company_party': 'Testfirma\nWeg 1',
            'body_html': '<h2>§ 1</h2><p>Text <b>fett</b> &amp; mehr</p><ol><li>eins<ul><li>zwei</li></ul></li></ol><hr>',
            'valid_until': timezone.localdate().isoformat(), 'require_code': 'on', **extra})
        return Contract.objects.first()

    def act(self, contract, action, data=None):
        return self.client.post(reverse('vertraege:action', args=[contract.pk, action]), data or {})

    def sent(self, **extra):
        contract = self.create(**extra)
        self.act(contract, 'senden', {'company_signer_name': 'Mia M'})
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'sent')
        self.client.logout()
        return contract

    def unlock(self, contract):
        return self.client.post(contract.get_sign_path(), {'code': contract.access_code})

    def payload(self, age=30, **extra):
        today = timezone.localdate()
        return {'last_name': 'Şahin', 'birth_date': f'{today.year - age}-01-01', 'signature': drawn(),
                'accept_contract': 'on', 'accept_identity': 'on', **extra}

    def test_full_flow(self):
        contract = self.sent()
        self.assertNotContains(self.client.get(contract.get_sign_path()), 'Testfirma')
        self.unlock(contract)
        response = self.client.get(contract.get_sign_path())
        self.assertContains(response, 'Testfirma')
        self.assertEqual(response['X-Frame-Options'], 'DENY')
        self.client.post(contract.get_sign_path(), self.payload())
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'signed')
        self.assertTrue(contract.check_integrity())
        self.assertIsNone(contract.company_signature)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse('vertraege:list')),
                            contract.signer_birth_date.strftime('%d.%m.%Y'))
        self.unlock(contract)
        pdf = self.client.get(reverse('vertraege:sign_pdf', args=[contract.token]))
        self.assertTrue(pdf.content.startswith(b'%PDF'))
        self.client.post(contract.get_sign_path(), self.payload(last_name='Anders'))
        contract.refresh_from_db()
        self.assertEqual(contract.signer_last_name, 'Şahin')
        contract.title = 'Anders'
        with self.assertRaises(ValidationError):
            contract.save()
        with self.assertRaises(ValidationError):
            contract.delete()
        Contract.objects.filter(pk=contract.pk).update(body_html='<p>gefälscht</p>')
        contract.refresh_from_db()
        self.assertFalse(contract.check_integrity())

    def test_everything_is_required(self):
        contract = self.sent()
        self.unlock(contract)
        for field in ('last_name', 'birth_date', 'signature', 'accept_contract', 'accept_identity'):
            data = self.payload()
            del data[field]
            self.client.post(contract.get_sign_path(), data)
        self.client.post(contract.get_sign_path(), self.payload(signature=drawn(blank=True)))
        self.client.post(contract.get_sign_path(), self.payload(signature='data:image/png;base64,AAAA'))
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'sent')

    def test_minor_needs_guardian(self):
        contract = self.sent(require_code='')
        self.client.post(contract.get_sign_path(), self.payload(age=15))
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'sent')
        self.client.post(contract.get_sign_path(), self.payload(
            age=15, guardian_name='Eva Şahin', guardian_accept='on', guardian_signature=drawn()))
        contract.refresh_from_db()
        self.assertEqual((contract.status, contract.guardian_name), ('signed', 'Eva Şahin'))

    def test_code_protects_everything_and_locks(self):
        contract = self.sent()
        self.client.post(contract.get_sign_path(), self.payload())
        self.client.post(reverse('vertraege:decline', args=[contract.token]))
        wrong = '000000' if contract.access_code != '000000' else '111111'
        for _ in range(5):
            self.client.post(contract.get_sign_path(), {'code': wrong})
        self.unlock(contract)
        self.assertContains(self.client.get(contract.get_sign_path()), 'gesperrt')
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'sent')
        self.client.force_login(self.staff)
        self.act(contract, 'neuer-code')
        contract.refresh_from_db()
        self.unlock(contract)
        self.assertContains(self.client.get(contract.get_sign_path()), 'Testfirma')

    def test_expired_and_withdrawn_cannot_be_signed(self):
        contract = self.sent(require_code='')
        Contract.objects.update(valid_until=timezone.localdate() - timedelta(days=1))
        self.client.post(contract.get_sign_path(), self.payload())
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'sent')
        Contract.objects.update(valid_until=timezone.localdate())
        self.client.force_login(self.staff)
        self.act(contract, 'zurueckziehen')
        self.client.post(contract.get_sign_path(), self.payload())
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'withdrawn')

    def test_decline(self):
        contract = self.sent(require_code='')
        self.client.post(reverse('vertraege:decline', args=[contract.token]), {'reason': 'Nein'})
        contract.refresh_from_db()
        self.assertEqual(contract.status, 'declined')

    def test_draft_is_not_public_and_sent_is_frozen(self):
        contract = self.create()
        self.assertEqual(self.client.get(contract.get_sign_path()).status_code, 404)
        contract = self.sent()
        self.client.force_login(self.staff)
        self.client.post(reverse('vertraege:edit', args=[contract.pk]), {'title': 'Neu'})
        contract.refresh_from_db()
        self.assertEqual(contract.title, 'Streamervertrag')
        contract.body_html = '<p>neu</p>'
        with self.assertRaises(ValidationError):
            contract.save()

    def test_duplicate_asks_for_first_name(self):
        contract = self.create()
        response = self.act(contract, 'duplizieren')
        self.assertEqual(self.client.get(response.url).status_code, 200)
        self.assertEqual(Contract.objects.first().signer_first_name, '')
        copy = Contract.objects.first()
        self.act(copy, 'senden', {'company_signer_name': 'Mia M'})
        copy.refresh_from_db()
        self.assertEqual(copy.status, 'draft')

    def test_access(self):
        self.assertEqual(self.client.get(reverse('vertraege:team')).status_code, 403)
        self.client.logout()
        for name in ('list', 'team', 'create'):
            self.assertEqual(self.client.get(reverse(f'vertraege:{name}')).status_code, 302)
        self.client.force_login(get_user_model().objects.create_user('gast', password='x'))
        self.assertEqual(self.client.get(reverse('vertraege:list')).status_code, 403)

    def test_admin_creates_and_blocks_staff(self):
        self.client.force_login(get_user_model().objects.create_superuser('chef', password='x'))
        self.client.post(reverse('vertraege:team'), {
            'username': 'tom', 'first_name': 'Tom', 'last_name': 'T',
            'password1': 'sehr-Lang-9182', 'password2': 'sehr-Lang-9182'})
        tom = get_user_model().objects.get(username='tom')
        self.assertTrue(tom.is_staff and not tom.is_superuser)
        self.client.post(reverse('vertraege:team_toggle', args=[tom.pk]))
        tom.refresh_from_db()
        self.assertFalse(tom.is_active)

    def test_banner_stays_embeddable(self):
        self.assertNotIn('X-Frame-Options', self.client.get('/banner/'))
        self.assertNotIn('X-Frame-Options', self.client.get('/'))


class AdminCommandTests(TestCase):
    def run_with(self, **env):
        with mock.patch.dict(os.environ, env):
            call_command('admin_anlegen', stdout=io.StringIO())

    def test_creates_admin_only_once(self):
        users = get_user_model().objects
        self.run_with(ADMIN_USERNAME='', ADMIN_PASSWORD='')
        with self.assertRaises(CommandError):
            self.run_with(ADMIN_USERNAME='chef', ADMIN_PASSWORD='123')
        self.assertEqual(users.count(), 0)
        self.run_with(ADMIN_USERNAME='chef', ADMIN_PASSWORD='sehr-Lang-9182')
        self.run_with(ADMIN_USERNAME='zwei', ADMIN_PASSWORD='sehr-Lang-9182')
        self.assertEqual([(u.username, u.is_superuser) for u in users.all()], [('chef', True)])


class ProtectTablesTests(TestCase):
    def test_enables_rls_on_all_tables(self):
        from .apps import protect_tables
        connection = mock.MagicMock(vendor='postgresql')
        connection.introspection.django_table_names.return_value = ['vertraege_contract']
        connection.ops.quote_name.side_effect = lambda name: f'"{name}"'
        with mock.patch('vertraege.apps.connections', {'default': connection}):
            protect_tables(using='default')
        execute = connection.cursor.return_value.__enter__.return_value.execute
        self.assertEqual([call.args[0] for call in execute.call_args_list], [
            'ALTER TABLE "vertraege_contract" ENABLE ROW LEVEL SECURITY',
            'ALTER TABLE "django_migrations" ENABLE ROW LEVEL SECURITY'])
