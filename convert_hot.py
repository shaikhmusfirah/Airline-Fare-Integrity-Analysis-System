import csv
from pathlib import Path
from typing import Dict, Iterable, List, Union

# ==========================
# CONFIG
# ==========================

INPUT_FOLDER = "input_txts"   
OUTPUT_FOLDER = "output_csvs"

# Columns
OUTPUT_COLUMNS = [
    # TRANSACTION RECORDS
    "BKT06 - Transaction Header",
    "BKS24 - Ticket/Document Identification",
    "BKS30 - STD/Document Amounts",
    "BKS31 - Coupon Tax Information",
    "BKS39 - Commission",
    "BKS42 - Tax on Commission",
    "BKS45 - Related Ticket/Document Information",
    "BKS46 - Qualifying Issue Information for Sales Transactions",
    "BKS47 - Netting Values",
    "BKI61 - Unticketed Point Information",
    "BKI62 - Additional Itinerary Data",
    "BKI63 - Itinerary Data Segment",
    "BAR64 - Document Amounts",
    "BAR65 - Additional Information - Passenger",
    "BAR66 - Additional Information - Form of Payment",
    "BAR67 - Additional Tax Information",
    "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76 - Electronic Miscellaneous Document Remarks",
    "BKF81 - Fare Calculation",
    "BCC82 - Additional Card Information",
    "BCC83 - Card Authentication Information",
    "BCX83 - 3DS Authentication and Additional Card Payment Information",
    "BKP84 - Form of Payment",

    # TOTAL RECORDS (may appear after tickets; still captured if present)
    "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94 - Office Totals per Currency Type",
    "BCT95 - Billing Analysis (Cycle) Totals per Currency Type",
    "BFT99 - File Totals per Currency Type",
]

RECORD_MAP = {
    # TRANSACTION RECORDS
    "BKT06": "BKT06 - Transaction Header",
    "BKS24": "BKS24 - Ticket/Document Identification",
    "BKS30": "BKS30 - STD/Document Amounts",
    "BKS31": "BKS31 - Coupon Tax Information",
    "BKS39": "BKS39 - Commission",
    "BKS42": "BKS42 - Tax on Commission",
    "BKS45": "BKS45 - Related Ticket/Document Information",
    "BKS46": "BKS46 - Qualifying Issue Information for Sales Transactions",
    "BKS47": "BKS47 - Netting Values",
    "BKI61": "BKI61 - Unticketed Point Information",
    "BKI62": "BKI62 - Additional Itinerary Data",
    "BKI63": "BKI63 - Itinerary Data Segment",
    "BAR64": "BAR64 - Document Amounts",
    "BAR65": "BAR65 - Additional Information - Passenger",
    "BAR66": "BAR66 - Additional Information - Form of Payment",
    "BAR67": "BAR67 - Additional Tax Information",
    "BMD75": "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76": "BMD76 - Electronic Miscellaneous Document Remarks",
    "BKF81": "BKF81 - Fare Calculation",
    "BCC82": "BCC82 - Additional Card Information",
    "BCC83": "BCC83 - Card Authentication Information",
    "BCX83": "BCX83 - 3DS Authentication and Additional Card Payment Information",
    "BKP84": "BKP84 - Form of Payment",

    # TOTAL RECORDS
    "BOT93": "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94": "BOT94 - Office Totals per Currency Type",
    "BCT95": "BCT95 - Billing Analysis (Cycle) Totals per Currency Type",
    "BFT99": "BFT99 - File Totals per Currency Type",
}

# Records that can occur multiple times within a ticket and should be joined by newline
REPEATABLE_COLS = {
    "BKS31 - Coupon Tax Information",
    "BKS39 - Commission",
    "BKS42 - Tax on Commission",
    "BKS45 - Related Ticket/Document Information",
    "BKS47 - Netting Values",
    "BKI61 - Unticketed Point Information",
    "BKI62 - Additional Itinerary Data",
    "BKI63 - Itinerary Data Segment",
    "BAR67 - Additional Tax Information",
    "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76 - Electronic Miscellaneous Document Remarks",
    "BCC83 - Card Authentication Information",
    "BCX83 - 3DS Authentication and Additional Card Payment Information",
}

TICKET_START_RECORD = "BKT06"

# Value to use when a record is missing for a ticket
NULL_VALUE = "NULL"


# ==========================
# HELPERS
# ==========================

def get_record_id(line: str) -> str:
    """
    Extract record identifier like BKT06, BKS24 etc.
    Based on your sample format: first 3 chars + chars at positions 11-13.
    """
    if len(line) < 13:
        return ""
    return line[0:3] + line[11:13]


def init_ticket_row() -> Dict[str, Union[str, List[str]]]:
    row: Dict[str, Union[str, List[str]]] = {c: NULL_VALUE for c in OUTPUT_COLUMNS}
    for c in REPEATABLE_COLS:
        row[c] = []
    return row


def finalize_ticket_row(row: Dict[str, Union[str, List[str]]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for c in OUTPUT_COLUMNS:
        val = row.get(c, NULL_VALUE)
        if isinstance(val, list):
            out[c] = "\n".join(v.rstrip() for v in val) if val else NULL_VALUE
        else:
            v = str(val).rstrip()
            out[c] = v if v else NULL_VALUE
    return out


# ==========================
# CORE LOGIC
# ==========================

def iter_ticket_rows(lines: Iterable[str]) -> Iterable[Dict[str, str]]:
    current: Dict[str, Union[str, List[str]]] | None = None

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue

        rec_id = get_record_id(line)

        # New ticket starts
        if rec_id == TICKET_START_RECORD:
            if current is not None:
                yield finalize_ticket_row(current)
            current = init_ticket_row()

        # Ignore anything before the first BKT06
        if current is None:
            continue

        col = RECORD_MAP.get(rec_id)
        if not col:
            continue

        if col in REPEATABLE_COLS:
            current[col].append(line)  # type: ignore
        else:
            # keep first occurrence; if you prefer last occurrence, replace with: current[col] = line
            if current[col] == NULL_VALUE:
                current[col] = line

    if current is not None:
        yield finalize_ticket_row(current)


def convert_file(input_path: Path, output_path: Path) -> int:
    count = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()

        with open(input_path, "r", encoding="utf-8", errors="replace") as f:
            for row in iter_ticket_rows(f):
                writer.writerow(row)
                count += 1

    return count


# ==========================
# MAIN
# ==========================

if __name__ == "__main__":
    input_dir = Path(INPUT_FOLDER)

    if not input_dir.exists():
        raise FileNotFoundError(f"{input_dir.resolve()} not found")

    output_dir = Path(OUTPUT_FOLDER)
    output_dir.mkdir(parents=True, exist_ok=True)

    total_tickets = 0

    for file in input_dir.iterdir():
        if file.is_file():
            output_file = output_dir / f"{file.name}.csv"
            written = convert_file(file, output_file)
            total_tickets += written
            print(f"{file.name} -> {written} tickets")

    print("===================================")
    print(f"Total tickets written: {total_tickets}")
    print("===================================")