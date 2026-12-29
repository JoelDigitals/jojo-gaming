import hashlib
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


@lru_cache(maxsize=None)
def version(name):
    path = finders.find(name)
    return hashlib.md5(Path(path).read_bytes(), usedforsecurity=False).hexdigest()[:8] if path else ''


class VersionedStorage(StaticFilesStorage):
    """Hängt eine Prüfsumme an (site.css?v=1a2b3c4d), damit Änderungen trotz langem Browser-Cache sofort ankommen."""

    def url(self, name):
        url = super().url(name)
        # Schriften ohne Prüfsumme: site.css nennt sie ebenfalls ohne, sonst würden sie doppelt geladen.
        if settings.DEBUG or not name or name.endswith('.woff2'):
            return url
        found = version(name)
        return f'{url}?v={found}' if found else url
