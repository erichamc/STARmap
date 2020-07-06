"""Useful classes and methods for database models."""

import datajoint as dj
from starmap import io


class PathTableMixin:
    """Provides a `path` method for creating a method unique to a db key."""
    def path(self, column, key):
        """Given a key, provide a unique path based on the base directory, db and table."""
        key_hash = dj.hash.hash_key_values(key)
        return io.join(self._dir, self.database, self.table_name, column, key_hash)
