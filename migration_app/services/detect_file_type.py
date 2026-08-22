import re

def _normalize(s):
    return re.sub(r"\s+", " ", str(s).strip().lower())

EXPECTED_COLUMNS = {
    "sales_invoice": {
        "Vch No", "Party Name", "Mob.No", "Product", "Item Detail",
        "Qty", "Price", "Taxable", "Ttl Price", "Dlvry Date", "Status",
    },
    "item_stock": {
        "SNo", "Prod Name", "Prod Grp", "Stock In_Hand", "Pur Prc",
    },
    "sales_invoice_with_power": {
        "Order Number", "Customer Name", "Product Type", "Description",
        "Net Amount (Rs )", "R-SPH", "R-CYL", "L-SPH", "L-CYL",
    },
}

_EXPECTED_NORMALIZED = {
    ft: {_normalize(c) for c in cols} for ft, cols in EXPECTED_COLUMNS.items()
}

MATCH_THRESHOLD = 0.5


def detect_file_type(df):
    actual_cols_normalized = {_normalize(c) for c in df.columns}
    scores = {
        ft: len(actual_cols_normalized & cols) / len(cols)
        for ft, cols in _EXPECTED_NORMALIZED.items()
    }
    best_type = max(scores, key=scores.get)
    return best_type if scores[best_type] >= MATCH_THRESHOLD else None


