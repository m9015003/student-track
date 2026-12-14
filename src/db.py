"""Database access.

On Cloudflare the app talks to D1 through the `DB` binding. When it runs as
ordinary Python (local tests), the same interface is backed by sqlite3.
Both adapters expose three async methods: all(), first() and run().

Never pass None as a query parameter: D1 cannot bind Python's None reliably,
so every column is NOT NULL with a '' or 0 default.
"""

import sqlite3

try:  # Only exists inside the Python Workers runtime.
    from pyodide.ffi import jsnull  # type: ignore
except ImportError:  # pragma: no cover - local Python
    jsnull = None


def _clean(value):
    if value is None or (jsnull is not None and value is jsnull):
        return None
    return value


def _check_params(params):
    for p in params:
        if p is None:
            raise ValueError("None cannot be used as a query parameter")
    return [int(p) if isinstance(p, bool) else p for p in params]


class D1Database:
    """Wraps a Cloudflare D1 binding (a JavaScript object)."""

    def __init__(self, binding):
        self.binding = binding

    def _stmt(self, sql, params):
        stmt = self.binding.prepare(sql)
        params = _check_params(params)
        if params:
            stmt = stmt.bind(*params)
        return stmt

    @staticmethod
    def _row(row):
        """Turn one D1 row into a dict. Newer runtimes already return Python
        dicts; older ones return JavaScript objects."""
        row = _clean(row)
        if row is None:
            return None
        if isinstance(row, dict):
            return {k: _clean(v) for k, v in row.items()}
        from js import Object  # type: ignore

        return {k: _clean(v) for k, v in Object.entries(row).to_py()}

    @staticmethod
    def _results(result):
        if isinstance(result, dict):
            return result.get("results") or []
        rows = result.results
        return rows if isinstance(rows, list) else list(rows)

    async def all(self, sql, *params):
        result = await self._stmt(sql, params).all()
        return [self._row(r) for r in self._results(result)]

    async def first(self, sql, *params):
        return self._row(await self._stmt(sql, params).first())

    async def run(self, sql, *params):
        await self._stmt(sql, params).run()


class SQLiteDatabase:
    """Local stand-in for D1, used by the tests."""

    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def apply_schema(self, sql):
        self.conn.executescript(sql)

    def _exec(self, sql, params):
        cur = self.conn.execute(sql, _check_params(params))
        return cur

    async def all(self, sql, *params):
        rows = self._exec(sql, params).fetchall()
        self.conn.commit()
        return [dict(r) for r in rows]

    async def first(self, sql, *params):
        row = self._exec(sql, params).fetchone()
        self.conn.commit()
        return dict(row) if row else None

    async def run(self, sql, *params):
        self._exec(sql, params)
        self.conn.commit()
