"""
Unified JSON-based Internationalization (i18n) Engine for KisanSeva.

Single source of truth: `KisanSevaAPP/translations.json`.
Both the Django portals (FasalSetu, DistributionSeva, ERP, App Selector, NewUreaBag)
and the React SPA (KisanSeva MSP) read from this single JSON file.

To add a new language across the entire platform:
  1. Add its code/label under `"languages"` in `translations.json`.
  2. Add its key/value dictionary under `"<lang_code>"` in `translations.json`.
"""

import json
from pathlib import Path
from django.utils.translation import get_language

TRANSLATIONS_PATH = Path(__file__).resolve().parent / 'translations.json'
_CACHE: dict | None = None


def load_translations(force_reload: bool = False) -> dict:
    global _CACHE
    if _CACHE is None or force_reload:
        with open(TRANSLATIONS_PATH, 'r', encoding='utf-8') as f:
            _CACHE = json.load(f)
    return _CACHE


def get_supported_languages() -> dict:
    return load_translations().get('languages', {'en': {'label': 'EN', 'name': 'English'}})


def normalize_lang(raw: str | None) -> str:
    supported = get_supported_languages()
    if not raw:
        return 'en'
    code = str(raw).strip().lower()
    if code in supported:
        return code
    short = code.split('-')[0].split('_')[0]
    if short in supported:
        return short
    return 'en'


def get_request_lang(request=None) -> str:
    if request is not None:
        cookie_lang = request.COOKIES.get('django_language')
        if cookie_lang:
            return normalize_lang(cookie_lang)
        sess_lang = request.session.get('ks_language') if hasattr(request, 'session') else None
        if sess_lang:
            return normalize_lang(sess_lang)
        req_lang = getattr(request, 'LANGUAGE_CODE', None)
        if req_lang:
            return normalize_lang(req_lang)
    return normalize_lang(get_language())


def translate(key: str, lang: str | None = None, **kwargs) -> str:
    data = load_translations()
    active = normalize_lang(lang)
    lang_dict = data.get(active, {})
    en_dict = data.get('en', {})
    text = lang_dict.get(key) or en_dict.get(key) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except Exception:
            pass
    return text


def translate_status(status_code: str, lang: str | None = None) -> str:
    if not status_code:
        return ''
    return translate(f"status.{status_code}", lang=lang)


def translate_crop(crop_name_or_code: str, lang: str | None = None) -> str:
    if not crop_name_or_code:
        return ''
    return translate(f"crop.{crop_name_or_code}", lang=lang)


def translations_context(request) -> dict:
    """Django template context processor injecting active language & JSON dictionary."""
    lang = get_request_lang(request)
    supported = get_supported_languages()
    return {
        'CURRENT_LANG': lang,
        'KS_LANG': lang,
        'AVAILABLE_LANGUAGES': [
            {'code': code, 'label': meta.get('label', code.upper()), 'name': meta.get('name', code)}
            for code, meta in supported.items()
        ],
    }
