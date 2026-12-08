"""SQLite access. Stdlib only."""
import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", "rekap.db")

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS employees (
  id            INTEGER PRIMARY KEY,
  employee_no   TEXT NOT NULL UNIQUE,
  name          TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('employee','finance')),
  active        INTEGER NOT NULL DEFAULT 1,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Satu dokumen pengiriman (surat jalan / delivery order). Tanpa nilai uang.
CREATE TABLE IF NOT EXISTS deliveries (
  id            INTEGER PRIMARY KEY,
  employee_id   INTEGER NOT NULL REFERENCES employees(id),
  doc_type      TEXT NOT NULL DEFAULT 'surat_jalan'
                CHECK (doc_type IN ('surat_jalan','invoice')),
  sj_no         TEXT,
  sj_date       TEXT,
  company       TEXT,
  ship_to       TEXT,
  po_no         TEXT,
  jo_no         TEXT,
  status        TEXT NOT NULL DEFAULT 'menunggu'
                CHECK (status IN ('menunggu','perlu_cek','terverifikasi','ditolak')),
  image_path    TEXT NOT NULL,
  source        TEXT NOT NULL DEFAULT 'manual'
                CHECK (source IN ('ocr','vision','manual')),
  note          TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_dlv_emp ON deliveries(employee_id);
CREATE INDEX IF NOT EXISTS idx_dlv_status ON deliveries(status);
CREATE INDEX IF NOT EXISTS idx_dlv_date ON deliveries(sj_date);
-- Nomor surat jalan = identitas dokumen; kosong boleh, duplikat tidak.
CREATE UNIQUE INDEX IF NOT EXISTS idx_dlv_sj_no ON deliveries(sj_no)
  WHERE sj_no IS NOT NULL AND sj_no != '';

CREATE TABLE IF NOT EXISTS delivery_items (
  id          INTEGER PRIMARY KEY,
  delivery_id INTEGER NOT NULL REFERENCES deliveries(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  qty         REAL NOT NULL DEFAULT 1,
  unit        TEXT,
  size        TEXT,
  material    TEXT,
  position    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_item_dlv ON delivery_items(delivery_id);

CREATE TABLE IF NOT EXISTS audit_log (
  id          INTEGER PRIMARY KEY,
  delivery_id INTEGER NOT NULL REFERENCES deliveries(id) ON DELETE CASCADE,
  actor_id    INTEGER NOT NULL REFERENCES employees(id),
  field       TEXT NOT NULL,
  old_value   TEXT,
  new_value   TEXT,
  at          TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_audit_dlv ON audit_log(delivery_id);
"""


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    # Per-connection pragma: without it ON DELETE CASCADE never fires.
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def init_db():
    with conn() as c:
        c.executescript(SCHEMA)
    try:  # DB file readable by owner only
        os.chmod(DB_PATH, 0o600)
    except OSError:
        pass


def q(sql, args=()):
    with conn() as c:
        return c.execute(sql, args).fetchall()


def q1(sql, args=()):
    with conn() as c:
        return c.execute(sql, args).fetchone()


def execute(sql, args=()):
    with conn() as c:
        cur = c.execute(sql, args)
        return cur.lastrowid
