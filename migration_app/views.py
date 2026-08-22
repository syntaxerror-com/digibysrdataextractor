import zipfile
import io
import json
from django.http import FileResponse
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt

from .services.parse_excel import parse_excel, parse_excel_raw
from .services.detect_file_type import detect_file_type
from .services.map_customers import build_customers
from .services.map_job_cards import build_job_cards
from .services.map_job_cards_products import build_job_cards_products
from .services.map_job_cards_status import build_job_cards_status
from .services.map_jobcardprescriptions import build_prescriptions
from .services.output_writer import write_excel

OUTPUT_DIR = "output"
DEFAULT_STORE_NUMBER = "store-1"  # used only if the UI doesn't provide one

UPLOAD_FORM_HTML = """
<!DOCTYPE html>
<html>
<head><title>Data Migration Tool</title></head>
<body style="font-family: sans-serif; max-width: 600px; margin: 60px auto;">
    <h2>Upload Source File</h2>
    <p>Select your Sales Report file and submit.</p>
    <form action="/api/upload/" method="post" enctype="multipart/form-data">
        <input type="file" name="files" multiple><br><br>
        <button type="submit">Run Migration</button>
    </form>
</body>
</html>
"""


def _to_mongo_date(value):
    """Convert an ISO date/datetime string into MongoDB Extended JSON form: {'$date': '...Z'} with milliseconds."""
    if not value:
        return None
    s = str(value)
    if s.endswith("Z"):
        s = s[:-1]
    if "." in s:
        base, frac = s.split(".", 1)
        frac_digits = "".join(ch for ch in frac if ch.isdigit())
        ms = (frac_digits + "000")[:3]
    else:
        base = s
        ms = "000"
    return {"$date": f"{base}.{ms}Z"}


def _wrap_object_ids(records):
    """Recursively convert every '_id'-named or 'storeId' value into MongoDB Extended JSON form: {'$oid': '...'}"""
    def wrap(obj):
        if isinstance(obj, dict):
            new_obj = {}
            for k, v in obj.items():
                if (k == "_id" or k.endswith("._id") or k == "storeId") and isinstance(v, str) and v:
                    new_obj[k] = {"$oid": v}
                else:
                    new_obj[k] = wrap(v)
            return new_obj
        if isinstance(obj, list):
            return [wrap(item) for item in obj]
        return obj
    return wrap(records)


def _wrap_dates(records):
    """Recursively convert every 'createdAt' value into MongoDB Extended JSON form: {'$date': '...Z'}"""
    def wrap(obj):
        if isinstance(obj, dict):
            new_obj = {}
            for k, v in obj.items():
                if k == "createdAt""deliveryDate" and isinstance(v, str) and v:
                    new_obj[k] = _to_mongo_date(v)
                else:
                    new_obj[k] = wrap(v)
            return new_obj
        if isinstance(obj, list):
            return [wrap(item) for item in obj]
        return obj
    return wrap(records)


@csrf_exempt
def upload_files(request):
    if request.method == "GET":
        return HttpResponse(UPLOAD_FORM_HTML)

    if request.method != "POST":
        return JsonResponse({"error": "GET or POST only"}, status=405)

    uploaded_files = request.FILES.getlist("files")
    if not uploaded_files:
        return JsonResponse({"error": "No files uploaded"}, status=400)

    output_format = request.POST.get("format", "excel")  # "excel" or "json"

    def _to_int(value, default):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    jc_start = _to_int(request.POST.get("jcStart"), 1)
    cust_start = _to_int(request.POST.get("custStart"), 1)
    pres_start = _to_int(request.POST.get("presStart"), 1)
    created_by = request.POST.get("created_by")or None
    store_id = request.POST.get("storeId") or None
    store_number = request.POST.get("storeNumber") or DEFAULT_STORE_NUMBER

    results = {}

    for f in uploaded_files:
        try:
            df, err = parse_excel(f)
            if df is None:
                results.setdefault("_errors", []).append(f"{f.name}: {err}")
                continue

            file_type = detect_file_type(df)
            if file_type is None:
                results.setdefault("_errors", []).append(f"{f.name}: no matching file type detected")
                continue

            if file_type != "sales_invoice_with_power":
                results.setdefault("_errors", []).append(
                    f"{f.name}: detected as '{file_type}', but only Sales Report files are handled right now"
                )
                continue

            customers, key_to_custnum, key_to_custid = build_customers(
                df, store_number, store_id=store_id, created_by=created_by, cust_start=cust_start
            )

            (
                job_cards,
                order_to_jc,
                order_to_jcid,
                order_to_total,
                order_to_custnum,
                order_to_createdat,
            ) = build_job_cards(
                df, key_to_custnum, key_to_custid, store_number,
                store_id=store_id, created_by=created_by, jc_start=jc_start
            )

            job_cards_products = build_job_cards_products(
                df, order_to_jc, order_to_jcid, order_to_custnum, order_to_createdat, store_number,
                store_id=store_id, created_by=created_by
            )
            job_cards_status = build_job_cards_status(
                df, order_to_jc, order_to_jcid, order_to_total, key_to_custnum, store_number,
                store_id=store_id, created_by=created_by
            )

            results["Customers"] = customers
            results["Job_Cards"] = job_cards
            results["Job_Cards_Products"] = job_cards_products
            results["Job_Cards_Status"] = job_cards_status

            f.seek(0)
            raw_df, raw_err = parse_excel_raw(f)
            if raw_df is not None:
                results["Job_Card_Prescriptions"] = build_prescriptions(
                    raw_df,
                    key_to_custnum=key_to_custnum,
                    key_to_custid=key_to_custid,
                    order_to_jc=order_to_jc,
                    order_to_jcid=order_to_jcid,
                    store_number=store_number,
                    store_id=store_id,
                    created_by=created_by,
                    pres_start=pres_start,
                )
            elif raw_err:
                results.setdefault("_errors", []).append(f"{f.name} (prescription block): {raw_err}")

        except Exception as e:
            results.setdefault("_errors", []).append(f"{f.name}: unexpected error - {e}")

    data_results = {k: v for k, v in results.items() if k != "_errors"}

    if not data_results:
        return JsonResponse({
            "files_written": {},
            "errors": results.get("_errors", []),
        })

    zip_buffer = io.BytesIO()

    if output_format == "json":
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            for name, records in data_results.items():
                wrapped = _wrap_object_ids(records)
                wrapped = _wrap_dates(wrapped)
                content = json.dumps(wrapped, indent=2, default=str)
                zf.writestr(f"{name}.json", content)
        zip_filename = "migration_output_json.zip"
    else:
        for name, records in data_results.items():
            path = f"{OUTPUT_DIR}/{name}.xlsx"
            write_excel(records, path)
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            for name in data_results:
                zf.write(f"{OUTPUT_DIR}/{name}.xlsx", arcname=f"{name}.xlsx")
        zip_filename = "migration_output.zip"

    zip_buffer.seek(0)

    response = FileResponse(
        zip_buffer,
        as_attachment=True,
        filename=zip_filename,
        content_type="application/zip",
    )
    return response