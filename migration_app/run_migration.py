import pandas as pd

from services.detect_file_type import detect_file_type
from services.map_customers import build_customers
from services.map_job_cards import build_job_cards
from services.map_job_cards_products import build_job_cards_products
from services.map_job_cards_status import build_job_cards_status
from services.map_products import build_products
from services.map_prescription import build_prescriptions
from services.output_writer import write_excel

OUTPUT_DIR = "output"


def run(sales_invoice_path=None, item_stock_path=None):
    results = {}

    if sales_invoice_path:
        df = pd.read_excel(sales_invoice_path)
        if detect_file_type(df) == "sales_invoice":
            customers, key_to_custnum = build_customers(df)
            job_cards, vchno_to_jc = build_job_cards(df, key_to_custnum)

            results["Customers"] = customers
            results["Job_Cards"] = job_cards
            results["Job_Cards_Products"] = build_job_cards_products(df, vchno_to_jc)
            results["Job_Cards_Status"] = build_job_cards_status(df, vchno_to_jc)

            # prescription block needs a headerless read to preserve the DV/NV/ADD rows
            raw_df = pd.read_excel(sales_invoice_path, header=None)
            results["Prescription"] = build_prescriptions(raw_df)

    if item_stock_path:
        stock_df = pd.read_excel(item_stock_path)
        if detect_file_type(stock_df) == "item_stock":
            results["Products"] = build_products(stock_df)

    for name, records in results.items():
        path = f"{OUTPUT_DIR}/{name}.xlsx"
        write_excel(records, path)
        print(f"{name}: {len(records)} rows -> {path}")

    return results


if __name__ == "__main__":
    run(
        sales_invoice_path="Sale_Invoice_With_Item_Detail.xls",
        item_stock_path="ItemStockWithBarcodeList.xls",
    )