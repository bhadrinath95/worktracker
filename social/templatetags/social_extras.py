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

    owner, repository = path_parts[1:3]
    branch_and_path = path_parts[4:]
    file_parts = branch_and_path[1:] 

    if repository.lower() == 'social' and file_parts[0].lower() == 'post':
        repository = 'Post'
        file_parts = file_parts[1:]

    raw_path = '/' + '/'.join(
        [owner, repository, branch_and_path[0], *file_parts]
    )
    return urlunsplit(
        ('https', 'raw.githubusercontent.com', raw_path, parsed.query, parsed.fragment)
    )
