import io
import re
import zipfile

import pandas as pd
from bs4 import BeautifulSoup

SUPPORTED_EXTENSIONS = {".xls", ".xlsx", ".csv"}


def _get_engine(file_path_or_buffer):
    name = getattr(file_path_or_buffer, "name", None) or str(file_path_or_buffer)
    name = name.lower()
    if name.endswith(".xls"):
        return "xlrd"
    elif name.endswith(".xlsx"):
        return "openpyxl"
    return None


def _get_extension(file_path_or_buffer):
    name = getattr(file_path_or_buffer, "name", None) or str(file_path_or_buffer)
    return "." + name.lower().rsplit(".", 1)[-1] if "." in name else ""


def _is_html_disguised_as_excel(file_path_or_buffer):
    """Some POS/ERP tools export HTML tables with a .xls extension."""
    pos = file_path_or_buffer.tell() if hasattr(file_path_or_buffer, "tell") else None
    try:
        head = file_path_or_buffer.read(512)
    except Exception:
        return False
    finally:
        if pos is not None:
            file_path_or_buffer.seek(pos)
    if isinstance(head, bytes):
        head = head.decode("utf-8", errors="ignore")
    return "<table" in head.lower() or "<html" in head.lower()


def _validate_reconstruction(rows, expected_min_rows=1):
    """
    Sanity-checks a malformed-HTML row reconstruction. Can't guarantee
    correctness, but catches the known failure signature: a chunk of
    rows coming out with wildly inconsistent cell counts, which is what
    a misaligned row-boundary looks like once it cascades through data.
    """
    if len(rows) < expected_min_rows:
        return False, f"only {len(rows)} rows recovered - reconstruction likely failed"

    lengths = [len(r) for r in rows]
    most_common_length = max(set(lengths), key=lengths.count)
    inconsistent = sum(1 for l in lengths if l != most_common_length)

    if inconsistent > 0.1 * len(rows):
        return False, (
            f"{inconsistent}/{len(rows)} rows have inconsistent cell counts - "
            f"row-boundary detection likely misaligned somewhere"
        )

    return True, None


def _parse_malformed_html_table(file_path_or_buffer):
    if hasattr(file_path_or_buffer, "read"):
        content = file_path_or_buffer.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")
    else:
        with open(file_path_or_buffer, "r", errors="ignore") as fh:
            content = fh.read()

    soup = BeautifulSoup(content, "lxml")
    headers = [th.get_text(strip=True) for th in soup.find_all("th")]
    cells = [td.get_text(strip=True) for td in soup.find_all("td")]

    start = None
    for marker in ("0", "1"):
        if marker in cells:
            start = cells.index(marker)
            break
    if start is None:
        start = 0

    initial_expected = int(cells[start]) if start < len(cells) and cells[start].isdigit() else 1

    rows, current, expected = [], [], initial_expected
    for tok in cells[start:]:
        if tok == str(expected) and (not current or len(current) >= 5):
            if current:
                rows.append(current)
            current, expected = [tok], expected + 1
        else:
            current.append(tok)
    if current:
        rows.append(current)

    n_cols = len(headers)
    rows = [
        r[:n_cols] + [None] * (n_cols - len(r)) if len(r) < n_cols else r[:n_cols]
        for r in rows
    ]

    is_valid, reason = _validate_reconstruction(rows)
    if not is_valid:
        raise ValueError(f"Malformed HTML table reconstruction failed validation: {reason}")

    df = pd.DataFrame(rows, columns=headers)

    for col in df.columns:
        converted = pd.to_numeric(df[col].replace("", None), errors="coerce")
        non_blank = df[col].replace("", None).notna().sum()
        if non_blank > 0 and converted.notna().sum() >= 0.5 * non_blank:
            df[col] = converted

    return df


def _clean_numeric_columns(df):
    """
    POS exports often format numbers as '1,900.00' or '₹1,900' - strips
    currency symbols and thousands separators, then converts columns
    that are mostly numeric back to real floats instead of text.
    """
    currency_pattern = re.compile(r'[₹$,]|Rs\.?\s*')
    for col in df.columns:
        series = df[col].astype(str)
        cleaned = series.str.replace(currency_pattern, '', regex=True).str.strip()
        cleaned = cleaned.replace({'': None, 'nan': None, '-': None, 'None': None})
        converted = pd.to_numeric(cleaned, errors='coerce')
        non_blank = df[col].notna().sum()
        if non_blank > 0 and converted.notna().sum() >= 0.5 * non_blank:
            df[col] = converted
    return df


def _sanitize_xlsx_styles(raw_bytes):
    """
    Some POS/ERP exports write invalid color values (not proper aRGB hex)
    into xl/styles.xml, which openpyxl rejects outright. This rewrites
    those bad values to a safe default so the file becomes readable -
    we don't care about preserving formatting, only the data.
    """
    src = io.BytesIO(raw_bytes)
    out = io.BytesIO()

    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(out, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/styles.xml":
                text = data.decode("utf-8", errors="ignore")
                text = re.sub(
                    r'rgb="(?!(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")[^"]*"',
                    'rgb="FF000000"',
                    text,
                )
                data = text.encode("utf-8")
            zout.writestr(item, data)

    out.seek(0)
    return out


def _read_with_fallback(file_path_or_buffer, header):
    engine = _get_engine(file_path_or_buffer)
    try:
        if hasattr(file_path_or_buffer, "seek"):
            file_path_or_buffer.seek(0)
        return pd.read_excel(file_path_or_buffer, engine=engine, header=header)
    except Exception as first_err:
        if engine == "openpyxl":
            try:
                if hasattr(file_path_or_buffer, "seek"):
                    file_path_or_buffer.seek(0)
                if hasattr(file_path_or_buffer, "read"):
                    raw_bytes = file_path_or_buffer.read()
                else:
                    with open(file_path_or_buffer, "rb") as fh:
                        raw_bytes = fh.read()
                fixed_buf = _sanitize_xlsx_styles(raw_bytes)
                return pd.read_excel(fixed_buf, engine="openpyxl", header=header)
            except Exception as sanitize_err:
                raise Exception(
                    f"openpyxl failed: {first_err} | sanitize fallback also failed: {sanitize_err}"
                )
        raise


def parse_excel(file_path_or_buffer):
    ext = _get_extension(file_path_or_buffer)

    if ext not in SUPPORTED_EXTENSIONS:
        return None, (
            f"Unsupported file type '{ext or 'unknown'}'. "
            f"This tool only accepts .xls, .xlsx, or .csv files."
        )

    try:
        if ext == ".csv":
            if hasattr(file_path_or_buffer, "seek"):
                file_path_or_buffer.seek(0)
            return pd.read_csv(file_path_or_buffer), None

        if hasattr(file_path_or_buffer, "read") and _is_html_disguised_as_excel(file_path_or_buffer):
            file_path_or_buffer.seek(0)
            tables = pd.read_html(file_path_or_buffer)
            df = tables[0]
            if len(df) == 0:
                file_path_or_buffer.seek(0)
                df = _parse_malformed_html_table(file_path_or_buffer)
            return _clean_numeric_columns(df), None

        return _read_with_fallback(file_path_or_buffer, header=0), None
    except Exception as e:
        return None, str(e)


def parse_excel_raw(file_path_or_buffer):
    ext = _get_extension(file_path_or_buffer)

    if ext not in SUPPORTED_EXTENSIONS:
        return None, (
            f"Unsupported file type '{ext or 'unknown'}'. "
            f"This tool only accepts .xls, .xlsx, or .csv files."
        )

    try:
        if ext == ".csv":
            if hasattr(file_path_or_buffer, "seek"):
                file_path_or_buffer.seek(0)
            return pd.read_csv(file_path_or_buffer, header=None), None

        if hasattr(file_path_or_buffer, "read") and _is_html_disguised_as_excel(file_path_or_buffer):
            file_path_or_buffer.seek(0)
            tables = pd.read_html(file_path_or_buffer, header=None)
            df = tables[0]
            if len(df) == 0:
                file_path_or_buffer.seek(0)
                df = _parse_malformed_html_table(file_path_or_buffer)
            return _clean_numeric_columns(df), None

        return _read_with_fallback(file_path_or_buffer, header=None), None
    except Exception as e:
        return None, str(e)