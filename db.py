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
                CHECK (status IN ('menunggu','perlu_cek','diterima','ditolak')),
  image_path    TEXT,
  -- Bukti terima: foto dokumen yang di-upload finance saat menerima.
  approval_path TEXT,
  approved_by   INTEGER REFERENCES employees(id),
  approved_at   TEXT,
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


def _migrate_deliveries(c):
    """Bring an older deliveries table up to the current schema in place.

    Two changes need a table rebuild because SQLite cannot alter a CHECK
    constraint or a NOT NULL: image_path became nullable (a hand-typed document
    has no photo), and 'terverifikasi' was renamed to 'diterima' (approval now
    requires a photo). Columns added later only need ALTER TABLE.
    """
    cols = {r["name"]: r["notnull"] for r in c.execute("PRAGMA table_info(deliveries)")}
    if not cols:
        return
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='deliveries'"
                    ).fetchone()["sql"] or ""
    rebuild = cols.get("image_path") == 1 or "terverifikasi" in sql
    if rebuild:
        c.executescript("""
            PRAGMA foreign_keys=OFF;
            BEGIN;
            CREATE TABLE deliveries_new (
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
                            CHECK (status IN ('menunggu','perlu_cek','diterima','ditolak')),
              image_path    TEXT,
              approval_path TEXT,
              approved_by   INTEGER REFERENCES employees(id),
              approved_at   TEXT,
              source        TEXT NOT NULL DEFAULT 'manual'
                            CHECK (source IN ('ocr','vision','manual')),
              note          TEXT,
              created_at    TEXT NOT NULL DEFAULT (datetime('now')),
              updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
            );
            INSERT INTO deliveries_new
              (id,employee_id,doc_type,sj_no,sj_date,company,ship_to,po_no,jo_no,status,
               image_path,source,note,created_at,updated_at)
            SELECT id,employee_id,doc_type,sj_no,sj_date,company,ship_to,po_no,jo_no,
               CASE status WHEN 'terverifikasi' THEN 'diterima' ELSE status END,
               image_path,source,note,created_at,updated_at
            FROM deliveries;
            DROP TABLE deliveries;
            ALTER TABLE deliveries_new RENAME TO deliveries;
            COMMIT;
            PRAGMA foreign_keys=ON;
        """)
    else:
        for name, decl in (("approval_path", "TEXT"),
                           ("approved_by", "INTEGER REFERENCES employees(id)"),
                           ("approved_at", "TEXT")):
            if name not in cols:
                c.execute(f"ALTER TABLE deliveries ADD COLUMN {name} {decl}")


def init_db():
    with conn() as c:
        c.executescript(SCHEMA)
        _migrate_deliveries(c)
        # The rebuild drops the table, and SQLite drops its indexes with it, so
        # the schema has to run again — including the unique index on sj_no.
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
