import hashlib
import io
import re
from functools import lru_cache
from pathlib import Path

from django import forms
from PIL import Image, ImageOps

from vertraege.richtext import plain_text

from .models import Medium
from .richtext import IMAGE, sanitize, slugify

IMAGES = ('image', 'hero_image')
VIDEOS = ('video', 'trailer')
LINKS = ('url', 'url2', 'target', 'notice_url')
MAX_UPLOAD = 15 * 1024 * 1024
LINK_ERROR = 'Bitte eine Adresse eingeben, die mit https:// oder mit / beginnt.'


@lru_cache
def builtin_images():
    folder = Path(__file__).parent / 'static/homepage/img'
    return sorted(path.stem for path in folder.glob('*.webp'))


def read_image(upload):
    """Prüft ein hochgeladenes Bild und gibt es verkleinert als WebP zurück."""
    if upload.size > MAX_UPLOAD:
        raise forms.ValidationError('Das Bild ist zu groß. Erlaubt sind höchstens 15 MB.')
    try:
        image = Image.open(upload, formats=['PNG', 'JPEG', 'WEBP', 'GIF'])
        if image.width * image.height > 50_000_000:
            raise forms.ValidationError('Das Bild hat zu viele Pixel. Bitte vorher verkleinern.')
        # Drehung übernehmen. Aufnahmeort und andere Fotodaten werden nicht mitgespeichert.
        image = ImageOps.exif_transpose(image)
        image = image.convert('RGBA' if image.has_transparency_data else 'RGB')
        image.thumbnail((1600, 1600))
        out = io.BytesIO()
        image.save(out, 'WEBP', quality=82, method=4)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise forms.ValidationError('Das Bild konnte nicht gelesen werden. Erlaubt sind JPG, PNG, WebP und GIF.')
    return out.getvalue()


def store_image(data, name):
    sha = hashlib.sha256(data).hexdigest()
    return Medium.objects.get_or_create(sha=sha, defaults={'data': data, 'name': name[:200]})[0]


def valid_link(value):
    return re.match(r'(https?://|mailto:|/(?!/))[^\s\\]+$|/$', value, re.I)


def video_id(value):
    match = re.search(r'(?:v=|youtu\.be/|/embed/|/shorts/|/live/)([\w-]{11})(?![\w-])', value) \
        or re.fullmatch(r'([\w-]{11})', value)
    return match and match[1]


class ContentForm(forms.ModelForm):
    """Formular für alle Inhalte. Welche Felder es gibt, steht in cms.py."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in list(self.fields.items()):
            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'})
            elif isinstance(field.widget, forms.Textarea):
                field.widget.attrs['rows'] = 5
            if name in IMAGES:
                self.fields[f'{name}_upload'] = forms.FileField(
                    label='Neues Bild hochladen', required=False,
                    widget=forms.FileInput(attrs={'accept': 'image/png,image/jpeg,image/webp,image/gif'}))

    def rows(self):
        for bound in self:
            if bound.name.endswith('_upload'):
                continue
            kind = 'field'
            if bound.name in IMAGES:
                kind = 'image'
            elif bound.name == 'body_html':
                kind = 'html'
            elif isinstance(bound.field, forms.BooleanField):
                kind = 'check'
            yield kind, bound, self[f'{bound.name}_upload'] if kind == 'image' else None

    def clean(self):
        data = super().clean()
        for name, value in list(data.items()):
            if name.endswith('_upload') and value:
                try:
                    data[name] = (read_image(value), value.name)
                except forms.ValidationError as error:
                    self.add_error(name, error)
            elif name in IMAGES and value and value not in builtin_images() and not IMAGE.match(value):
                self.add_error(name, 'Dieses Bild gibt es nicht.')
            elif name in VIDEOS and value:
                data[name] = video_id(value)
                if not data[name]:
                    self.add_error(name, 'Bitte den Link zu einem YouTube-Video eingeben.')
            elif name in LINKS and value and not valid_link(value):
                self.add_error(name, LINK_ERROR)
            elif name == 'links':
                for line in filter(None, map(str.strip, value.splitlines())):
                    text, _, url = (part.strip() for part in line.partition('|'))
                    if not text or not valid_link(url):
                        self.add_error(name, f'„{line}“ passt nicht. Schreibweise: Text | https://…')
            elif name == 'body_html' and value:
                data[name] = sanitize(value)
                if self.fields[name].required and not plain_text(data[name]):
                    self.add_error(name, 'Bitte einen Text eingeben.')
        return data

    def save(self, commit=True):
        for name in IMAGES:
            upload = self.cleaned_data.get(f'{name}_upload')
            if upload:
                medium = store_image(upload[0], slugify(Path(upload[1]).stem) or 'bild')
                setattr(self.instance, name, medium.url)
        return super().save(commit)
