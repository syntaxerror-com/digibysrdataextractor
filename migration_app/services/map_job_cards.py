from .common import get, clean_mobile, parse_dt, oid, mongo_id, to_mongo_date


def _combine_dt(date_v, time_v):
    if date_v is None:
        return None
    s = str(date_v).strip()
    if time_v is not None and str(time_v).strip():
        s = f"{s} {str(time_v).strip()}"
    return parse_dt(s)


def build_job_cards(df, key_to_custnum, key_to_custid, store_number, store_id=None, created_by=None, jc_start=1, tested_by_name=None):
    job_cards = []
    order_to_jc = {}
    order_to_jcid = {}
    order_to_total = {}
    order_to_custnum = {}
    order_to_createdat = {}
    seen_orders = {}

    for order_no, group in df.groupby("Order Number", sort=False, dropna=True):
        first = group.iloc[0]

        if order_no not in seen_orders:
            seen_orders[order_no] = f"JC-{jc_start + len(seen_orders)}"
        jc_no = seen_orders[order_no]
        order_to_jc[order_no] = jc_no

        name = get(first, "Customer Name")
        mobile = clean_mobile(get(first, "Mobile Number 1"))
        name_key = str(name).strip().lower() if name else None
        key = (name_key, mobile)
        cust_num = key_to_custnum.get(key) if name_key else None
        cust_id = key_to_custid.get(key) if name_key else None

        sub_total = group["Net Amount (Rs )"].sum() if "Net Amount (Rs )" in group.columns else None
        total = group["Total Net Amount"].sum() if "Total Net Amount" in group.columns else None
        created_at = _combine_dt(get(first, "Created Date"), get(first, "Created Time"))
        
        record_id = oid()
        order_to_jcid[order_no] = record_id
        order_to_total[order_no] = total
        order_to_custnum[order_no] = cust_num
        order_to_createdat[order_no] = created_at

        job_cards.append({
            "_id": record_id,
            "storeId": mongo_id(store_id),
            "storeNumber": store_number,
            "custNumber": cust_num,
            "jcNumber": jc_no,
            "customerId": cust_id,
            "name": name.upper() if name else None,
            "countryCode": "+91",
            "mobile": mobile,
            "email": "",
            "address": "",
            "dob": None,
            "anniversary": None,
            "orderDate": to_mongo_date(_combine_dt(get(first, "Order Date"), get(first, "Order Time"))),
            "billNo": "",
            "invoiceRemark": None,
            "deliveryDate": to_mongo_date(parse_dt(get(first, "Delivery Date"))),
            "testedBy": "SELF",
            "testedByName": tested_by_name or "",
            "referredByType": "NONE",
            "referName": "",
            "referMobile": "",
            "subTotal": sub_total,
            "additionalDiscount": 0,
            "loyaltyDiscount": 0,
            "total": total,
            "advance": 0,
            "balance": 0,
            "transactionType": "CASH",
            "loyaltyPointsUsed": 0,
            "remark": "",
            "earnedLoyaltyPoints": 0,
            "status": "Delivered",
            "pstatus": "Delivered",
            "hasGstNo": False,
            "createdBy": mongo_id(created_by),
            "createdAt": to_mongo_date(created_at),
            "deliveredDate": to_mongo_date(_combine_dt(get(first, "Delivery Date"), get(first, "Delivery Time"))),
        })

    return job_cards, order_to_jc, order_to_jcid, order_to_total, order_to_custnum, order_to_createdat