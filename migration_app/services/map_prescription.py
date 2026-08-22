from .common import get, oid


def _q(v):
    import pandas as pd
    if v is None or (hasattr(pd, "isna") and pd.isna(v)):
        return None
    s = str(v).strip().lstrip("'")
    return None if s in ("", "-") else s


def _find_header_col(raw_df, label):
    header = raw_df.iloc[0]
    for idx, val in header.items():
        if str(val).strip() == label:
            return idx
    return None


def _find_power_label_positions(raw_df, block_start_row):
    labels = ["R-SPH", "R-CYL", "R-AXIS", "R-PD", "L-SPH", "L-CYL", "L-AXIS", "L-PD"]
    header = raw_df.iloc[0]
    positions = {}
    for lbl in labels:
        for idx, val in header.items():
            if str(val).strip() == lbl:
                positions[lbl] = idx
                break
    if len(positions) == len(labels):
        return positions, "header"

    if block_start_row + 1 < len(raw_df):
        sub_header = raw_df.iloc[block_start_row + 1]
        positions = {}
        for lbl in labels:
            for idx, val in sub_header.items():
                if str(val).strip() == lbl:
                    positions[lbl] = idx
                    break
        if len(positions) == len(labels):
            return positions, "sub_header"

    return None, None


def _find_cl_label_positions(raw_df, block_start_row, dv_location):
    """
    Contact Lens power labels repeat the same names (R-SPH, R-CYL...) as
    the eyewear block, further along the same row - so the SECOND
    occurrence of each label is the contact lens value.
    """
    labels = ["R-SPH", "R-CYL", "R-AXIS", "L-SPH", "L-CYL", "L-AXIS"]
    row_to_check = raw_df.iloc[0] if dv_location == "header" else raw_df.iloc[block_start_row + 1]

    occurrences = {lbl: [] for lbl in labels}
    for idx, val in row_to_check.items():
        v = str(val).strip()
        if v in occurrences:
            occurrences[v].append(idx)

    positions = {}
    for lbl in labels:
        if len(occurrences[lbl]) >= 2:
            positions[lbl] = occurrences[lbl][1]
    return positions if len(positions) == len(labels) else None


def _find_label_rows(raw_df, block_start_row, r_sph_col, product_type_col):
    n = len(raw_df)
    label_col = r_sph_col - 1
    rows = {"DV": None, "NV": None, "ADD": None}
    i = block_start_row + 2
    steps = 0
    while i < n and steps < 6:
        row = raw_df.iloc[i]
        pt = row.get(product_type_col) if product_type_col is not None else None
        if pt is not None and str(pt).strip() != "" and str(pt).lower() != "nan":
            break
        label = str(row.get(label_col)).strip() if label_col in row.index else ""
        if label in rows and rows[label] is None:
            rows[label] = row
        i += 1
        steps += 1
    return rows, i


def build_prescriptions(raw_df, key_to_custnum=None):
    """
    Produces one flat row per prescription, matching the reference
    Prescription sheet schema - every DV/NV/ADD value present in the
    source is captured, not just the ones the original reference
    columns had room for.
    """
    key_to_custnum = key_to_custnum or {}
    prescriptions = []
    n = len(raw_df)
    i = 1
    pres_counter = 1

    product_type_col = _find_header_col(raw_df, "Product Type")
    order_col = _find_header_col(raw_df, "Order Number")
    date_col = _find_header_col(raw_df, "Order Date")
    name_col = _find_header_col(raw_df, "Customer Name")
    mobile_col = _find_header_col(raw_df, "Mobile Number 1")
    branch_col = _find_header_col(raw_df, "Branch Name")
    doctor_col = _find_header_col(raw_df, "Doctor Name")

    while i < n:
        row = raw_df.iloc[i]
        pt = row.get(product_type_col) if product_type_col is not None else None
        if str(pt).strip() != "Lens":
            i += 1
            continue

        positions, location = _find_power_label_positions(raw_df, i)
        if positions is None:
            i += 1
            continue

        if location == "header":
            dv, nv, add = row, None, None
            next_i = i + 1
        else:
            label_rows, next_i = _find_label_rows(raw_df, i, positions["R-SPH"], product_type_col)
            dv, nv, add = label_rows["DV"], label_rows["NV"], label_rows["ADD"]

        cl_positions = _find_cl_label_positions(raw_df, i, location)

        def val(rowobj, pos_dict, label):
            if rowobj is None or pos_dict is None or label not in pos_dict:
                return None
            return _q(rowobj[pos_dict[label]])

        name = row.get(name_col) if name_col is not None else None
        mobile_raw = row.get(mobile_col) if mobile_col is not None else None
        mobile = _clean_mobile(mobile_raw)
        name_key = str(name).strip().lower() if name is not None else None
        cust_num = key_to_custnum.get((name_key, mobile)) if name_key else None

        prescriptions.append({
            "_id": oid(),
            "Date": row.get(date_col) if date_col is not None else None,
            "Prescription ID": f"pres-{pres_counter}",
            "Cust ID": cust_num,
            "Name": name,
            "Mobile": mobile,
            "Email": None,
            "Tested By": "Self",
            "Shop Name": row.get(branch_col) if branch_col is not None else None,
            "Doctor Name": row.get(doctor_col) if doctor_col is not None else None,

            "Right - D.V. - SPH": val(dv, positions, "R-SPH"),
            "Right - D.V. - CYL": val(dv, positions, "R-CYL"),
            "Right - D.V. - AXIS": val(dv, positions, "R-AXIS"),
            "Right - D.V. - VIS": "6/",
            "Right - N.V. - SPH": val(nv, positions, "R-SPH"),
            "Right - N.V. - CYL": val(nv, positions, "R-CYL"),
            "Right - N.V. - AXIS": val(nv, positions, "R-AXIS"),
            "Right - N.V. - PD": val(nv, positions, "R-PD"),
            "Right - C.L. - SPH": val(dv, cl_positions, "R-SPH"),
            "Right - C.L. - CYL": val(dv, cl_positions, "R-CYL"),
            "Right - C.L. - AXIS": val(dv, cl_positions, "R-AXIS"),
            "Right - C.L. - VIS": None,
            "Right - Add": val(add, positions, "R-SPH"),
            "Right - Add - CYL": val(add, positions, "R-CYL"),
            "Right - Add - AXIS": val(add, positions, "R-AXIS"),
            "Right - Add - PD": val(add, positions, "R-PD"),

            "Left - D.V. - SPH": val(dv, positions, "L-SPH"),
            "Left - D.V. - CYL": val(dv, positions, "L-CYL"),
            "Left - D.V. - AXIS": val(dv, positions, "L-AXIS"),
            "Left - D.V. - VIS": "6/",
            "Left - N.V. - SPH": val(nv, positions, "L-SPH"),
            "Left - N.V. - CYL": val(nv, positions, "L-CYL"),
            "Left - N.V. - AXIS": val(nv, positions, "L-AXIS"),
            "Left - N.V. - PD": val(nv, positions, "L-PD"),
            "Left - C.L. - SPH": val(dv, cl_positions, "L-SPH"),
            "Left-C.L-CYL": val(dv, cl_positions, "L-CYL"),
            "Left - C.L. - AXIS": val(dv, cl_positions, "L-AXIS"),
            "Left - C.L. - VIS": None,
            "Left - Add": val(add, positions, "L-SPH"),
            "Left - Add - CYL": val(add, positions, "L-CYL"),
            "Left - Add - AXIS": val(add, positions, "L-AXIS"),
            "Left - Add - PD": val(add, positions, "L-PD"),

            "Prescription Amt": None,
            "GST": None,
            "Total Amt": None,
            "Transation type": None,
            "RDVNV": val(nv, positions, "R-SPH"),
            "LDVNV": val(nv, positions, "L-SPH"),
            "R-PD": val(dv, positions, "R-PD"),
            "L-PD": val(dv, positions, "L-PD"),
        })
        pres_counter += 1
        i = next_i

    return prescriptions


def sync_new_customers_from_prescriptions(prescriptions, customers, key_to_custnum):
    """
    Any prescription whose (name, mobile) wasn't already found in
    key_to_custnum gets a brand-new customer entry added, numbered
    the same way (CUST-N), continuing the existing sequence. Also
    backfills 'Cust ID' on the prescription rows that triggered it.
    """
    next_num = len(customers) + 1

    for pres in prescriptions:
        if pres["Cust ID"] is not None:
            continue

        name = pres["Name"]
        mobile = pres["Mobile"]
        if name is None:
            continue

        name_key = str(name).strip().lower()
        mobile_clean = _clean_mobile(mobile)
        key = (name_key, mobile_clean)

        if key not in key_to_custnum:
            cust_num = f"CUST-{next_num}"
            next_num += 1
            key_to_custnum[key] = cust_num
            customers.append({
                "_id": oid(),
                "custNumber": cust_num,
                "name": name,
                "mobile": mobile_clean,
                "address": None,
                "email": None,
                "createdAt": pres["Date"],
            })

        pres["Cust ID"] = key_to_custnum[key]

    return customers, prescriptions


def _clean_mobile(v):
    import re
    if v is None:
        return None
    digits = re.sub(r"\D", "", str(v))
    return digits or None