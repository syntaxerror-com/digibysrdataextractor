from .common import get, oid


def _find_col_containing(df, substring):
    """
    Matches a column whose name contains a known stable substring,
    tolerant of trailing text/spacing that varies by parser (e.g.
    'Stock In_Hand', 'Stock In_Hand  (+ Opng Stock)',
    'Stock In_Hand(+ Opng Stock)').
    """
    substring_lower = substring.lower()
    for col in df.columns:
        if substring_lower in str(col).lower():
            return col
    return None


def build_products(df):
    quantity_col = _find_col_containing(df, "Stock In_Hand")

    rows = []
    for _, row in df.iterrows():
        name = get(row, "Prod Name")
        if name is None:
            continue  # barcode-only continuation row, not a distinct product

        sno = get(row, "SNo")

        try:
            product_code = int(sno) if sno is not None and float(sno).is_integer() else sno
        except (ValueError, TypeError):
            product_code = sno

        rows.append({
            "_id": oid(),
            "productCode": product_code,
            "name": name,
            "brand": name,
            "category": get(row, "Prod Grp"),
            "quantity": get(row, quantity_col) if quantity_col else None,
            "mrp": get(row, "Stock Value"),
            "price": get(row, "Pur Prc"),
        })
    return rows