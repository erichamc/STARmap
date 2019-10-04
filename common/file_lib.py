import logging
import os

import gcsfs

_GCS_FILE_SYSTEM = None
def fs():
    global _GCS_FILE_SYSTEM
    if not _GCS_FILE_SYSTEM:
        import gcsfs
        _GCS_FILE_SYSTEM = gcsfs.GCSFileSystem(
            project='starmap-251322',
            token='/Users/chrisroat/.config/gcloud/legacy_credentials/croat@stanford.edu/adc.json')
    return _GCS_FILE_SYSTEM


# STORAGE_CACHE_DIR = 'gcs_cache'
# _STORAGE_CLIENT = None
# def get_storage_client():
#     global _STORAGE_CLIENT
#     if not _STORAGE_CLIENT:
#         from google.cloud import storage  # pylint: disable=no-name-in-module
#         _STORAGE_CLIENT = storage.Client()
#     return _STORAGE_CLIENT

def is_gcs(path):
    return path.startswith('gs://')

def makedirs(path, exist_ok=False):
    if is_gcs(path):
        fs().makedirs(path, exist_ok=exist_ok)
    else:
        os.makedirs(path, exist_ok=exist_ok)

class File:

    def __init__(self, fname, mode):
        if is_gcs(fname):
            self.file_obj = fs().open(fname, mode)
        else:
            self.file_obj = open(fname, mode)

    def __enter__(self):
        return self.file_obj

    def __exit__(self, type, value, traceback):
        self.file_obj.close()


# class LocallyCachedFile:

#     def __init__(self, fname, mode):
#         self.blob = None
#         self.local_fname = None

#         if is_gcs(fname):
#             gcs_full_path = fname[5:]

#             split = gcs_full_path.find('/')
#             bucket_name = gcs_full_path[:split]
#             path = gcs_full_path[split+1:]
#             self.local_fname = os.path.join(STORAGE_CACHE_DIR, gcs_full_path)

#             bucket = get_storage_client().get_bucket(bucket_name)
#             blob = bucket.blob(path)

#             # TODO: Change os.path.exists to timestamp checks.
#             if mode.find('r') >= 0:
#                 if not os.path.exists(self.local_fname):
#                     os.makedirs(os.path.dirname(self.local_fname), exist_ok=True)
#                     blob.download_to_filename(self.local_fname)
#             else:
#                 if not os.path.exists(self.local_fname):
#                     os.makedirs(os.path.dirname(self.local_fname), exist_ok=True)
#                 self.blob = blob

#             self.file_obj = open(self.local_fname, mode)
#         else:
#             if mode.find('w') >= 0:
#                 dirname = os.path.dirname(fname)
#                 if not os.path.isdir(dirname):  # TODO: handle existing file with same name as dirname.
#                     os.makedirs(dirname, exist_ok=True)
#             self.file_obj = open(fname, mode)

#     def __enter__(self):
#         return self.file_obj

#     def __exit__(self, type, value, traceback):
#         self.file_obj.close()
#         if self.blob:  # Write mode
#             self.blob.upload_from_filename(self.local_fname)
