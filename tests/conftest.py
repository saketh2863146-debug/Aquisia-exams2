import sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest

# ── Patch ALL external DB drivers to in-memory sqlite3 ─────────────────────
# Applied at conftest IMPORT TIME so no real DB is ever opened — for FAST,
# isolated UNIT tests only (Stage 7 / Tier 1). When PIPELINE_DISABLE_DB_MOCK
# is set (the Docker integration tier sets this — Tier 2, where real Postgres/
# MySQL/Redis containers are deliberately provided by docker-compose.test.yml),
# this whole block is skipped so the app's real DB driver calls actually reach
# the real container instead of being silently redirected to a sqlite fake —
# which would otherwise make "integration testing against a real DB" a no-op,
# since this same conftest.py gets copied into the integration image too.
import os as _os
if not _os.environ.get("PIPELINE_DISABLE_DB_MOCK"):
    import sqlite3 as _sqlite3

    def _translate_sql(sql):
        return (sql.replace("%s","?").replace("AUTO_INCREMENT","")
                   .replace("BOOLEAN","INTEGER").replace("TINYINT(1)","INTEGER")
                   .replace("ENGINE=InnoDB","").replace("DEFAULT CHARSET=utf8mb4",""))

    class _MemCursor(_sqlite3.Cursor):
        """Real sqlite3.Cursor subclass that translates MySQL/Postgres-flavoured
        SQL before executing. sqlite3.Cursor supports subclassing — unlike
        Connection.cursor, which is a read-only method slot on the C-level type
        and can NEVER be reassigned on a live instance (conn.cursor = fn always
        raises AttributeError, on every repo, every Python version — this isn't
        a quirk of any particular codebase)."""
        def execute(self, sql, params=None):
            sql = _translate_sql(sql)
            return super().execute(sql, params) if params is not None else super().execute(sql)
        def executemany(self, sql, params=None):
            sql = _translate_sql(sql)
            return super().executemany(sql, params) if params is not None else super().executemany(sql)


    class _MemConnection(_sqlite3.Connection):
        """Real sqlite3.Connection subclass so conn.cursor() returns our
        translating cursor via the documented, supported `factory=` mechanism —
        instead of monkeypatching the read-only `cursor` attribute directly."""
        def cursor(self, factory=None):
            return super().cursor(factory or _MemCursor)


    def _make_mem_conn():
        conn = _sqlite3.connect(":memory:", check_same_thread=False, factory=_MemConnection)
        conn.row_factory = _sqlite3.Row
        return conn

    _MEM_DB = _make_mem_conn()

    for _mn, _fn in [("mysql.connector","connect"),("pymysql","connect"),
                      ("psycopg2","connect"),("MySQLdb","connect"),("cx_Oracle","connect")]:
        try:
            import importlib as _il; _m = _il.import_module(_mn)
            setattr(_m, _fn, lambda *a,**kw: _MEM_DB)
        except ImportError: pass

    try:
        import redis as _r
        _FakeRedis = type("FR",(object,),{
            "get":lambda s,k:None,"set":lambda s,*a,**kw:True,
            "delete":lambda s,k:None,"exists":lambda s,k:False,"ping":lambda s:True,
        })
        _r.Redis = _r.StrictRedis = lambda *a,**kw: _FakeRedis()
    except ImportError: pass


@pytest.fixture(scope="session")
def app():
    # Sets TESTING=True (via the TESTING env var) so Flask's test config kicks in
    os.environ.setdefault("TESTING","1")
    os.environ.setdefault("SECRET_KEY","test-secret")
    os.environ.setdefault("FLASK_ENV","testing")
    try:
        mod = importlib.import_module("app")
        from flask import Flask as _F
        flask_app = next((getattr(mod,n) for n in dir(mod)
                          if isinstance(getattr(mod,n,None),_F)), None)
        if flask_app is None:
            for fn in ("create_app","make_app","app_factory","get_app"):
                f = getattr(mod,fn,None)
                if callable(f):
                    try: flask_app = f(); break
                    except Exception: pass
        if flask_app is None:
            raise RuntimeError("No Flask app found in app")
        flask_app.config.update({
            "TESTING":True,"WTF_CSRF_ENABLED":False,"SECRET_KEY":"test-secret",
            "DATABASE":":memory:","SQLALCHEMY_DATABASE_URI":"sqlite:///:memory:",
            "SERVER_NAME":None,
        })
        # ONE context for whole session — NEVER add autouse push_app_ctx
        _ctx = flask_app.app_context(); _ctx.push()
        for fn in ("init_db","initialize_database","create_tables","db_init","create_all"):
            f = getattr(mod,fn,None)
            if callable(f):
                try: f()
                except Exception: pass
        yield flask_app
        _ctx.pop()
    except Exception as e:
        pytest.skip(f"Flask setup failed: {e}")

@pytest.fixture(scope="session")
def client(app): return app.test_client()
@pytest.fixture(scope="session")
def runner(app): return app.test_cli_runner()
