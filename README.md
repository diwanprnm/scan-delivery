# Rekap Surat Jalan

PWA pengumpulan & rekap **surat jalan / delivery order**. Foto/PDF dokumen → OCR (Tesseract) → fallback Claude vision → simpan ke SQLite → export Excel.

**Upload sekaligus banyak:** pilih beberapa foto dalam satu kali upload. Tiap foto dibaca sendiri dan menjadi satu dokumen terpisah (1 foto = 1 surat jalan).

Dokumen ini **tidak memuat harga**. Yang direkap: nomor surat jalan, tanggal, perusahaan tujuan, alamat kirim, No. PO, No. JO, dan rincian barang (nama, qty, satuan, ukuran, bahan).

## Jalankan

Backend dan frontend terpisah: FastAPI (Python) + React (Vite). Build frontend sekali, lalu satu proses Python menyajikan keduanya.

```bash
pip install -r requirements.txt
copy .env.example .env      # lalu isi SECRET_KEY dan SEED_ADMIN_PASSWORD

cd web && npm install && npm run build && cd ..    # sekali, atau tiap kali UI diubah
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Buka http://127.0.0.1:8000 — login admin pertama: `ADM-00001` / nilai `SEED_ADMIN_PASSWORD` di `.env`.

**Mode pengembangan UI** (hot reload, tanpa build):

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000   # terminal 1
cd web && npm run dev                                    # terminal 2, buka :5173
```

Vite mem-proxy `/api`, `/uploads`, `/static` ke port 8000, jadi tetap satu origin (cookie sesi jalan). Kalau `web/dist/` belum ada, `GET /` membalas 503 "Frontend belum dibangun".

`python selfcheck.py` — cek parser tanggal/qty/satuan, dua contoh surat jalan, kelengkapan field, OCR sungguhan, hash password. 8/8.

## OCR

Butuh binary Tesseract. Installer Windows **tidak** menambahkan dirinya ke PATH, jadi aplikasi mencari sendiri: variabel `TESSERACT_CMD`, lalu PATH, lalu lokasi install umum (`C:\Program Files\Tesseract-OCR\`, `%LOCALAPPDATA%\Programs\Tesseract-OCR\`, `/usr/bin`, `/opt/homebrew/bin`).

```bash
winget install UB-Mannheim.TesseractOCR
python -c "import extract; print(extract.pytesseract.get_tesseract_version())"   # harus cetak versi
```

Tanpa Tesseract, OCR dilewati dan ekstraksi jatuh ke Claude vision kalau `ANTHROPIC_API_KEY` diisi; kalau tidak ada keduanya, user mengisi form manual dan dokumen tersimpan sebagai `perlu_cek`.

`python selfcheck.py` ikut menguji OCR sungguhan pada tiga gambar di `tests/fixtures/` (Ritech, Delivery Order, CV Sinar Grafika) — dilewati otomatis kalau Tesseract tidak ada.

Prompt vision memerintahkan model **tidak menebak nominal** — dokumen surat jalan memang tanpa harga.

## Struktur

| File | Isi |
|---|---|
| `app.py` | Rute HTTP: API dokumen/karyawan/export, upload batch; sajikan SPA |
| `extract.py` | OCR + anchor surat jalan, fallback vision, cek kelengkapan |
| `db.py` | Skema SQLite (`deliveries`, `delivery_items`, `audit_log`) |
| `auth.py` | PBKDF2 password, cookie sesi bertanda HMAC |
| `web/` | Frontend React 18 + Vite 5 (SPA, build ke `web/dist`, disajikan di `/`) |
| `static/` | `tokens.css` (design token), `sw.js` (service worker shell), ikon PWA |
| `design/` | Prototipe HTML asal + screenshot |
| `postman/` | Koleksi uji v3 + exporter v2.1 |

## Peran

- **Karyawan** — unggah surat jalan sendiri, perbaiki field/rincian barang, tarik (hapus) selama belum `terverifikasi`. Tidak bisa mengubah status sendiri.
- **Finance** — lihat semua dokumen, verifikasi, tolak (dengan alasan), hapus beserta foto asli, kelola karyawan (aktif/nonaktif, ganti sandi), export Excel.

**Batch upload.** Form upload menerima banyak foto (`<input multiple>`). Server membaca semua file (`POST /api/extract` mengembalikan `results[]`, satu per foto), lalu form menampilkan daftar baris: nomor, perusahaan, status (siap / perlu dicek / duplikat). Klik satu baris untuk memperbaiki hasil bacanya, lalu "Simpan N dokumen" menyimpan semuanya sekaligus. Baris duplikat dilewati otomatis, bukan menggagalkan batch.

**Nomor surat jalan unik.** Unggah kedua dengan `sj_no` yang sama ditolak `409`, dan form upload memberi peringatan sebelum disimpan. Kosong boleh (dokumen rusak), duplikat tidak.

`GET /api/stats` menghitung KPI dari seluruh buku besar (total dokumen, total qty, baris barang, perlu dicek).

`uploads/` menyimpan foto asli, hanya bisa dibuka pemilik dokumen atau finance (`/uploads/{nama}`).

## Test dengan Postman

Koleksi v3 ada di `postman/collections/Rekap Surat Jalan API` (26 request, 58 assertion), environment `postman/environments/Rekap Local.environment.yaml`.

**Lewat CLI:**

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000   # terminal 1
postman collection run "postman/collections/Rekap Surat Jalan API" \
  -e "postman/environments/Rekap Local.environment.yaml"   # terminal 2
```

**Lewat aplikasi Postman desktop:** aplikasi tidak bisa mengimpor folder v3 (format itu hanya untuk CLI/git). Jalankan dulu:

```bash
python postman/export_v2.py
```

Lalu di Postman: **Import** → `postman/dist/Rekap Surat Jalan API.postman_collection.json`, dan **Import** → `postman/dist/Rekap Local.postman_environment.json`. Pilih environment "Rekap Local" di kanan atas, lalu Run collection.

Ulangi `python postman/export_v2.py` setiap kali YAML di `postman/collections/` diubah.

Hasil terakhir: 26/26 request, 58/58 assertion lolos, ~4 detik (v3 dan v2.1 sama-sama hijau).

Autentikasi lewat JSON: `POST /api/login` → cookie `sess`, `GET /api/me` (200 dengan `user: null` saat belum masuk), `POST /api/logout`. SPA memakai endpoint yang sama, jadi tidak ada rute form/redirect.

Urutan folder penting — `00 Public` jalan sebelum login, `01 Auth` membuat sesi, `05 PWA/Logout` menutup di akhir. Request saling menyambung lewat variabel koleksi (`imgPath`, `dlvId`, `empId`).

Reset data sebelum run ulang (koleksi idempoten, tapi DB menumpuk — nomor surat jalan akan bentrok):

```bash
python -c "import sqlite3,os;c=sqlite3.connect('rekap.db');c.execute('PRAGMA foreign_keys=ON');[c.execute('DELETE FROM '+t) for t in ('delivery_items','audit_log','deliveries')];c.execute(\"DELETE FROM employees WHERE employee_no!='ADM-00001'\");c.commit();[os.remove('uploads/'+f) for f in os.listdir('uploads')]"
```

Catatan cakupan: perubahan sandi hanya diperiksa sampai hash tersimpan — "sandi lama ditolak / sandi baru diterima" diuji di `selfcheck.py`.

Frontend: `python selfcheck.py` (8/8) untuk backend; UI diaudit lewat browser headless — 0 console error, 0 request gagal, tanpa overflow horizontal di lebar 390px.

## Deploy VPS (Docker, port 3007)

```bash
cp .env.example .env    # isi SECRET_KEY, SEED_ADMIN_PASSWORD, ANTHROPIC_API_KEY
docker compose up -d --build
```

Buka `http://IP-VPS:3007`. Kalau di belakang reverse proxy HTTPS, ganti port di
`docker-compose.yml` ke `127.0.0.1:3007:3007` dan set `COOKIE_SECURE=1` di `.env`.

Data (SQLite + uploads) tersimpan di volume `perspic-data` (`/data`).
Backup harian: `sh backup.sh` (cron: `0 2 * * * cd /path/perspic && sh backup.sh`).
