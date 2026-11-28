"""Swap the real MongoDB for an in-memory fake so tests run without Atlas.

The wrapper is generic: any mongomock method works as an async method, and
cursors support sort / skip / limit / to_list. So new routes need no changes here.
"""
import sys

import mongomock
import pytest

from app.core import database, ratelimit


class _AsyncCursor:
    """Looks like a PyMongo async cursor, backed by a mongomock cursor."""

    def __init__(self, cursor):
        self._cursor = cursor

    def sort(self, *a, **k):
        self._cursor = self._cursor.sort(*a, **k)
        return self

    def skip(self, n):
        self._cursor = self._cursor.skip(n)
        return self

    def limit(self, n):
        self._cursor = self._cursor.limit(n)
        return self

    async def to_list(self, length=None):
        items = list(self._cursor)
        return items if length is None else items[:length]

    def __aiter__(self):
        async def gen():
            for item in list(self._cursor):
                yield item

        return gen()


class _AsyncCollection:
    def __init__(self, col):
        self._col = col

    def find(self, *a, **k):
        # In PyMongo, find() is not awaited: it returns a cursor straight away.
        return _AsyncCursor(self._col.find(*a, **k))

    async def aggregate(self, *a, **k):
        # In PyMongo's async driver, aggregate() IS awaited and gives a cursor.
        return _AsyncCursor(self._col.aggregate(*a, **k))

    def __getattr__(self, name):
        attr = getattr(self._col, name)
        if not callable(attr):
            return attr

        async def call(*a, **k):
            return attr(*a, **k)

        return call


class _AsyncDB:
    def __init__(self):
        self._db = mongomock.MongoClient().db

    def __getattr__(self, name):
        return _AsyncCollection(self._db[name])


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    ratelimit.reset_all()  # every test starts with clean login limits
    db = _AsyncDB()

    async def connect():
        await database.create_indexes(db)  # the same indexes as production, incl. the unique ones

    async def disconnect():
        pass

    monkeypatch.setattr(database, "connect", connect)
    monkeypatch.setattr(database, "disconnect", disconnect)
    monkeypatch.setattr(database, "get_db", lambda: db)
    # Routes do `from app.core.database import get_db`, so patch every app module that has it.
    for name, module in list(sys.modules.items()):
        if name.startswith("app.") and hasattr(module, "get_db"):
            monkeypatch.setattr(module, "get_db", lambda: db)
    return db
