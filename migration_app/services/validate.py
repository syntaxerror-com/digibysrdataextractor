import pandas as pd

def validate_links(job_cards, job_cards_products, job_cards_status):
    """
    Checks that every jcNumber referenced in Job Cards Products / Status
    actually exists in Job Cards. Returns a report dict rather than
    raising, so a broken link doesn't halt the whole migration.
    """
    valid_jc = {jc["jcNumber"] for jc in job_cards}

    orphan_products = [
        row for row in job_cards_products if row.get("jcNumber") not in valid_jc
    ]
    orphan_status = [
        row for row in job_cards_status if row.get("jcNumber") not in valid_jc
    ]

    return {
        "valid_job_card_count": len(valid_jc),
        "orphan_job_cards_products": len(orphan_products),
        "orphan_job_cards_status": len(orphan_status),
        "orphan_product_jc_numbers": [r.get("jcNumber") for r in orphan_products],
        "orphan_status_jc_numbers": [r.get("jcNumber") for r in orphan_status],
    }