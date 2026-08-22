import os
import json
import pandas as pd

def write_excel(records, filepath):
    """
    Flattens nested dicts (e.g. rightEye/leftEye in prescriptions) into
    dotted column names and writes to an .xlsx file.
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True) if os.path.dirname(filepath) else None

    if not records:
        # still write an empty file so downstream steps don't break on a missing file
        pd.DataFrame().to_excel(filepath, index=False)
        return filepath

    df = pd.json_normalize(records)
    df.to_excel(filepath, index=False)
    return filepath

def write_json(records, filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True) if os.path.dirname(filepath) else None
    with open(filepath, "w") as f:
        json.dump(records, f, indent=2, default=str)
    return filepath
