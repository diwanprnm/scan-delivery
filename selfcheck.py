#!/usr/bin/env python
"""Idempotent check: date/qty parsing, surat jalan parsing, completeness, auth.

Run: python selfcheck.py
No framework, no marked codes — just asserts against real function output.
"""
import os
import sys

os.environ.setdefault("SECRET_KEY", "test-key-not-for-prod")

import auth
from extract import (_norm_date, _norm_qty, _norm_unit, check_completeness,
                     parse_ocr)


def test_dates():
    cases = {
        "18 Agu 2026": "2026-08-18",
        "18/08/2026": "2026-08-18",
        "18-08-2026": "2026-08-18",
        "1-Dec-2026": "2026-12-01",
        "3 Des 2026": "2026-12-03",
        "Aug 18, 2026": "2026-08-18",
        "18 Agustus 2026": "2026-08-18",
        "bukan tanggal": None,
        "": None,
    }
    for raw, want in cases.items():
        got = _norm_date(raw)
        assert got == want, f"_norm_date({raw!r}) = {got}, want {want}"


def test_qty():
    cases = {"100": 100.0, "1": 1.0, "1,5": 1.5, "1.5": 1.5, "": 1.0, None: 1.0,
             "2 Pcs": 2.0, "x": 1.0}
    for raw, want in cases.items():
        got = _norm_qty(raw)
        assert got == want, f"_norm_qty({raw!r}) = {got}, want {want}"


def test_unit():
    cases = {"Pcs": "Pcs", "pcs.": "Pcs", "PC": "Pcs", "Unit": "Unit",
             "Rim": "Rim", "Lembar": "Lembar", "dus": "Box", "": None, None: None}
    for raw, want in cases.items():
        got = _norm_unit(raw)
        assert got == want, f"_norm_unit({raw!r}) = {got}, want {want}"


def test_parse_ritech():
    """Dokumen contoh 1: Ritech, No. SJ 128982, banner flexy."""
    text = """Ritech
Jl. Pungkur 154/107 Bandung 40252
SURAT JALAN
No. SJ 128982
TANGGAL
1-Dec-2026
KEPADA
PT GRIYA PRATAMA
NAMA BARANG
Banner
Qty
1 Pcs
UKURAN
2.8 x 1.8 m
BAHAN
Flexy Frontlite
PO
EDH-261126016
JO
16994 JO/2076-12/190
PPPI : PPK1109
Hormat Kami,
Dedi
Tanda Terima
"""
    d = parse_ocr(text)
    assert d["sj_no"] == "128982", d["sj_no"]
    assert d["sj_date"] == "2026-12-01", d["sj_date"]
    assert d["company"] == "PT GRIYA PRATAMA", d["company"]
    assert d["po_no"] == "EDH-261126016", d["po_no"]
    assert d["items"], "banner row must parse"
    item = d["items"][0]
    assert item["qty"] == 1.0, item
    assert item["unit"] == "Pcs", item
    assert item["size"] == "2.8x1.8m", item
    assert "flexy" in (item["material"] or "").lower(), item


def test_parse_delivery_order():
    """Dokumen contoh 2: Delivery No S1760/GPR/2612, qty 100."""
    text = """Delivery Order
Surat Jalan
PT. Malimur Muda Indonesia
Delivery No.
S1760/GPR/2612
Delivery Date
3 Des 2026
PO No.
EDH-111126013
BILL TO
Griya Pratama, PT
Jl. Terusan Kopo Indah III RT 11 RW 11 Kab. Bandung
SHIP TO
Griya Center
Jl. Soekarno Hatta No. 236 Bandung
Item Description
Stand pop merk /tarik antar cetakan 15 cm
Qty
100
"""
    d = parse_ocr(text)
    assert d["sj_no"] == "S1760/GPR/2612", d["sj_no"]
    assert d["sj_date"] == "2026-12-03", d["sj_date"]
    assert d["po_no"] == "EDH-111126013", d["po_no"]
    assert d["items"], "stand pop row must parse"
    assert d["items"][0]["qty"] == 100.0, d["items"]


def test_completeness():
    good = {"sj_no": "128982", "sj_date": "2026-12-01", "company": "PT GRIYA PRATAMA",
            "items": [{"name": "Banner", "qty": 1}]}
    assert check_completeness(good) == [], check_completeness(good)

    no_no = dict(good, sj_no=None)
    assert "Nomor surat jalan tidak terbaca" in check_completeness(no_no)

    no_items = dict(good, items=[])
    assert "Rincian barang tidak terbaca" in check_completeness(no_items)

    blank_names = dict(good, items=[{"name": "", "qty": 1}])
    assert "Nama barang kosong" in check_completeness(blank_names)

    all_zero = dict(good, items=[{"name": "A", "qty": 0}])
    assert "Jumlah barang tidak terbaca" in check_completeness(all_zero)


def test_orientations():
    """OSD must report the upright angle; 090 = rotate 90 clockwise to fix.

    A landscape surat jalan shot in portrait is the common case on a phone, and
    getting this wrong hands Tesseract a wall of vertical text.
    """
    import extract
    try:
        extract.pytesseract.get_tesseract_version()
    except Exception:
        print("     (dilewati: Tesseract tidak terpasang)")
        return

    from PIL import Image
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "fixtures")
    upright = Image.open(os.path.join(base, "sj_ritech.png")).convert("RGB")
    for turns, size in ((1, (upright.height, upright.width)),
                        (3, (upright.height, upright.width))):
        rotated = upright.rotate(-90 * turns, expand=True, fillcolor=(255, 255, 255))
        assert rotated.size == size
        fixed, _sure = extract._orient(rotated)
        assert fixed.size == upright.size, f"putar {turns*90}: ukuran salah {fixed.size}"
        text = extract.ocr_text(_png_path(fixed))
        assert "128982" in text, f"putar {turns*90}: nomor surat jalan tidak terbaca"


def _png_path(img):
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    img.save(path)
    return path


def test_ocr_fixtures():
    """End-to-end OCR on the three sample documents in tests/fixtures/."""
    import extract
    try:
        extract.pytesseract.get_tesseract_version()
    except Exception:
        print("     (dilewati: Tesseract tidak terpasang)")
        return

    cases = {
        "sj_ritech.png": {
            "sj_no": "128982", "sj_date": "2026-12-01",
            "company": "PT GRIYA PRATAMA", "po_no": "EDH-261126016", "jo_no": "16994",
            "item": ("Banner", 1.0, "Pcs", "2.8x1.8m", "Flexy Frontlite"),
        },
        "sj_delivery.png": {
            "sj_no": "S1760/GPR/2612", "sj_date": "2026-12-03",
            "po_no": "EDH-111126013",
            "item": ("Stand pop merk /tarik antar cetakan 15 cm", 100.0, None, None, None),
        },
        "sj_grafik.png": {
            "sj_no": "200411", "sj_date": "2026-12-05",
            "po_no": "EDH-021226501",
            "item": ("Roll up banner", 3.0, "Pcs", "0.8x2m", "Albatros 440"),
        },
    }
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "fixtures")
    for name, want in cases.items():
        path = os.path.join(base, name)
        assert os.path.isfile(path), f"fixture hilang: {path}"
        doc = extract.parse_ocr(extract.ocr_text(path))
        for field in ("sj_no", "sj_date", "po_no"):
            assert doc[field] == want[field], f"{name}: {field} = {doc[field]!r}, want {want[field]!r}"
        if "company" in want:
            assert doc["company"] == want["company"], f"{name}: company = {doc['company']!r}"
        if "jo_no" in want:
            assert doc["jo_no"] == want["jo_no"], f"{name}: jo_no = {doc['jo_no']!r}"
        assert doc["items"], f"{name}: tidak ada item terbaca"
        got = doc["items"][0]
        name_w, qty_w, unit_w, size_w, mat_w = want["item"]
        assert got["name"] == name_w, f"{name}: name = {got['name']!r}"
        assert got["qty"] == qty_w, f"{name}: qty = {got['qty']!r}"
        assert got["unit"] == unit_w, f"{name}: unit = {got['unit']!r}"
        assert got["size"] == size_w, f"{name}: size = {got['size']!r}"
        assert got["material"] == mat_w, f"{name}: material = {got['material']!r}"


def test_auth():
    h = auth.hash_password("rahasia123")
    assert h.startswith("pbkdf2$200000$")
    assert auth.verify_password("rahasia123", h)
    assert not auth.verify_password("salah", h)
    assert not auth.verify_password("rahasia123", "garbage")

    tok = auth.make_session(7)
    assert auth.read_session(tok) == 7
    assert auth.read_session(tok + "x") is None
    assert auth.read_session("") is None

    assert auth.verify_password("x", auth.hash_password("x"))


def test_vision_helpers():
    """ISO dates and SJ-number tidying — both broke the first vision run."""
    import extract
    # 2026-12-01 once parsed as dd-mm-yyyy and came out 2001-12-26.
    for raw in ("2026-12-01", "2026/12/01"):
        assert _norm_date(raw) == "2026-12-01", (raw, _norm_date(raw))
    # 'SJ' is a prefix on the printed DO form ('SJ760/GPR/2612'), a label on
    # 'No. SJ 128982', and must never eat a letter off a compound code.
    assert extract._tidy_sj_no("S1760/GPR/2612") == "S1760/GPR/2612"
    assert extract._tidy_sj_no("SJ760/GPR/2612") == "SJ760/GPR/2612"
    assert extract._tidy_sj_no("SJ128982") == "128982"
    assert extract._tidy_sj_no("No. SJ 128982") == "128982"
    assert extract._tidy_sj_no("128982") == "128982"
    # Prose / fenced replies still yield the object.
    assert extract._json_from_text('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract._json_from_text('Ini hasilnya: {"a": 2} semoga membantu') == {"a": 2}


def main():
    tests = [test_dates, test_qty, test_unit, test_parse_ritech,
             test_parse_delivery_order, test_completeness, test_orientations,
             test_ocr_fixtures, test_vision_helpers, test_auth,
             test_vision_transport_and_rotation]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


def test_vision_transport_and_rotation():
    """OSD degrees -> rotation direction, and chat-vs-messages model routing.

    Both were wrong in a way unit tests could not see: the rotation was 180
    degrees out (a correct upright scored 2/2, the old render scored 0/2), and
    knri/* models only answer /v1/chat/completions.
    """
    import os
    import extract
    for deg, want in ((270, 90), (90, 270), (180, 180), (0, 0)):
        assert extract._osd_rotation(deg) == want, (deg, extract._osd_rotation(deg))
    saved = os.environ.get('VISION_MODEL'), os.environ.get('VISION_TRANSPORT')
    try:
        os.environ.pop('VISION_TRANSPORT', None)
        for model, want in (("knri/gpt-6-luna", 'chat'), ('kenari-ds', 'messages')):
            os.environ['VISION_MODEL'] = model
            assert extract._vision_transport() == want, model
        os.environ['VISION_MODEL'] = 'knri/x'
        os.environ['VISION_TRANSPORT'] = 'messages'
        assert extract._vision_transport() == 'messages'
    finally:
        for k, v in zip(('VISION_MODEL', 'VISION_TRANSPORT'), saved):
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v



if __name__ == "__main__":
    sys.exit(main())
