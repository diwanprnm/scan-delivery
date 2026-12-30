"""Perspic — FastAPI app. PWA (mobile-first) + desktop table."""
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

# ---------------------------------------------------------------- env
# Must run before importing db/auth: both read env at import time.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import db
import extract as ex
from auth import bot_token_ok, hash_password, make_session, read_session, verify_password

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
UPLOAD_DIR.mkdir(exist_ok=True)
MAX_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", 10 * 1024 * 1024))
MAX_BATCH = int(os.getenv("MAX_BATCH", 20))
ALLOWED = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "application/pdf": ".pdf",
}

WEB_DIST = Path("web/dist")

app = FastAPI(title="Perspic", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory="static"), name="static")
if WEB_DIST.is_dir():
    app.mount("/app", StaticFiles(directory=WEB_DIST, html=True), name="app")


def _spa_index():
    """The built React SPA. 404 until `npm run build` has been run in web/."""
    index = WEB_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Frontend belum dibangun: cd web && npm run build")
    return FileResponse(index, media_type="text/html")


@app.on_event("startup")
def _startup():
    db.init_db()
    _seed_finance()


def _seed_finance():
    """First-run admin so the app is usable without a console."""
    if db.q1("SELECT 1 FROM employees LIMIT 1"):
        return
    no = os.getenv("SEED_ADMIN_NO", "ADM-00001")
    pw = os.getenv("SEED_ADMIN_PASSWORD", "ganti-saya")
    db.execute(
        "INSERT INTO employees (employee_no,name,password_hash,role) VALUES (?,?,?,?)",
        (no, "Admin Keuangan", hash_password(pw), "finance"),
    )


# ---------------------------------------------------------------- middleware
class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline' "
            "https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            "img-src 'self' data: blob:; script-src 'self'; frame-ancestors 'none'"
        )
        return resp


app.add_middleware(SecurityHeaders)


# ---------------------------------------------------------------- deps
def current_user(request: Request):
    uid = read_session(request.cookies.get("sess", ""))
    if not uid:
        return None
    return db.q1("SELECT * FROM employees WHERE id=? AND active=1", (uid,))


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def require_finance(user=Depends(require_user)):
    if user["role"] != "finance":
        raise HTTPException(403, "Hanya admin keuangan")
    return user


def bot_or_finance(request: Request):
    if bot_token_ok(request.headers.get("X-Bot-Token")):
        return {"id": None, "role": "bot"}
    user = require_user(request)
    if user["role"] != "finance":
        raise HTTPException(403, "Hanya admin keuangan")
    return user


# ---------------------------------------------------------------- pages
@app.post("/api/login")
async def api_login(request: Request):
    """JSON login for the React SPA. Same cookie as the form route."""
    data = await request.json()
    employee_no = (data.get("employee_no") or "").strip()
    row = db.q1("SELECT * FROM employees WHERE employee_no=? AND active=1", (employee_no,))
    if not row or not verify_password(data.get("password") or "", row["password_hash"]):
        raise HTTPException(401, "Nomor pegawai atau kata sandi salah")
    resp = JSONResponse({"id": row["id"], "name": row["name"],
                         "employee_no": row["employee_no"], "role": row["role"]})
    resp.set_cookie("sess", make_session(row["id"]), httponly=True, samesite="lax",
                    secure=os.getenv("COOKIE_SECURE", "0") == "1", max_age=60 * 60 * 12)
    return resp


@app.post("/api/me/password")
async def change_password(request: Request, user=Depends(require_user)):
    """Ganti kata sandi sendiri: wajib cocok dengan sandi lama."""
    data = await request.json()
    cur = data.get("current_password") or ""
    new = data.get("new_password") or ""
    if len(new) < 6:
        raise HTTPException(400, "Kata sandi baru minimal 6 karakter")
    row = db.q1("SELECT password_hash FROM employees WHERE id=?", (user["id"],))
    if not row or not verify_password(cur, row["password_hash"]):
        raise HTTPException(400, "Kata sandi lama salah")
    db.execute("UPDATE employees SET password_hash=? WHERE id=?",
               (hash_password(new), user["id"]))
    return {"ok": True}


@app.get("/api/me")
def api_me(request: Request):
    """Who is signed in; the SPA calls this on boot.

    200 with {"user": null} when signed out: a 401 here is normal, and browsers
    log every 401 as a console error, which would make the SPA look broken.
    """
    user = current_user(request)
    if not user:
        return {"user": None}
    return {"user": {"id": user["id"], "name": user["name"],
                     "employee_no": user["employee_no"], "role": user["role"]}}


@app.post("/api/logout")
def api_logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("sess")
    return resp


@app.get("/")
def home():
    """React SPA. Auth is enforced by the API calls it makes, not here."""
    return _spa_index()


@app.get("/login")
def login_spa():
    """Login is a screen inside the SPA."""
    return _spa_index()


# ---------------------------------------------------------------- API: deliveries
@app.get("/api/deliveries")
def list_deliveries(request: Request, user=Depends(require_user),
                    status: str | None = None, q: str | None = None,
                    from_: str | None = None, to: str | None = None,
                    employee: int | None = None, limit: int = 50, offset: int = 0):
    sql = ["SELECT d.*, e.name AS employee_name, e.employee_no,",
           "(SELECT COUNT(*) FROM delivery_items i WHERE i.delivery_id=d.id) AS item_count,",
           "(SELECT COALESCE(SUM(qty),0) FROM delivery_items i WHERE i.delivery_id=d.id) AS total_qty",
           "FROM deliveries d JOIN employees e ON e.id = d.employee_id WHERE 1=1"]
    args: list = []
    if user["role"] != "finance":
        sql.append("AND d.employee_id = ?"); args.append(user["id"])
    if status:
        sql.append("AND d.status = ?"); args.append(status)
    if q:
        sql.append("AND (d.company LIKE ? OR d.sj_no LIKE ? OR d.po_no LIKE ? OR d.ship_to LIKE ?)")
        args += [f"%{q}%"] * 4
    if from_:
        sql.append("AND d.sj_date >= ?"); args.append(from_)
    if to:
        sql.append("AND d.sj_date <= ?"); args.append(to)
    if employee:
        sql.append("AND d.employee_id = ?"); args.append(employee)
    sql.append("ORDER BY d.id DESC LIMIT ? OFFSET ?")
    args += [min(limit, 200), max(offset, 0)]
    rows = db.q(" ".join(sql), args)
    return {"deliveries": [dict(r) for r in rows]}


@app.get("/api/stats")
def stats(user=Depends(require_user)):
    """KPI over the whole ledger, not just the page the client loaded."""
    where, args = "WHERE 1=1", []
    if user["role"] != "finance":
        where += " AND d.employee_id = ?"; args.append(user["id"])
    row = db.q1(f"""SELECT COUNT(*) AS n,
                           COALESCE(SUM(status='perlu_cek'),0) AS perlu_cek,
                           COALESCE(SUM(status='menunggu'),0) AS menunggu,
                           COALESCE(SUM(status='diterima'),0) AS diterima,
                           COALESCE(SUM(status='ditolak'),0) AS ditolak
                    FROM deliveries d {where}""", args)
    items = db.q1(f"""SELECT COUNT(*) AS n, COALESCE(SUM(qty),0) AS q
                      FROM delivery_items i
                      JOIN deliveries d ON d.id = i.delivery_id {where}""", args)
    out = dict(row)
    out["items"] = items["n"]
    out["total_qty"] = items["q"]
    return out


@app.get("/api/deliveries/{dlv_id}")
def get_delivery(dlv_id: int, user=Depends(require_user)):
    row = db.q1("SELECT d.*, e.name AS employee_name FROM deliveries d "
                "JOIN employees e ON e.id=d.employee_id WHERE d.id=?", (dlv_id,))
    if not row:
        raise HTTPException(404, "Dokumen tidak ada")
    if user["role"] != "finance" and row["employee_id"] != user["id"]:
        raise HTTPException(403, "Bukan dokumen kamu")
    items = db.q("SELECT * FROM delivery_items WHERE delivery_id=? ORDER BY position, id",
                 (dlv_id,))
    audit = db.q("SELECT a.*, e.name AS actor FROM audit_log a "
                 "JOIN employees e ON e.id=a.actor_id WHERE a.delivery_id=? ORDER BY a.id",
                 (dlv_id,))
    return {**dict(row), "items": [dict(i) for i in items],
            "audit": [dict(a) for a in audit]}


def _save_upload(file: UploadFile) -> tuple[str, str]:
    """Validate by magic bytes, store with a generated name. Returns (path, mime)."""
    head = file.file.read(32)
    file.file.seek(0)
    if head.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif head.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        mime = "image/webp"      # phone screenshots / WhatsApp shares
    elif head[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        mime = "image/heic"      # iPhone camera default
    elif head.startswith(b"%PDF"):
        mime = "application/pdf"
    else:
        raise HTTPException(400, "Format tidak didukung. Gunakan JPG, PNG, WEBP, atau PDF.")

    name = f"{secrets.token_hex(16)}{ALLOWED[mime]}"
    dest = UPLOAD_DIR / name
    total = 0
    with dest.open("wb") as out:
        while chunk := file.file.read(64 * 1024):
            total += len(chunk)
            if total > MAX_BYTES:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, "File terlalu besar")
            out.write(chunk)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    return str(dest), mime


@app.post("/api/upload")
def api_upload(file: UploadFile = File(...), user=Depends(require_user)):
    """Store one photo for a hand-typed document. No extraction.

    Manual entry is typed, so the photo is evidence rather than a source — running
    vision here would add 15-45 s to attaching an image for nothing.
    """
    path, mime = _save_upload(file)
    return {"image": path.replace(os.sep, "/"), "mime": mime}


@app.post("/api/extract")
def api_extract(files: list[UploadFile] = File(...), user=Depends(require_user)):
    """Photos -> one extraction per photo. Nothing is saved yet.

    The client uploads a batch (one surat jalan per photo) and gets a result per
    file; each result becomes its own delivery document on save.
    """
    if len(files) > MAX_BATCH:
        raise HTTPException(400, f"Maks {MAX_BATCH} foto sekali unggah")
    results = []
    for f in files:
        # One bad file must not sink the batch: the photo already on the phone is
        # often the only copy, so report the failure per file and keep going.
        try:
            path, _mime = _save_upload(f)
        except HTTPException as e:
            results.append({"image": None, "error": e.detail, "name": f.filename,
                            "fields": {}, "problems": [e.detail], "needs_review": True,
                            "duplicate": None, "status": "perlu_cek"})
            continue
        results.append({"image": path.replace(os.sep, "/"), "name": f.filename,
                        "_path": path})

    # Read the photos concurrently. One vision call on this endpoint swings between
    # 9 s and 130 s, and those slow calls are waits on the model, not our CPU: three
    # photos that took 62 s + 10 s + 132 s one after another finished in 19 s together.
    # The 4-file cap keeps the shared API from throwing 429s at a large batch.
    if any("_path" in r for r in results):
        todo = [r for r in results if "_path" in r]
        pool_n = min(int(os.getenv("OCR_WORKERS", "4")), len(todo))
        with ThreadPoolExecutor(max_workers=pool_n) as pool:
            read = pool.map(lambda r: _read_one(r, user["id"]), todo)
        for r, res in zip(todo, read):
            r.update(res)
    for r in results:
        r.pop("_path", None)
    return {"results": results}


def _read_one(row: dict, user_id: int) -> dict:
    """Extract one stored photo. Errors become a result, never an exception."""
    path = row["_path"]
    try:
        result = ex.extract(path)
    except Exception:
        return {"error": "Dokumen gagal dibaca", "fields": {},
                "problems": ["Dokumen gagal dibaca"], "needs_review": True,
                "duplicate": None, "status": "perlu_cek",
                "image": path.replace(os.sep, "/"), "name": row["name"]}
    problems = ex.check_completeness(result)
    duplicate = None
    if result.get("sj_no"):
        dup = db.q1("SELECT id, employee_id FROM deliveries WHERE sj_no=?",
                    (result["sj_no"],))
        if dup:
            duplicate = {"id": dup["id"], "mine": dup["employee_id"] == user_id}
    return {
        "image": path.replace(os.sep, "/"),
        "name": row["name"],
        "fields": result,
        "needs_review": bool(problems),
        "problems": problems,
        "duplicate": duplicate,
        "status": "perlu_cek" if problems else "menunggu",
    }


ITEM_COLS = ("name", "qty", "unit", "size", "material")


def _insert_items(c, delivery_id: int, items):
    for pos, it in enumerate(items or []):
        c.execute(
            "INSERT INTO delivery_items (delivery_id,name,qty,unit,size,material,position) "
            "VALUES (?,?,?,?,?,?,?)",
            (delivery_id, str(it.get("name") or "").strip(),
             ex._norm_qty(it.get("qty")), it.get("unit"), it.get("size"),
             it.get("material"), pos),
        )


@app.post("/api/deliveries")
async def create_delivery(request: Request, user=Depends(require_user)):
    data = await request.json()
    # Manual entry has no photo: the row is typed, not scanned. OCR results and
    # uploads always carry one, so this only relaxes the hand-typed path.
    source = data.get("source", "manual")
    if source != "manual" and not data.get("image_path"):
        raise HTTPException(400, "Dokumen harus punya foto")
    sj_no = (data.get("sj_no") or "").strip() or None
    if sj_no and db.q1("SELECT 1 FROM deliveries WHERE sj_no=?", (sj_no,)):
        raise HTTPException(409, f"Surat jalan {sj_no} sudah pernah diunggah")
    with db.conn() as c:
        cur = c.execute(
            """INSERT INTO deliveries (employee_id,doc_type,sj_no,sj_date,company,ship_to,
                  po_no,jo_no,status,image_path,source,note)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (user["id"], data.get("doc_type", "surat_jalan"), sj_no,
             data.get("sj_date"), data.get("company"), data.get("ship_to"),
             data.get("po_no"), data.get("jo_no"), data.get("status", "menunggu"),
             data["image_path"], data.get("source", "manual"), data.get("note")),
        )
        delivery_id = cur.lastrowid
        _insert_items(c, delivery_id, data.get("items"))
    return {"id": delivery_id}


@app.patch("/api/deliveries/{dlv_id}")
async def update_delivery(dlv_id: int, request: Request, user=Depends(require_user)):
    row = db.q1("SELECT * FROM deliveries WHERE id=?", (dlv_id,))
    if not row:
        raise HTTPException(404, "Dokumen tidak ada")
    if user["role"] != "finance" and row["employee_id"] != user["id"]:
        raise HTTPException(403, "Bukan dokumen kamu")

    data = await request.json()
    editable = ("sj_no", "sj_date", "company", "ship_to", "po_no", "jo_no", "note")
    if user["role"] == "finance":
        editable += ("status",)  # employees must not self-approve
    changes = {k: data[k] for k in editable if k in data and data[k] != row[k]}
    if "sj_no" in changes and changes["sj_no"]:
        dup = db.q1("SELECT 1 FROM deliveries WHERE sj_no=? AND id!=?",
                    (changes["sj_no"], dlv_id))
        if dup:
            raise HTTPException(409, f"Surat jalan {changes['sj_no']} sudah ada")
    with db.conn() as c:
        for field, new in changes.items():
            c.execute(f"UPDATE deliveries SET {field}=? WHERE id=?", (new, dlv_id))
            c.execute("INSERT INTO audit_log (delivery_id,actor_id,field,old_value,new_value) "
                      "VALUES (?,?,?,?,?)",
                      (dlv_id, user["id"], field, str(row[field]), str(new)))
        if changes:
            c.execute("UPDATE deliveries SET updated_at=datetime('now') WHERE id=?", (dlv_id,))
    return {"updated": list(changes)}


@app.put("/api/deliveries/{dlv_id}/items")
async def replace_items(dlv_id: int, request: Request, user=Depends(require_user)):
    """Replace all line items. Shows as one audit entry."""
    row = db.q1("SELECT * FROM deliveries WHERE id=?", (dlv_id,))
    if not row:
        raise HTTPException(404, "Dokumen tidak ada")
    if user["role"] != "finance" and row["employee_id"] != user["id"]:
        raise HTTPException(403, "Bukan dokumen kamu")

    data = await request.json()
    items = data.get("items") or []
    with db.conn() as c:
        old = c.execute("SELECT COUNT(*) FROM delivery_items WHERE delivery_id=?",
                        (dlv_id,)).fetchone()[0]
        c.execute("DELETE FROM delivery_items WHERE delivery_id=?", (dlv_id,))
        _insert_items(c, dlv_id, items)
        c.execute("INSERT INTO audit_log (delivery_id,actor_id,field,old_value,new_value) "
                  "VALUES (?,?,?,?,?)",
                  (dlv_id, user["id"], "items", f"{old} item", f"{len(items)} item"))
        c.execute("UPDATE deliveries SET updated_at=datetime('now') WHERE id=?", (dlv_id,))
    return {"items": len(items)}


@app.post("/api/deliveries/approve")
def approve_document(file: UploadFile = File(...), user=Depends(require_user)):
    """Approval photo -> mark the matching document 'diterima'.

    The photo is read with the normal extraction pipeline to get its surat jalan
    number, then matched against an existing document. A photo that reads no
    number, or whose number matches nothing, is refused: approval evidence must
    belong to a document we already have.
    """
    path, _mime = _save_upload(file)
    try:
        found = ex.extract(path)
    except Exception:
        found = None
    sj_no = ex._tidy_sj_no((found or {}).get("sj_no"))
    if not sj_no:
        _remove_image(path)
        raise HTTPException(422, "Nomor surat jalan pada foto tidak terbaca. "
                                 "Coba foto ulang lebih terang dan tegak.")
    row = db.q1("SELECT id, status FROM deliveries WHERE sj_no=?", (sj_no,))
    if not row:
        _remove_image(path)
        raise HTTPException(404, f"Dokumen dengan nomor {sj_no} tidak ditemukan.")
    if row["status"] == "diterima":
        _remove_image(path)
        return {"ok": True, "id": row["id"], "sj_no": sj_no, "already": True}
    db.execute(
        "UPDATE deliveries SET status='diterima', approval_path=?, approved_by=?, "
        "approved_at=datetime('now'), updated_at=datetime('now') WHERE id=?",
        (path.replace(os.sep, "/"), user["id"], row["id"]))
    db.execute("INSERT INTO audit_log (delivery_id,actor_id,field,old_value,new_value) "
               "VALUES (?,?,?,?,?)", (row["id"], user["id"], "status",
                                      row["status"], "diterima"))
    return {"ok": True, "id": row["id"], "sj_no": sj_no, "already": False}


@app.post("/api/deliveries/{dlv_id}/approve")
def approve_by_id(dlv_id: int, file: UploadFile = File(...), user=Depends(require_user)):
    """Manual approval from the detail dialog: the photo is the evidence, the id
    is the match. Still requires a photo — that is the whole point of approval."""
    row = db.q1("SELECT * FROM deliveries WHERE id=?", (dlv_id,))
    if not row:
        raise HTTPException(404, "Dokumen tidak ada")
    if row["status"] == "diterima":
        return {"ok": True, "id": dlv_id, "already": True}
    path, _mime = _save_upload(file)
    db.execute(
        "UPDATE deliveries SET status='diterima', approval_path=?, approved_by=?, "
        "approved_at=datetime('now'), updated_at=datetime('now') WHERE id=?",
        (path.replace(os.sep, "/"), user["id"], dlv_id))
    db.execute("INSERT INTO audit_log (delivery_id,actor_id,field,old_value,new_value) "
               "VALUES (?,?,?,?,?)", (dlv_id, user["id"], "status",
                                      row["status"], "diterima"))
    return {"ok": True, "id": dlv_id, "already": False}


@app.post("/api/deliveries/{dlv_id}/reject")
def reject(dlv_id: int, user=Depends(require_finance), note: str | None = None):
    if not db.q1("SELECT 1 FROM deliveries WHERE id=?", (dlv_id,)):
        raise HTTPException(404, "Dokumen tidak ada")
    db.execute("UPDATE deliveries SET status='ditolak', note=?, updated_at=datetime('now') "
               "WHERE id=?", (note, dlv_id))
    db.execute("INSERT INTO audit_log (delivery_id,actor_id,field,old_value,new_value) "
               "VALUES (?,?,?,?,?)", (dlv_id, user["id"], "status", "ditolak", note or ""))
    return {"ok": True}


@app.delete("/api/deliveries/{dlv_id}")
def delete_delivery(dlv_id: int, user=Depends(require_user)):
    row = db.q1("SELECT * FROM deliveries WHERE id=?", (dlv_id,))
    if not row:
        raise HTTPException(404, "Dokumen tidak ada")
    if user["role"] != "finance":
        # Employees may only withdraw their own document while still unverified.
        if row["employee_id"] != user["id"] or row["status"] == "diterima":
            raise HTTPException(403, "Tidak bisa dihapus")
    db.execute("DELETE FROM deliveries WHERE id=?", (dlv_id,))
    _remove_image(row["image_path"])
    _remove_image(row["approval_path"])
    return {"ok": True}


def _remove_image(image_path: str | None):
    if not image_path:
        return
    name = Path(image_path).name
    if db.q1("SELECT 1 FROM deliveries WHERE image_path LIKE ? OR approval_path LIKE ? "
             "LIMIT 1", (f"%{name}", f"%{name}")):
        return  # still referenced
    try:
        (UPLOAD_DIR / name).unlink(missing_ok=True)
    except OSError:
        pass


@app.get("/api/export.xlsx")
def export_xlsx(user=Depends(require_finance), from_: str | None = None,
                to: str | None = None, employee: int | None = None,
                status: str | None = None, q: str | None = None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    sql = ["SELECT d.id,d.sj_no,d.sj_date,d.company,d.ship_to,d.po_no,d.jo_no,d.status,",
           "e.name AS employee_name FROM deliveries d",
           "JOIN employees e ON e.id=d.employee_id WHERE 1=1"]
    args: list = []
    if from_:
        sql.append("AND d.sj_date >= ?"); args.append(from_)
    if to:
        sql.append("AND d.sj_date <= ?"); args.append(to)
    if employee:
        sql.append("AND d.employee_id = ?"); args.append(employee)
    if status:
        sql.append("AND d.status = ?"); args.append(status)
    if q:
        sql.append("AND (d.company LIKE ? OR d.sj_no LIKE ? OR d.po_no LIKE ? OR d.ship_to LIKE ?)")
        args += [f"%{q}%"] * 4
    sql.append("ORDER BY d.sj_date, d.id")
    rows = db.q(" ".join(sql), args)

    wb = Workbook()
    ws = wb.active
    ws.title = "Perspic"
    headers = ["No", "No. Surat Jalan", "Tanggal", "Perusahaan", "Alamat Kirim",
               "No. PO", "No. JO", "Jumlah Item", "Total Qty", "Karyawan", "Status"]
    ws.append(headers)
    head_fill = PatternFill("solid", fgColor="2370EC")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="center")

    for n, r in enumerate(rows, 1):
        agg = db.q1("SELECT COUNT(*) AS n, COALESCE(SUM(qty),0) AS q "
                    "FROM delivery_items WHERE delivery_id=?", (r["id"],))
        ws.append([n, r["sj_no"], r["sj_date"], r["company"], r["ship_to"],
                   r["po_no"], r["jo_no"], agg["n"], agg["q"],
                   r["employee_name"], r["status"]])

    for col, width in zip("ABCDEFGHIJK", (6, 20, 12, 28, 40, 18, 16, 12, 10, 20, 14)):
        ws.column_dimensions[col].width = width

    buf = io_bytes()
    wb.save(buf)
    name = f"rekap-surat-jalan-{datetime.now():%Y%m%d}.xlsx"
    return Response(buf.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


def io_bytes():
    import io
    return io.BytesIO()


@app.get("/api/employees")
def list_employees(user=Depends(require_finance)):
    rows = db.q("SELECT id,employee_no,name,role,active FROM employees ORDER BY id")
    return {"employees": [dict(r) for r in rows]}


@app.post("/api/employees")
async def create_employee(request: Request, user=Depends(require_finance)):
    data = await request.json()
    try:
        emp_id = db.execute(
            "INSERT INTO employees (employee_no,name,password_hash,role) VALUES (?,?,?,?)",
            (data["employee_no"].strip(), data["name"].strip(),
             hash_password(data["password"]), data.get("role", "employee")),
        )
    except Exception as exc:
        raise HTTPException(400, f"Gagal: {exc}") from exc
    return {"id": emp_id}


@app.patch("/api/employees/{emp_id}")
async def update_employee(emp_id: int, request: Request, user=Depends(require_finance)):
    data = await request.json()
    if emp_id == user["id"] and data.get("active") == 0:
        raise HTTPException(400, "Jangan nonaktifkan akun sendiri")
    fields = {}
    if "name" in data:
        fields["name"] = str(data["name"]).strip()
    if "active" in data:
        fields["active"] = 1 if data["active"] else 0
    if data.get("password"):
        fields["password_hash"] = hash_password(data["password"])
    if not fields:
        raise HTTPException(400, "Tidak ada perubahan")
    sets = ", ".join(f"{k}=?" for k in fields)
    db.execute(f"UPDATE employees SET {sets} WHERE id=?", (*fields.values(), emp_id))
    return {"updated": list(fields)}


# ---------------------------------------------------------------- bot endpoints
@app.post("/bot/upload")
def bot_upload(file: UploadFile = File(...), _=Depends(bot_or_finance)):
    path, _mime = _save_upload(file)
    result = ex.extract(path)
    problems = ex.check_completeness(result)
    return {"image": path.replace(os.sep, "/"), "fields": result,
            "needs_review": bool(problems), "problems": problems}


@app.get("/bot/summary")
def bot_summary(_=Depends(bot_or_finance)):
    row = db.q1("""SELECT COUNT(*) AS n, SUM(status='perlu_cek') AS review,
                          (SELECT COUNT(*) FROM delivery_items) AS items
                   FROM deliveries""")
    return dict(row)


# ---------------------------------------------------------------- uploads
@app.get("/uploads/{name}")
def get_upload(name: str, user=Depends(require_user)):
    """Serve a stored document photo. Owner or finance only.

    Files not yet attached to a delivery are pre-save previews of this user's own
    upload, so any signed-in user may read them — the name is a random 32-hex token.
    """
    if Path(name).name != name or not name:
        raise HTTPException(400, "Nama file tidak valid")
    row = db.q1("SELECT employee_id FROM deliveries WHERE image_path LIKE ? "
                "OR approval_path LIKE ?", (f"%{name}", f"%{name}"))
    if row and user["role"] != "finance" and row["employee_id"] != user["id"]:
        raise HTTPException(403, "Bukan dokumen kamu")
    path = UPLOAD_DIR / name
    if not path.is_file():
        raise HTTPException(404, "Berkas tidak ada")
    return FileResponse(path, headers={"Content-Disposition": f'inline; filename="{name}"'})


# ---------------------------------------------------------------- PWA
@app.get("/manifest.webmanifest")
def manifest():
    return JSONResponse({
        "name": "Perspic",
        "short_name": "Perspic",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#F7F9FC",
        "theme_color": "#2370EC",
        "icons": [
            {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/static/icon-maskable.png", "sizes": "512x512", "type": "image/png",
             "purpose": "maskable"},
        ],
    }, media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return Response(Path("static/sw.js").read_text(encoding="utf-8"),
                    media_type="application/javascript",
                    headers={"Cache-Control": "no-cache"})
