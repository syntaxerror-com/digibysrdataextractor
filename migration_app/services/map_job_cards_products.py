from .common import get, oid, mongo_id, to_mongo_date


def _clean_product_code(v):
    """Product code should be a string with no decimal values (e.g. 1.0 -> '1')."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s


def _clean_quantity(v):
    """Quantity should be an integer instead of a float."""
    if v is None:
        return 0
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _lens_availability(row):
    """Empty string if not available in the source data it's mapped from,
    otherwise 'inhouse'."""
    v = get(row, "Lens Availability")
    if v is None or str(v).strip() == "":
        return ""
    return "inhouse"


def _discount_percent(price, discount):
    """Best-guess formula: (discount / price) * 100, rounded to 2 dp.

    ASSUMPTION (unverified against any spec): price is 'Retail Price (Rs )'
    and discount is 'Discount Amount (Rs )' — the same two fields already
    used for the `price` and `discount` output fields below. If there's a
    different intended base (e.g. Base Price, or a per-unit vs. line-total
    distinction) this will need to change.
    Returns None if price is missing, zero, or non-numeric, so a bad
    denominator doesn't silently produce 0 or a crash.
    """
    try:
        price_f = float(price)
        discount_f = float(discount) if discount is not None else 0.0
    except (TypeError, ValueError):
        return None
    if price_f == 0:
        return None
    return round((discount_f / price_f) * 100, 2)


def build_job_cards_products(df, order_to_jc, order_to_jcid, order_to_custnum, order_to_createdat, store_number, store_id=None, created_by=None):
    rows = []
    for _, row in df.iterrows():
        order_no = get(row, "Order Number")
        if order_no is None:
            continue

        rows.append({
            "_id": oid(),
            "jobCardId": order_to_jcid.get(order_no),
            "jcNumber": order_to_jc.get(order_no),
            "custNumber": order_to_custnum.get(order_no),
            "storeId": mongo_id(store_id),
            "storeNumber": store_number,
            "productCode": _clean_product_code(get(row, "Product Code")),
            "category": get(row, "Product Type"),
            "otherCategory": "",
            "productName": get(row, "Description").upper() if get(row, "Description") else None,
            "otherProductName": "",
            "brand": "",
            "hsnSac": "",
            "quantity": _clean_quantity(get(row, "Quantity")),
            "cost": 0,
            "image": "",
            "price": get(row, "Retail Price (Rs )"),
            "discount": get(row, "Discount Amount (Rs )"),
            "discountPercent": _discount_percent(
                get(row, "Retail Price (Rs )"),
                get(row, "Discount Amount (Rs )"),
            ),
            "gstType": "INCLUDED",
            "gstMode": "CGST/SGST",
            "gstPercent": 0,
            "gstAmount": get(row, "GST Amount (Rs )"),
            "cgst": 0,
            "sgst": 0,
            "igst": 0,
            "subtotal": get(row, "Base Price (Rs )"),
            "total": get(row, "Net Amount (Rs )"),
            "lensAvailibility": _lens_availability(row),
            "vendorId": None,
            "vendorName": "",
            "bookedBy": None,
            "bookedByName": get(row, "Sales Person"),
            "commissionPercent": 0,
            "commissionAmount": 0,
            "productKey": "",
            "isFreeItem": "Paid",
            "bogoGroupId": None,
            "createdBy": mongo_id(created_by),
            "createdAt": to_mongo_date(order_to_createdat.get(order_no)),
        })
    return rows