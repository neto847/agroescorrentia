"""Acceso a datos dual: PostgreSQL (Neon) si existe DATABASE_URL; SQLite en local y pruebas."""
import os, sqlite3
from contextlib import contextmanager
from pathlib import Path

DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
PG = DATABASE_URL.startswith(('postgres://', 'postgresql://'))
ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.getenv('DB_PATH', str(ROOT / 'data' / 'agro.sqlite3')))

if PG:
    import psycopg
    from psycopg.rows import dict_row
    IntegrityError = (sqlite3.IntegrityError, psycopg.IntegrityError)
else:
    DB.parent.mkdir(parents=True, exist_ok=True)
    IntegrityError = sqlite3.IntegrityError

TABLES = ('users', 'sessions', 'parcels', 'rainfall', 'simulations', 'audit')


def _pg_sql(sql, has_params):
    # '?' -> '%s'; los '%' literales se escapan solo cuando hay parámetros
    return sql.replace('%', '%%').replace('?', '%s') if has_params else sql


class Conn:
    """Envoltura mínima con la misma interfaz para ambos motores."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=None):
        if PG:
            return self.raw.execute(_pg_sql(sql, params is not None), params)
        return self.raw.execute(sql, params or ())

    def insert(self, sql, params):
        """INSERT que devuelve el id generado."""
        if PG:
            return self.raw.execute(_pg_sql(sql, True) + ' RETURNING id', params).fetchone()['id']
        return self.raw.execute(sql, params).lastrowid

    def script(self, text):
        for stmt in (s.strip() for s in text.split(';')):
            if stmt:
                self.execute(stmt)


@contextmanager
def db():
    if PG:
        # ClientCursor: parámetros enlazados en cliente (compatible con pooler de Neon)
        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row, cursor_factory=psycopg.ClientCursor, connect_timeout=30)
    else:
        raw = sqlite3.connect(DB, timeout=30)
        raw.row_factory = sqlite3.Row
        raw.execute('PRAGMA foreign_keys=ON')
    try:
        yield Conn(raw)
        raw.commit()
    finally:
        raw.close()


def schema():
    pk = 'BIGSERIAL PRIMARY KEY' if PG else 'INTEGER PRIMARY KEY'
    real = 'DOUBLE PRECISION' if PG else 'REAL'
    uid = 'BIGINT' if PG else 'INTEGER'
    return f'''CREATE TABLE IF NOT EXISTS users(id {pk}, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id {uid} REFERENCES users(id) ON DELETE CASCADE, expires TEXT);
    CREATE TABLE IF NOT EXISTS parcels(id {pk}, name TEXT NOT NULL, description TEXT, polygon TEXT NOT NULL, dem TEXT NOT NULL, cell_m {real} NOT NULL, soil TEXT NOT NULL, created TEXT);
    CREATE TABLE IF NOT EXISTS rainfall(id {pk}, parcel_id {uid} REFERENCES parcels(id) ON DELETE CASCADE, rain_mm {real}, duration_h {real}, started TEXT, ended TEXT, station TEXT, lat {real}, lon {real});
    CREATE TABLE IF NOT EXISTS simulations(id {pk}, parcel_id {uid} REFERENCES parcels(id) ON DELETE CASCADE, rainfall_id {uid} REFERENCES rainfall(id) ON DELETE SET NULL, name TEXT, payload TEXT, result TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS audit(id {pk}, user_id {uid}, action TEXT, details TEXT, created TEXT);
    CREATE INDEX IF NOT EXISTS idx_rainfall_parcel ON rainfall(parcel_id);
    CREATE INDEX IF NOT EXISTS idx_sim_parcel ON simulations(parcel_id);
    CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)'''


def dump_json():
    """Respaldo lógico (PostgreSQL): todas las tablas como diccionario."""
    with db() as c:
        return {t: [dict(r) for r in c.execute(f'SELECT * FROM {t}').fetchall()] for t in TABLES}
