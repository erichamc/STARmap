import os


def join(path, *paths):
    if path.startswith('gs://'):
        return '/'.join([path] + list(paths))
    return os.path.join(path, *paths)
