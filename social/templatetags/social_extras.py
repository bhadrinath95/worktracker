from urllib.parse import urlsplit, urlunsplit

from django import template

register = template.Library()


@register.filter(name='github_raw_url')
def github_raw_url(value):
    if not value:
        return ''

    parsed = urlsplit(str(value))
    path_parts = parsed.path.split('/')
    if (
        parsed.scheme not in ('http', 'https')
        or parsed.hostname not in ('github.com', 'www.github.com')
        or len(path_parts) < 6
        or not path_parts[1]
        or not path_parts[2]
        or path_parts[3] != 'blob'
        or not all(path_parts[4:])
    ):
        return value

    raw_path = '/' + '/'.join(path_parts[1:3] + path_parts[4:])
    return urlunsplit(
        ('https', 'raw.githubusercontent.com', raw_path, parsed.query, parsed.fragment)
    )
