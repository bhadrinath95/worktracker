import os
from urllib.parse import urlsplit


MEDIA_CONTENT_TYPES = {
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png': 'image/png',
    '.gif': 'image/gif',
    '.bmp': 'image/bmp',
    '.webp': 'image/webp',
    '.mp4': 'video/mp4',
    '.m4v': 'video/mp4',
    '.webm': 'video/webm',
    '.mov': 'video/quicktime',
    '.ogv': 'video/ogg',
}


def media_extension(path):
    extension = os.path.splitext(urlsplit(path).path.lower())[1]
    if extension == '.enc':
        extension = os.path.splitext(os.path.splitext(urlsplit(path).path.lower())[0])[1]
    return extension


def media_content_type(path):
    return MEDIA_CONTENT_TYPES.get(media_extension(path))


def media_kind(path):
    content_type = media_content_type(path)
    if content_type and content_type.startswith(('image/', 'video/')):
        return content_type.split('/', 1)[0]
    return None


def media_output_filename(output_filename, original_filename):
    base_name, supplied_extension = os.path.splitext(output_filename)
    supplied_extension = supplied_extension.lower()
    if supplied_extension not in MEDIA_CONTENT_TYPES:
        base_name = output_filename

    original_extension = os.path.splitext(original_filename)[1].lower()
    extension = (
        original_extension
        if original_extension in MEDIA_CONTENT_TYPES
        else supplied_extension.lower()
    )
    return f'{base_name}{extension}'
