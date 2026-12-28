"""Language for this local service and its model subprocesses. Never translate user data."""
import os

_language = 'en' if os.environ.get('ORCHARD_LANGUAGE') == 'en' else 'pt'


def english():
    return _language == 'en'


def tr(pt, en):
    return en if english() else pt


def set_language(code):
    global _language
    if code not in ('en', 'pt'):
        raise ValueError(tr('Idioma inválido.', 'Invalid language.'))
    _language = code
    os.environ['ORCHARD_LANGUAGE'] = code
    return True
