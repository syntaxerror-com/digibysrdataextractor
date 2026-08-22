import re, uuid
from datetime import datetime
import pandas as pd
from bson import ObjectId


def _normalize(s):
    """Lowercase + collapse any run of whitespace to a single space, for tolerant column matching."""
    return re.sub(r"\s+", " ", str(s).strip().lower())

def get(row, col):
    if col in row.index:
        val = row[col]
        return None if pd.isna(val) else val

    col_normalized = _normalize(col)
    for actual_col in row.index:
        if _normalize(actual_col) == col_normalized:
            val = row[actual_col]
            return None if pd.isna(val) else val

    return None

def clean_mobile(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    digits = re.sub(r"\D", "", str(v))
    return digits or None

def parse_dt(v):
    if v is None or str(v).strip() in ("", "-"):
        return None
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    s = str(v).strip()
    for fmt in ("%d-%m-%Y %H:%M", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).isoformat()
        except ValueError:
            continue
    return s

def oid():
    return {
        "$oid": str(ObjectId())
    }

def mongo_id(value):
    """Wrap a raw id string (e.g. from a UI input field) into MongoDB Extended
    JSON form: {'$oid': '...'}. Leaves an already-wrapped dict untouched and
    returns None for empty/missing values."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return value
    return {"$oid": str(value)}

def to_mongo_date(value):
    """Convert an ISO date/datetime string (e.g. from parse_dt) into MongoDB
    Extended JSON form: {'$date': '...Z'} with milliseconds. Leaves an
    already-wrapped dict untouched and returns None for empty values."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return value
    s = str(value).strip()
    if s.endswith("Z"):
        s = s[:-1]
    if "T" not in s and " " in s:
        s = s.replace(" ", "T")
    if "." in s:
        base, frac = s.split(".", 1)
        frac_digits = "".join(ch for ch in frac if ch.isdigit())
        ms = (frac_digits + "000")[:3]
    else:
        base = s
        ms = "000"
    return {"$date": f"{base}.{ms}Z"}

def parse_payment_mode(v):
    if v is None:
        return "N/A"
    s = str(v)
    if re.search("SWIPE", s, re.IGNORECASE):
        return "UPI"
    for kw in ["CASH", "CARD", "UPI"]:
        if re.search(kw, s, re.IGNORECASE):
            return kw
    return "N/A"

def split_gst(row):
    cgst = get(row, "CGST Amt") or 0
    sgst = get(row, "SGST Amt") or 0
    igst = get(row, "IGST Amt") or 0
    return cgst, sgst, igst

def forward_fill_order_columns(df, columns):
    df = df.copy()
    for col in columns:
        if col in df.columns:
            df[col] = df[col].ffill()
    return df