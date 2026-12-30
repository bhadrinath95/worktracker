from urllib.parse import urlsplit, urlunsplit

from django import template
from django.urls import reverse
from django.utils.http import urlencode

from ..media import media_content_type as get_media_content_type

register = template.Library()


@register.filter(name='github_raw_url')
def github_raw_url(value):
    if not value:
        return ''

    parsed = urlsplit(str(value))
    if parsed.scheme not in ('http', 'https'):
        return value

    if parsed.hostname in ('github.com', 'www.github.com'):
        path_parts = parsed.path.split('/')
        if (
            len(path_parts) < 6
            or not path_parts[1]
            or not path_parts[2]
            or path_parts[3] != 'blob'
            or not all(path_parts[4:])
        ):
            return value

        raw_path = '/' + '/'.join(path_parts[1:3] + path_parts[4:])
        value = urlunsplit(
            ('https', 'raw.githubusercontent.com', raw_path, parsed.query, parsed.fragment)
        )
    elif parsed.hostname != 'raw.githubusercontent.com':
        return value

    parsed_raw = urlsplit(value)
    if parsed_raw.path.lower().endswith('.enc'):
        raw_url = urlunsplit(
            ('https', 'raw.githubusercontent.com', parsed_raw.path, parsed_raw.query, '')
        )
        return f'{reverse("social:decrypt_image")}?{urlencode({"url": raw_url})}'
    return value


@register.filter(name='media_content_type')
def media_content_type(value):
    return get_media_content_type(str(value)) or ''
