from .common import get, clean_mobile, parse_dt, oid, mongo_id, to_mongo_date



def _combine_dt(date_v, time_v):
    if date_v is None:
        return None
    s = str(date_v).strip()
    if time_v is not None and str(time_v).strip():
        s = f"{s} {str(time_v).strip()}"
    return parse_dt(s)


def build_customers(df, store_number, store_id=None, created_by=None, cust_start=1):
    seen = {}
    customers = []
    key_to_custnum = {}
    key_to_custid = {}

    for _, row in df.iterrows():
        name = get(row, "Customer Name")
        if name is None:
            continue

        mobile = clean_mobile(get(row, "Mobile Number 1"))
        name_key = str(name).strip().lower()
        key = (name_key, mobile) if mobile else (name_key, None)

        if key not in seen:
            cust_num = f"cust-{cust_start + len(seen)}"
            record_id = oid()
            seen[key] = cust_num
            key_to_custid[key] = record_id
            customers.append({
                "_id": record_id,
                "storeId": mongo_id(store_id),
                "storeNumber": store_number,
                "custNumber": cust_num,
                "name": name.upper() if name else None,
                "countryCode": "+91",
                "mobile": mobile,
                "email": "",
                "address": "",
                "dob": None,
                "anniversary": None,
                "loyalty_points": 0,
                "createdBy": mongo_id(created_by),
                "createdAt": to_mongo_date(_combine_dt(get(row, "Delivery Date"), get(row, "Delivery Time"))),
            })

        key_to_custnum[(name_key, mobile)] = seen[key]

    return customers, key_to_custnum, key_to_custid