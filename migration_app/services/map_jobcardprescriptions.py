from .common import get, clean_mobile, parse_dt, oid


def _q(v):
    import pandas as pd
    if v is None or (hasattr(pd, "isna") and pd.isna(v)):
        return None
    s = str(v).strip().lstrip("'")
    return None if s in ("", "-") else s

def _combine_dt(date_v, time_v):
    if date_v is None:
        return None
    s = str(date_v).strip()
    if time_v is not None and str(time_v).strip():
        s = f"{s} {str(time_v).strip()}"
    return parse_dt(s)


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


def build_prescriptions(raw_df, key_to_custnum=None, key_to_custid=None, order_to_jc=None, order_to_jcid=None, store_number=None, store_id=None, created_by=None, pres_start=1):
    key_to_custnum = key_to_custnum or {}
    key_to_custid = key_to_custid or {}
    order_to_jc = order_to_jc or {}
    order_to_jcid = order_to_jcid or {}
    prescriptions = []
    pres_count = 0
    n = len(raw_df)
    i = 1

    product_type_col = _find_header_col(raw_df, "Product Type")
    order_col = _find_header_col(raw_df, "Order Number")
    date_col = _find_header_col(raw_df, "Delivery Date")
    time_col = _find_header_col(raw_df, "Delivery Time")
    name_col = _find_header_col(raw_df, "Customer Name")
    mobile_col = _find_header_col(raw_df, "Mobile Number 1")
    notes_col = _find_header_col(raw_df, "Prescription Notes")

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
        mobile = clean_mobile(row.get(mobile_col)) if mobile_col is not None else None
        name_key = str(name).strip().lower() if name is not None else None
        cust_num = key_to_custnum.get((name_key, mobile)) if name_key else None
        cust_id = key_to_custid.get((name_key, mobile)) if name_key else None
        order_no = row.get(order_col) if order_col is not None else None
        jc_no = order_to_jc.get(order_no)
        jc_id = order_to_jcid.get(order_no)
        pres_no = f"pres-{pres_start + pres_count}"
        pres_count += 1

        prescriptions.append({
            "_id": oid(),
            "presNumber": pres_no,
            "jobCardId": jc_id,
            "customerId": cust_id,
            "jcNumber": jc_no,
            "storeId": store_id,
            "storeNumber": store_number,
            "custNumber": cust_num,
            "productKey": "",

            "eyewear.rightEye.sph": val(dv, positions, "R-SPH"),
            "eyewear.rightEye.cyl": val(dv, positions, "R-CYL"),
            "eyewear.rightEye.axis": val(dv, positions, "R-AXIS"),
            "eyewear.rightEye.vis": None,
            "eyewear.rightEye.nv_sph": val(nv, positions, "R-SPH"),
            "eyewear.rightEye.nv_cyl": val(nv, positions, "R-CYL"),
            "eyewear.rightEye.nv_axis": val(nv, positions, "R-AXIS"),
            "eyewear.rightEye.nv_vis": None,
            "eyewear.rightEye.add": val(add, positions, "R-SPH"),
            "eyewear.rightEye.pd": val(dv, positions, "R-PD"),
            "eyewear.rightEye._id": oid(),

            "eyewear.leftEye.sph": val(dv, positions, "L-SPH"),
            "eyewear.leftEye.cyl": val(dv, positions, "L-CYL"),
            "eyewear.leftEye.axis": val(dv, positions, "L-AXIS"),
            "eyewear.leftEye.vis": None,
            "eyewear.leftEye.nv_sph": val(nv, positions, "L-SPH"),
            "eyewear.leftEye.nv_cyl": val(nv, positions, "L-CYL"),
            "eyewear.leftEye.nv_axis": val(nv, positions, "L-AXIS"),
            "eyewear.leftEye.nv_vis": None,
            "eyewear.leftEye.add": val(add, positions, "L-SPH"),
            "eyewear.leftEye.pd": val(dv, positions, "L-PD"),
            "eyewear.leftEye._id": oid(),

            "transpose.rightEye.sph": None, "transpose.rightEye.cyl": None,
            "transpose.rightEye.axis": None, "transpose.rightEye.vis": None,
            "transpose.rightEye.nv_sph": None, "transpose.rightEye.nv_cyl": None,
            "transpose.rightEye.nv_axis": None, "transpose.rightEye.nv_vis": None,
            "transpose.rightEye.add": None, "transpose.rightEye.pd": None,
            "transpose.rightEye._id": oid(),
            "transpose.leftEye.sph": None, "transpose.leftEye.cyl": None,
            "transpose.leftEye.axis": None, "transpose.leftEye.vis": None,
            "transpose.leftEye.nv_sph": None, "transpose.leftEye.nv_cyl": None,
            "transpose.leftEye.nv_axis": None, "transpose.leftEye.nv_vis": None,
            "transpose.leftEye.add": None, "transpose.leftEye.pd": None,
            "transpose.leftEye._id": oid(),

            "contactLens.rightEye.sph": val(dv, cl_positions, "R-SPH"),
            "contactLens.rightEye.cyl": val(dv, cl_positions, "R-CYL"),
            "contactLens.rightEye.axis": val(dv, cl_positions, "R-AXIS"),
            "contactLens.rightEye.vis": None,
            "contactLens.rightEye.nv_sph": None, "contactLens.rightEye.nv_cyl": None,
            "contactLens.rightEye.nv_axis": None, "contactLens.rightEye.nv_vis": None,
            "contactLens.rightEye.add": None,
            "contactLens.rightEye.pd": None,
            "contactLens.rightEye._id": oid(),
            "contactLens.leftEye.sph": val(dv, cl_positions, "L-SPH"),
            "contactLens.leftEye.cyl": val(dv, cl_positions, "L-CYL"),
            "contactLens.leftEye.axis": val(dv, cl_positions, "L-AXIS"),
            "contactLens.leftEye.vis": None,
            "contactLens.leftEye.nv_sph": None, "contactLens.leftEye.nv_cyl": None,
            "contactLens.leftEye.nv_axis": None, "contactLens.leftEye.nv_vis": None,
            "contactLens.leftEye.add": None,
            "contactLens.leftEye.pd": None,
            "contactLens.leftEye._id": oid(),

            "restprescription.powerRemark": _q(row.get(notes_col)) if notes_col is not None else None,
            "restprescription.frm": None, "restprescription.cor": None,
            "restprescription.a": None, "restprescription.b": None,
            "restprescription.dbl": None, "restprescription.afh": None,
            "restprescription.pd": None, "restprescription.r": None,
            "restprescription.l": None, "restprescription.ed": None,
            "restprescription._id": oid(),

            "createdBy": created_by,
            "createdAt": _combine_dt(row.get(date_col), row.get(time_col)) if date_col is not None else None,
        })
        i = next_i

    return prescriptions