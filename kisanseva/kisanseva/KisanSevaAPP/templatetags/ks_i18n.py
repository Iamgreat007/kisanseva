from django import template
from KisanSevaAPP.i18n import get_request_lang, translate, translate_crop, translate_status

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, key: str, **kwargs) -> str:
    """
    Translates any string or dot-key directly from the master translations.json
    using the active language for this request.
    """
    lang = context.get('KS_LANG') or context.get('CURRENT_LANG') or get_request_lang(context.get('request'))
    return translate(str(key), lang=lang, **kwargs)


@register.filter(name='t_status')
def t_status_filter(value, lang='en'):
    return translate_status(str(value or ''), lang=lang)


@register.filter(name='t_crop')
def t_crop_filter(value, lang='en'):
    return translate_crop(str(value or ''), lang=lang)
