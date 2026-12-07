import csv
import logging
import os
from datetime import date

PATH = os.path.join("week-05", "sales_week3_dirty.csv")
OUTDIR = os.path.join("week-05", "output")

COLUMNS = [
    "order_id", "order_date", "customer_name", "item_name",
    "quantity", "amount", "payment", "status",
]
PAYMENTS = {"bkash", "nagad", "rocket", "card", "cash on delivery"}


class BadRecordError(Exception):
    """Parent error for rows that cannot be accepted."""


class MissingFieldError(BadRecordError):
    """A required field is missing."""


class BadValueError(BadRecordError):
    """A field has an invalid value."""


class DuplicateOrderError(BadRecordError):
    """An accepted order_id occurs again."""


def setup_logging():
    """Log everything to a file and warnings/errors to the screen."""
    os.makedirs(OUTDIR, exist_ok=True)

    logger = logging.getLogger("week5.pipeline")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    file_handler = logging.FileHandler(
        os.path.join(OUTDIR, "pipeline.log"),
        mode="w",
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))

    screen_handler = logging.StreamHandler()
    screen_handler.setLevel(logging.WARNING)
    screen_handler.setFormatter(
        logging.Formatter("   %(levelname)s  %(message)s")
    )

    logger.addHandler(file_handler)
    logger.addHandler(screen_handler)
    return logger


log = setup_logging()


def parse_row(row, seen_ids):
    """Validate one CSV row and return a cleaned dictionary."""

    if len(row) != len(COLUMNS):
        raise MissingFieldError(
            f"expected {len(COLUMNS)} columns, got {len(row)}"
        )

    rec = dict(zip(COLUMNS, (value.strip() for value in row)))

    if not rec["order_id"]:
        raise MissingFieldError("order_id is empty")

    if not rec["customer_name"]:
        raise MissingFieldError("customer_name is empty")

    if rec["order_id"] in seen_ids:
        raise DuplicateOrderError(
            f"order_id {rec['order_id']} appears twice"
        )

    try:
        date.fromisoformat(rec["order_date"])
    except ValueError as err:
        raise BadValueError(
            f"bad date: {rec['order_date']!r}"
        ) from err

    try:
        rec["quantity"] = int(rec["quantity"])
    except ValueError as err:
        raise BadValueError(
            f"quantity is not a whole number: {rec['quantity']!r}"
        ) from err

    if rec["quantity"] <= 0:
        raise BadValueError(
            f"quantity is zero or negative: {rec['quantity']}"
        )

    try:
        rec["amount"] = float(rec["amount"])
    except ValueError as err:
        raise BadValueError(
            f"amount is not a number: {rec['amount']!r}"
        ) from err

    rec["payment"] = rec["payment"].lower()
    if rec["payment"] not in PAYMENTS:
        raise BadValueError(
            f"unknown payment method: {rec['payment']!r}"
        )

    return rec


def write_rejected(rejected):
    """Write rejected-row details into rejected.csv."""
    target = os.path.join(OUTDIR, "rejected.csv")

    with open(target, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["line_no", "error_type", "reason"])
        writer.writerows(rejected)


def print_summary(total, records, rejected):
    """Print the required final report."""
    sales = [rec for rec in records if rec["status"] != "cancelled"]
    cancelled = len(records) - len(sales)

    totals = {}
    for rec in sales:
        payment = rec["payment"]
        totals[payment] = totals.get(payment, 0.0) + rec["amount"]

    grand_total = round(sum(totals.values()), 2)
    failure_rate = len(rejected) / total
    result = (
        "ABOVE LIMIT - check before publishing"
        if failure_rate > 0.05
        else "ok"
    )

    print("=" * 60)
    print("  Level 1 - ThelaGari week 3")
    print("=" * 60)
    print(f"  Total rows     : {total}")
    print(f"  Good rows      : {len(records)}  (of which cancelled: {cancelled})")
    print(f"  Rejected rows  : {len(rejected)}")
    print(f"  Sales amount   : Tk {grand_total:.2f}   (cancelled not counted)")
    print()
    print("  Sales by payment")

    for payment in sorted(totals):
        print(f"    {payment:<18} Tk {totals[payment]:.2f}")

    print()
    print(
        f"  Failure rate   : {failure_rate:.1%}  "
        f"(limit 5%) -> {result}"
    )
    print("=" * 60)

    return grand_total


def main():
    with open(PATH, encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))

    data_rows = rows[1:]
    records = []
    rejected = []
    seen_ids = set()

    for line_no, row in enumerate(data_rows, start=2):
        try:
            rec = parse_row(row, seen_ids)
        except BadRecordError as err:
            rejected.append((line_no, type(err).__name__, str(err)))
            log.error(
                "Line %d rejected - %s: %s",
                line_no,
                type(err).__name__,
                err,
            )
        else:
            records.append(rec)
            seen_ids.add(rec["order_id"])
            log.debug("Line %d accepted", line_no)

    write_rejected(rejected)
    return print_summary(len(data_rows), records, rejected)


if __name__ == "__main__":
    main()