"""Surat jalan extraction: Tesseract OCR first, Claude vision as fallback.

Output shape (all extractors return this):
  {sj_no, sj_date, company, ship_to, po_no, jo_no,
   items: [{name, qty, unit, size, material}], source, warnings}

No money fields: surat jalan carries quantities, not prices.
"""
import base64
import json
import os
import re
from datetime import date

try:
    import pytesseract
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover - optional at import time
    pytesseract = None
    Image = None

TESSERACT_MIN_CHARS = 40


def _find_tesseract() -> str | None:
    """Locate the Tesseract binary.

    The Windows installer does not add itself to PATH, so a bare
    `tesseract --version` failing says nothing about whether it is installed.
    Order: TESSERACT_CMD env var, PATH, then the usual install locations.
    """
    cmd = os.getenv("TESSERACT_CMD")
    if cmd and os.path.isfile(cmd):
        return cmd
    from shutil import which
    found = which("tesseract")
    if found:
        return found
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
        "/opt/homebrew/bin/tesseract",
    ]
    return next((c for c in candidates if os.path.isfile(c)), None)


if pytesseract is not None:
    _tess = _find_tesseract()
    if _tess:
        pytesseract.pytesseract.tesseract_cmd = _tess


# ---------------------------------------------------------------- helpers
def _clean(text) -> str | None:
    """Collapse whitespace, drop empties."""
    if text is None:
        return None
    t = " ".join(str(text).split())
    return t or None


def _norm_date(text: str) -> str | None:
    """'1-Dec-2026' / '3 Des 2026' / '18/08/2026' -> ISO yyyy-mm-dd."""
    if not text:
        return None
    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6,
        "jul": 7, "agu": 8, "aug": 8, "sep": 9, "okt": 10, "oct": 10,
        "nov": 11, "des": 12, "dec": 12,
    }
    t = text.strip().lower().replace(".", "")
    m = re.search(r"(\d{1,2})[/\- ](\d{1,2})[/\- ](\d{2,4})", t)
    if m:
        d, mo, y = (int(g) for g in m.groups())
        y = y + 2000 if y < 100 else y
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            pass
    # 1-dec-2026 / 3 des 2026 / 18 agustus 2026
    m = re.search(r"(\d{1,2})[\s\-]+([a-z]{3,})[\s\-,]+(\d{4})", t)
    if m and m.group(2)[:3] in months:
        try:
            return date(int(m.group(3)), months[m.group(2)[:3]], int(m.group(1))).isoformat()
        except ValueError:
            pass
    m = re.search(r"([a-z]{3,})\s+(\d{1,2})[\s,]+(\d{4})", t)
    if m and m.group(1)[:3] in months:
        try:
            return date(int(m.group(3)), months[m.group(1)[:3]], int(m.group(2))).isoformat()
        except ValueError:
            pass
    return None


def _norm_qty(text) -> float:
    """'100' / '1,5' / '1.5' -> float. Unreadable -> 1."""
    if text is None:
        return 1.0
    t = re.sub(r"[^\d,.]", "", str(text))
    if not t:
        return 1.0
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t) or 1.0
    except ValueError:
        return 1.0


def _norm_unit(text) -> str | None:
    """Normalise the common unit spellings found on surat jalan."""
    t = _clean(text)
    if not t:
        return None
    low = t.lower().rstrip(".")
    for canon, spellings in {
        "Pcs": ("pcs", "pc", "piece", "buah", "bush"),
        "Unit": ("unit", "set"),
        "Rim": ("rim",),
        "Box": ("box", "dus", "kotak"),
        "Roll": ("roll", "rol"),
        "Lembar": ("lembar", "lbr", "sheet"),
        "Meter": ("meter", "mtr", "m"),
    }.items():
        if low in spellings:
            return canon
    return t


def check_completeness(doc: dict) -> list[str]:
    """Return human-readable gaps. Empty = a reviewer should accept it."""
    problems = []
    if not doc.get("sj_no"):
        problems.append("Nomor surat jalan tidak terbaca")
    if not doc.get("sj_date"):
        problems.append("Tanggal tidak terbaca")
    if not doc.get("company"):
        problems.append("Nama perusahaan tujuan tidak terbaca")
    items = doc.get("items") or []
    if not items:
        problems.append("Rincian barang tidak terbaca")
    elif all(not (it.get("name") or "").strip() for it in items):
        problems.append("Nama barang kosong")
    if items and not any(it.get("qty") for it in items):
        problems.append("Jumlah barang tidak terbaca")
    return problems


# ---------------------------------------------------------------- OCR path
def _read_image(path: str):
    if Image is None:
        return None
    img = Image.open(path)
    img = ImageOps.exif_transpose(img) if hasattr(ImageOps, "exif_transpose") else img
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def _pdf_first_page(path: str):
    """Render page 1 of a PDF to a PIL image.

    Tesseract cannot read a PDF, and most surat jalan PDFs are a scanned image
    wrapped in a PDF container (no text layer), so rendering is the only route.
    Returns None when pypdfium2 is missing or the file is unreadable.
    """
    try:
        import pypdfium2
    except ImportError:
        return None
    try:
        page = pypdfium2.PdfDocument(path)[0]
        return page.render(scale=3).to_pil().convert("RGB")
    except Exception:
        return None


def _orient(img):
    """Rotate a sideways photo upright.

    A landscape surat jalan photographed in portrait comes out with all its text
    running vertically, which OCR reads as pure noise. Tesseract's OSD names the
    upright orientation directly ("Orientation in degrees: 270" = rotate 90 cw).
    Its "Rotate:" field is the one that cannot be trusted, so read the degrees.

    Returns (image, confident). A low-confidence answer is still applied — it is
    right more often than not — but the caller then also tries the other
    rotations rather than trusting it blindly.
    """
    try:
        probe = ImageOps.grayscale(img)
        if probe.width > 1200:
            probe = probe.resize((1200, int(1200 * probe.height / probe.width)), Image.LANCZOS)
        osd = pytesseract.image_to_osd(probe)
        degrees = int(re.search(r"Orientation in degrees:\s*(\d+)", osd).group(1))
        conf = float(re.search(r"Orientation confidence:\s*([\d.]+)", osd).group(1))
    except Exception:
        return img, False
    if degrees not in (90, 180, 270):
        return img, True                    # already upright, and OSD agrees
    return img.rotate(-(360 - degrees) % 360, expand=True,
                      fillcolor=(255, 255, 255)), conf >= 0.40


def _orientations(img):
    """Upright first, then the rest only when orientation was not sure."""
    oriented, sure = _orient(img)
    yield oriented
    if sure:
        return
    for deg in (90, 180, 270):
        yield img.rotate(-deg, expand=True, fillcolor=(255, 255, 255))


def _variants(img):
    """Preprocessed candidates for one photo.

    A phone photo of a blue-lined form defeats any single fixed threshold: the
    paper is skewed, half of it sits in shadow, and the ruling lines compete with
    the print. So hand Tesseract several renders and keep whichever reads most.
    """
    from PIL import ImageFilter

    big = img.resize((img.width * 2, img.height * 2), Image.LANCZOS) \
        if img.width < 2000 else img
    gray = ImageOps.grayscale(big)

    yield {"img": gray, "raw": True}              # plain, cheapest
    yield {"img": ImageOps.autocontrast(gray).filter(
        ImageFilter.UnsharpMask(radius=2, percent=180, threshold=2)), "raw": False}

    try:
        import numpy as np
        a = np.asarray(gray, dtype=np.float32)
        # Flatten uneven lighting: subtract a blurred copy of itself, then
        # re-centre. This is what turns a shadowed photo into legible print.
        bg = np.asarray(gray.filter(ImageFilter.GaussianBlur(25)), dtype=np.float32)
        yield {"img": Image.fromarray(np.clip(a - bg + 200, 0, 255).astype("uint8")),
               "raw": False}
    except ImportError:
        pass


def _score(text: str) -> int:
    """How much of a surat jalan actually came through."""
    if not text:
        return 0
    alnum = sum(c.isalnum() for c in text)
    hits = sum(1 for rx in ANCHORS.values() if re.search(rx, text, re.IGNORECASE))
    return alnum + hits * 40


def _pdf_text_layer(path: str) -> str:
    """Born-digital PDFs already carry text; reading it beats OCR of a render."""
    try:
        import pypdfium2
    except ImportError:
        return ""
    try:
        page = pypdfium2.PdfDocument(path)[0]
        return page.get_textpage().get_text_range() or ""
    except Exception:
        return ""


def ocr_text(path: str) -> str:
    if pytesseract is None:
        return ""
    try:
        if path.lower().endswith(".pdf"):
            img = _pdf_first_page(path)
            text = _pdf_text_layer(path)
            if text and len(text.strip()) >= TESSERACT_MIN_CHARS:
                return text
        else:
            img = _read_image(path)
        if img is None:
            return ""
        # Upscale small photos: Tesseract needs height >= ~1000px for 300dpi-ish text.
        if img.height < 1000:
            scale = 1000 / img.height
            img = img.resize((int(img.width * scale), 1000), Image.LANCZOS)
        best, best_score = "", -1
        for cand in _orientations(img):
            for variant in _variants(cand):
                # psm 6 on the plain grayscale occasionally explodes to ~13 s;
                # the preprocessed renders are consistently under a second and
                # read better anyway, so the sparse-text pass is saved for them.
                passes = ("--psm 6",) if variant["raw"] else ("--psm 6", "--psm 11")
                for psm in passes:
                    text = pytesseract.image_to_string(variant["img"], lang="eng", config=psm)
                    score = _score(text)
                    if score > best_score:
                        best, best_score = text, score
                    if best_score >= 600:
                        return best
        return best
    except Exception:
        # No tesseract binary, unreadable PDF, corrupt image — let vision try.
        return ""


ANCHORS = {
    # "No. SJ 128982", "SJ No: 128982", "Delivery No S1760/GPR/2612",
    # "Surat Jalan No. 128982"
    "sj_no": r"(?:no\.?\s*(?:sj|surat\s*jalan)|sj\s*(?:no|number|#)?|"
             r"delivery\s*(?:no|number|order\s*no|#)|surat\s*jalan\s*no)"
             r"\s*[:.#]?\s*([A-Z0-9][A-Z0-9/\-\.]{2,})",
    "sj_date": r"(?:tanggal|date|tgl)\s*[:.]?\s*([0-9A-Za-z][0-9A-Za-z /\-,\.]{5,20})",
    "po_no": r"(?:p\.?\s*o\.?\s*(?:no\.?|number|#)?|purchase\s*order)\s*[:.#]?\s*"
             r"([A-Z0-9][A-Z0-9/\-\.]{3,})",
    "jo_no": r"(?:j\.?\s*o\.?\s*(?:no\.?|number|#)?|job\s*order)\s*[:.#]?\s*"
             r"([A-Z0-9][A-Z0-9/\-\.]{3,})",
    "company": r"(?:kepada|bill\s*to|ditagihkan\s*kepada|kepada\s*yth)\s*[:.]?\s*"
               r"(.{3,60})",
    "ship_to": r"(?:ship\s*to|kirim\s*ke|alamat|dikirim\s*ke)\s*[:.]?\s*(.{3,80})",
}

# Lines that are document furniture, never goods.
NOISE_RE = re.compile(
    r"\b(?:jl\.?|jalan|rt|rw|kab\.?|kec\.?|kel\.?|kota|telp|fax|npwp|"
    r"hormat\s*kami|tanda\s*terima|tanda\s*tangan|pengirim|penerima|"
    r"no\.?\s*(?:po|jo|ref)|pppi|page|halaman|printed)\b",
    re.IGNORECASE,
)
# A line that is only a quantity, optionally with a unit: "100", "1 Pcs", "2 Rim".
# Capped at 4 digits: longer runs are document numbers (JO 16994, SJ 128982), and
# a bare unit-less number that long would swallow the PO/JO rows below the table.
QTY_LINE_RE = re.compile(
    r"^(?P<qty>\d{1,4}(?:[.,]\d{1,3})?)\s*"
    r"(?P<unit>pcs|pc|unit|set|rim|box|dus|roll|rol|lembar|lbr|sheet|meter|mtr)?\.?$",
    re.IGNORECASE,
)
SIZE_RE = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*[x×]+\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*(cm|mm|m)?",
                     re.IGNORECASE)
MATERIALS = ("flexy", "frontlite", "vinyl", "stiker", "albatros", "luster",
             "glossy", "doff", "backlite", "sintetik")


# Column headers and section labels: never a goods name.
LABEL_RE = re.compile(
    r"^(?:nama\s*barang|item\s*description|description|deskripsi|keterangan|"
    r"qty|qty\.?|quantity|jumlah|satuan|unit|ukuran|size|bahan|material|"
    r"tanda\s*terima|hormat\s*kami|harga|no\.?)\s*[:.]?$",
    re.IGNORECASE,
)
# Document codes (PO/JO/SJ/EDH-…). Never a goods name, never a table row.
CODE_RE = re.compile(r"^[A-Z]{2,}[-/][A-Z0-9][A-Z0-9/-]{2,}$|^\d{5,}$|^[A-Z]+\d{4,}$",
                     re.IGNORECASE)
# Anything below these means the goods table has ended.
STOP_RE = re.compile(
    r"^(?:po|jo|pppi|ref|no\.?\s*(?:po|jo)|hormat\s*kami|tanda\s*terima|"
    r"pengirim|penerima|tanda\s*tangan|catatan|keterangan\s*lain)\b",
    re.IGNORECASE,
)


def _is_description(line: str) -> bool:
    """A goods name: letters, no quantity line, not a header or document furniture."""
    if (QTY_LINE_RE.match(line) or LABEL_RE.match(line) or NOISE_RE.search(line)
            or CODE_RE.match(line)):
        return False
    if not re.search(r"[A-Za-z]{3,}", line):
        return False
    return 3 <= len(line) <= 70


def _item_from(desc: str, qty: float, unit: str | None, extra: str) -> dict:
    haystack = f"{desc} {extra}"
    size_m = SIZE_RE.search(haystack)
    size = None
    if size_m:
        size = f"{size_m.group(1)}x{size_m.group(2)}{size_m.group(3) or ''}".replace(" ", "")
    material = None
    low = haystack.lower()
    for mat in MATERIALS:
        if mat in low:
            tail = haystack[low.index(mat):]
            # Drop the qty/unit that trails the material cell ("Flexy Frontlite 1 Pcs").
            tail = re.split(r"\s+\d{1,4}(?:[.,]\d+)?\s*(?:pcs|pc|unit|set|rim|box|dus|roll|rol|lembar|lbr|sheet)?\.?\s*$",
                            tail, flags=re.IGNORECASE)[0]
            material = _clean(tail)[:40]
            break
    return {"name": _clean(desc), "qty": qty, "unit": unit,
            "size": size, "material": material}


def _trailing_context(lines: list[str], start: int) -> str:
    """Size/material often sit *below* the qty cell. Read until the table ends."""
    extra = []
    want_value_for = None  # 'BAHAN' / 'MATERIAL' label: take the line after it
    for ln in lines[start:start + 8]:
        if STOP_RE.match(ln):
            break
        if LABEL_RE.match(ln):
            low = ln.strip().rstrip(":").lower()
            want_value_for = low if low in ("bahan", "material", "ukuran", "size") else None
            continue
        if want_value_for:
            extra.append(ln)
            want_value_for = None
            continue
        if QTY_LINE_RE.match(ln) or _is_description(ln):
            break
        extra.append(ln)
    return " ".join(extra)


def _followed_by_qty_line(lines: list[str], i: int) -> bool:
    """A table row: the goods name sits above its own Qty label + value."""
    for ln in lines[i + 1:i + 4]:
        if LABEL_RE.match(ln):
            if ln.strip().rstrip(":").lower().startswith(("qty", "jumlah")):
                return True
            continue
        if QTY_LINE_RE.match(ln):
            return True
    return False


def _parse_item_lines(lines: list[str]) -> list[dict]:
    """Surat jalan print as a table, so name and qty usually sit on separate lines.

    Walk the page keeping the most recent description; a bare quantity line closes
    that pair. Size/material cells often follow the quantity, so they are read
    below it as well. Single-line rows ("Banner 1 Pcs") are also accepted.
    """
    items = []
    pending: list[str] = []
    for i, ln in enumerate(lines):
        qty_m = QTY_LINE_RE.match(ln)
        if qty_m:
            if pending:
                extra = " ".join([_trailing_context(lines, i + 1), ln])
                items.append(_item_from(pending[-1], _norm_qty(qty_m.group("qty")),
                                        _norm_unit(qty_m.group("unit")), extra))
                pending = []
            continue
        if _is_description(ln):
            pending = [ln]  # the nearest description only
            continue
        # Single-line row: "Banner 1 Pcs 2.8 x 1.8 m", but not a table cell that
        # merely contains a dimension ("... cetakan 15 cm") above its own Qty row.
        inline = re.match(r"^(?P<name>[A-Za-z][A-Za-z0-9 &/\-\.]{2,60}?)\s+"
                          r"(?P<qty>\d{1,5}(?:[.,]\d{1,3})?)\s*"
                          r"(?P<unit>pcs|pc|unit|set|rim|box|dus|roll|rol|lembar|lbr|sheet)\b"
                          r"(?P<rest>.*)$", ln, re.IGNORECASE)
        if inline and not _followed_by_qty_line(lines, i):
            items.append(_item_from(inline.group("name"),
                                    _norm_qty(inline.group("qty")),
                                    _norm_unit(inline.group("unit")), ln))
            pending = []
    return items


LABEL_ONLY = {
    "sj_no": r"^(?:no\.?\s*(?:sj|surat\s*jalan|delivery)|sj\s*no\.?|"
              r"delivery\s*(?:no|number)\.?|surat\s*jalan\s*no\.?)\s*[:.]?$",
    "sj_date": r"^(?:tanggal|date|tgl|delivery\s*date)\s*[:.]?$",
    "po_no": r"^(?:p\.?\s*o\.?(?:\s*(?:no|number))?\.?|purchase\s*order)\s*[:.]?$",
    "jo_no": r"^(?:j\.?\s*o\.?(?:\s*(?:no|number))?\.?|job\s*order)\s*[:.]?$",
    # OCR turns "Bill To" into "BIlTa" often enough to allow a loose tail.
    "company": r"^(?:kepada|bil+ta\b|bil+l\s*to|ditagihkan\s*kepada|kepada\s*yth)"
               r"\s*[:.]?$",
    "ship_to": r"^(?:ship\s*to|kirim\s*ke|dikirim\s*ke)\s*[:.]?$",
}
# OCR mangles document prefixes: "$1760" / "S1760", and on noisy photos the S
# itself reads as 3 or 5. Only fixed at the start, where the code begins.
OCR_FIXUPS = ((r"^[\$5](?=[0-9A-Z])", "S"), (r"^3(?=\d{3,}/)", "S"))


def _looks_like_label(value: str) -> bool:
    """True when the anchor captured a label word instead of a value.

    Values on a surat jalan carry a digit; labels never do.
    """
    v = value.strip().strip(":.")
    if not v:
        return True
    if re.search(r"\d", v):
        return False
    return len(v) <= 14


def _value_below_label(text: str, key: str) -> str | None:
    """Many surat jalan put the label on its own line and the value underneath.

    Every occurrence is tried, not just the first: a scan may print the label once
    as a column header and again beside the cell that holds the value.
    """
    label_re = re.compile(LABEL_ONLY[key], re.I | re.M)
    for m in label_re.finditer(text):
        found = _scan_after_label(text[m.end():], key, label_re)
        if found:
            return found
    return None


def _scan_after_label(rest: str, key: str, label_re) -> str | None:
    for nxt in rest.splitlines()[:12]:
        nxt = nxt.strip()
        if not nxt or label_re.match(nxt):
            continue
        # Blocked-out table rules OCR as runs of punctuation; skip those rows
        # rather than treating them as the value.
        if sum(c.isalnum() for c in nxt) < 3:
            continue
        # A decoded line may still carry the neighbouring label as a fragment
        # ("BilTo . Griya Pratama,"); strip it before giving up on the line.
        nxt = re.sub(r"^[A-Za-z][A-Za-z ]{0,20}\s*\.\s*(?=\S)", "", nxt)
        for pat, repl in OCR_FIXUPS:
            nxt = re.sub(pat, repl, nxt)
        if key == "sj_date":
            found = _norm_date(nxt)
            if found:
                return found
            continue          # the value may sit a line or two further down
        if key == "sj_no":
            code = _find_code(nxt)
            if code:
                return code
            continue
        if key == "po_no":
            code = _find_code(nxt, prefixes=("EDH", "PO"))
            if code:
                return code
            continue
        if CODE_RE.match(nxt) or re.search(r"[A-Za-z]", nxt):
            return _clean(nxt)
    return None


CODE_TOKEN = re.compile(r"\b[A-Z]{0,3}\d{3,}[A-Z]*(?:[/\-][A-Z0-9]{2,})*\b", re.I)


def _find_code(line: str, prefixes: tuple[str, ...] = ()) -> str | None:
    """Pull a document number out of a line of OCR soup.

    Label and value often share a line ("Delivery No SJ760/GPR/2612") or the line
    carries neighbouring cells, so take the token, not the whole line.
    """
    for pat, repl in OCR_FIXUPS:
        line = re.sub(pat, repl, line)
    for tok in CODE_TOKEN.findall(line):
        tok = tok.strip()
        # Short pure numbers are quantities; a code needs a prefix or a slash.
        if len(tok) < 5 and not re.search(r"[/\-]", tok):
            continue
        if prefixes and not tok.upper().startswith(prefixes):
            continue
        return tok
    return None


def parse_ocr(text: str) -> dict:
    """Best-effort field extraction from OCR text. Missing fields stay None."""
    doc = {"sj_no": None, "sj_date": None, "company": None, "ship_to": None,
           "po_no": None, "jo_no": None, "items": []}
    for key in ("sj_no", "sj_date", "po_no", "jo_no", "company", "ship_to"):
        m = re.search(ANCHORS[key], text, re.IGNORECASE | re.MULTILINE)
        raw = m.group(1) if m else None
        # The anchor happily returns the next label word ("Delivery No ... No"),
        # which is not a value. Anything label-shaped is thrown away and the
        # below-label search gets the chance instead.
        if raw and _looks_like_label(raw):
            raw = None
        if not raw:
            doc[key] = _value_below_label(text, key)
            continue
        doc[key] = _norm_date(raw) if key == "sj_date" else _clean(raw)

    # Inline label + value ("BilTa . Griya Pratama," / "Ship To: Griya Center")
    # before the looser fallbacks: the anchor wants the label alone and so misses
    # these entirely.
    if not doc["company"]:
        m = re.search(r"(?:kepada|bil+ta|bil+l\s*to)\s*[:.]\s*(.+)$", text, re.I | re.M)
        if m and len(_clean(m.group(1)) or "") > 2:
            doc["company"] = _clean(m.group(1))
    if not doc["company"]:
        m = re.search(r"^(?:kepada|bill\s*to)\s*$", text, re.I | re.M)
        if m:
            after = text[m.end():].strip().splitlines()
            if after:
                doc["company"] = _clean(after[0])
    # Fallback: a line that is mostly uppercase and ends in PT/CV/UD.
    if not doc["company"]:
        for ln in text.splitlines()[:25]:
            if re.search(r"\b(?:PT|CV|UD)\b", ln) and len(ln) < 60:
                doc["company"] = _clean(ln)
                break

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    doc["items"] = _parse_item_lines(lines)
    return doc


def extract_ocr(path: str) -> dict:
    text = ocr_text(path)
    doc = parse_ocr(text)
    doc["source"] = "ocr"
    doc["warnings"] = []
    if len(text.strip()) < TESSERACT_MIN_CHARS:
        doc["warnings"].append("Teks OCR terlalu sedikit")
    doc["raw_text"] = text[:4000]
    return doc


# ---------------------------------------------------------------- vision path
VISION_SYSTEM = (
    "Kamu membaca foto surat jalan / delivery order Indonesia. "
    "Ekstrak data persis seperti tertulis. Jangan mengarang; kalau tidak terbaca, "
    "isi null. Dokumen ini tidak memuat harga, jadi jangan menebak nominal."
)

VISION_SCHEMA = {
    "type": "object",
    "properties": {
        "sj_no": {"type": ["string", "null"],
                  "description": "Nomor surat jalan / delivery no, mis. 128982 atau S1760/GPR/2612"},
        "sj_date": {"type": ["string", "null"], "description": "yyyy-mm-dd"},
        "company": {"type": ["string", "null"],
                    "description": "Perusahaan tujuan (Kepada / Bill To)"},
        "ship_to": {"type": ["string", "null"],
                    "description": "Alamat pengiriman (Ship To / Kepada), termasuk kota"},
        "po_no": {"type": ["string", "null"], "description": "Nomor PO, mis. EDH-261126016"},
        "jo_no": {"type": ["string", "null"], "description": "Nomor JO, mis. 16994"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "qty": {"type": "number"},
                    "unit": {"type": ["string", "null"], "description": "Pcs, Unit, Rim…"},
                    "size": {"type": ["string", "null"], "description": "mis. 2.8x1.8m"},
                    "material": {"type": ["string", "null"], "description": "mis. Flexy Frontlite"},
                },
                "required": ["name", "qty", "unit", "size", "material"],
                "additionalProperties": False,
            },
        },
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
    "required": ["sj_no", "sj_date", "company", "ship_to", "po_no", "jo_no",
                 "items", "confidence"],
    "additionalProperties": False,
}


def _vision_block(path: str) -> dict:
    """Downscaled image block, or the PDF itself.

    A 12MP phone photo base64-encodes to ~4 MB and takes seconds to upload while
    adding nothing: the model reads 1600px as well as 4000px. Resizing keeps the
    call fast and cheap.
    """
    if path.lower().endswith(".pdf"):
        return {"type": "document", "source": {
            "type": "base64", "media_type": "application/pdf",
            "data": base64.b64encode(open(path, "rb").read()).decode()}}
    img = _read_image(path)
    if img is None:
        raise ValueError("gambar tidak terbaca")
    img = img.rotate(0)  # no-op; keeps PIL from lazily deferring the load
    if max(img.size) > 1600:
        scale = 1600 / max(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return {"type": "image", "source": {
        "type": "base64", "media_type": "image/jpeg",
        "data": base64.b64encode(buf.getvalue()).decode()}}


def extract_vision(path: str) -> dict | None:
    """Call Claude vision. Returns None if not configured or the call fails."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    try:
        from anthropic import Anthropic
    except ImportError:
        return None

    kwargs = {}
    base_url = os.getenv("ANTHROPIC_BASE_URL")
    if base_url:
        kwargs["base_url"] = base_url

    try:
        block = _vision_block(path)
        client = Anthropic(api_key=api_key, **kwargs)
        resp = client.messages.create(
            model=os.getenv("VISION_MODEL", "claude-opus-5-5"),
            max_tokens=4096,
            system=VISION_SYSTEM,
            output_config={"format": {"type": "json_schema", "schema": VISION_SCHEMA}},
            messages=[{"role": "user", "content": [
                block,
                {"type": "text", "text": "Ekstrak surat jalan ini."},
            ]}],
        )
        text = next((b.text for b in resp.content if b.type == "text"), "")
        data = json.loads(text)
    except Exception:  # network/shape/schema — caller falls back to OCR/manual
        return None

    doc = {k: _clean(data.get(k)) for k in
           ("sj_no", "sj_date", "company", "ship_to", "po_no", "jo_no")}
    doc["sj_date"] = _norm_date(doc["sj_date"]) if doc["sj_date"] else None
    doc["items"] = [
        {"name": _clean(it.get("name")) or "", "qty": _norm_qty(it.get("qty")),
         "unit": _norm_unit(it.get("unit")), "size": _clean(it.get("size")),
         "material": _clean(it.get("material"))}
        for it in data.get("items") or []
    ]
    doc["source"] = "vision"
    doc["warnings"] = []
    if data.get("confidence") != "high":
        doc["warnings"].append(f"Keyakinan model: {data.get('confidence')}")
    doc["raw_text"] = ""
    return doc


def extract(path: str) -> dict:
    """OCR first; fall back to vision when OCR is thin or incomplete."""
    doc = extract_ocr(path)
    gaps = check_completeness(doc)
    thin = len(doc.get("raw_text", "").strip()) < TESSERACT_MIN_CHARS

    if thin or gaps:
        alt = extract_vision(path)
        if alt is not None:
            alt_gaps = check_completeness(alt)
            # Take vision result if it fills more of the gaps.
            if len(alt_gaps) < len(gaps):
                return alt

    doc["warnings"] = gaps + doc.get("warnings", [])
    return doc
