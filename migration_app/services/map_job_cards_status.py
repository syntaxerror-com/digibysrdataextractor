from .common import get, clean_mobile, parse_dt, oid, mongo_id, to_mongo_date


def _combine_dt(date_v, time_v):
    if date_v is None:
        return None
    s = str(date_v).strip()
    if time_v is not None and str(time_v).strip():
        s = f"{s} {str(time_v).strip()}"
    return parse_dt(s)


def build_job_cards_status(df, order_to_jc, order_to_jcid, order_to_total, key_to_custnum, store_number, store_id=None, created_by=None):
    rows = []
    seen_orders = set()

    for order_no, group in df.groupby("Order Number", sort=False, dropna=True):
        if order_no in seen_orders:
            continue
        seen_orders.add(order_no)

        first = group.iloc[0]

        name = get(first, "Customer Name")
        mobile = clean_mobile(get(first, "Mobile Number 1"))
        name_key = str(name).strip().lower() if name else None
        cust_num = key_to_custnum.get((name_key, mobile)) if name_key else None

        rows.append({
            "_id": oid(),
            "storeId": mongo_id(store_id),
            "storeNumber": store_number,
            "jcNumber": order_to_jc.get(order_no),
            "custNumber": cust_num,
            "jobCardId": order_to_jcid.get(order_no),
            "createdBy": mongo_id(created_by),
            "amount": order_to_total.get(order_no),
            "transactionType": "CASH",
            "statusNote": None,
            "status": "Delivered",
            "createdAt": to_mongo_date(_combine_dt(get(first, "Delivery Date"), get(first, "Delivery Time"))),
            "lensDeliveryDate": None,
            "paymentDelayDate": None,
        })

    return rows