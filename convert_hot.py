import csv
import os
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Union

# ==========================
# CONFIG
# ==========================
INPUT_FOLDER = "input_txts"
OUTPUT_FOLDER = "output_csvs"

TICKET_START_RECORD = "BKT06"
NULL_VALUE = "NULL"

# --------------------------
# OUTPUT 1 (major classes)
# --------------------------
MAJOR_COLUMNS = [
    # HEADER RECORDS (captured if present before first ticket; carried into each ticket row)
    "BFH01 - File Header",
    "BCH02 - Billing Analysis (Cycle) Header",
    "BOH03 - Office Header (Reporting Agent)",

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

    # TOTAL RECORDS
    "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94 - Office Totals per Currency Type",
    "BCT95 - Billing Analysis (Cycle) Totals per Currency Type",
    "BFT99 - File Totals per Currency Type",
]

RECORD_MAP_MAJOR = {
    # HEADER RECORDS
    "BFH01": "BFH01 - File Header",
    "BCH02": "BCH02 - Billing Analysis (Cycle) Header",
    "BOH03": "BOH03 - Office Header (Reporting Agent)",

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

REPEATABLE_MAJOR = {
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

HEADER_RECORDS = ["BFH01", "BCH02", "BOH03"]  # carried into each ticket


# --------------------------
# OUTPUT 2 (further classes)
# --------------------------
FURTHER_COLUMNS = [
    "TicketNo",
    "AgentNo",
    "PassengerType",
    "PNR",
    "BookingDate",
    "FirstDepartureDate",
    "LastArrivalDate",
    "TripType",
    "TripRoute",
    "SegmentsCount",
    "TransactionCode",
    "TransactionType",
    "BaseFare",
    "Currency",
    "CabinClass",
    "BookingClassCode",
    "Name",
]

# ==========================
# COMMON HELPERS
# ==========================
def get_record_id(line: str) -> str:
    if len(line) < 13:
        return ""
    return line[0:3] + line[11:13]


def fw(line: str, start_pos_1idx: int, length: int) -> str:
    i0 = start_pos_1idx - 1
    i1 = i0 + length
    if i0 < 0 or i0 >= len(line):
        return ""
    return line[i0:i1]


def safe_write_csv(rows: Iterable[Dict[str, str]], fieldnames: List[str], output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    count = 0

    with open(tmp_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)
            count += 1

    try:
        os.replace(tmp_path, output_path)
    except PermissionError:
        fallback = output_path.with_name(output_path.name + ".new.csv")
        os.replace(tmp_path, fallback)
        print(f"[WARN] Could not overwrite (file open?). Wrote instead: {fallback}")

    return count


# ==========================
# MAJOR CLASSES (OUTPUT 1)
# ==========================
def init_major_row(header_cache: Dict[str, str]) -> Dict[str, Union[str, List[str]]]:
    row: Dict[str, Union[str, List[str]]] = {c: NULL_VALUE for c in MAJOR_COLUMNS}

    # carry header values into each ticket
    for rid in HEADER_RECORDS:
        col = RECORD_MAP_MAJOR.get(rid)
        if col:
            row[col] = header_cache.get(col, NULL_VALUE)

    for c in REPEATABLE_MAJOR:
        row[c] = []
    return row


def finalize_major_row(row: Dict[str, Union[str, List[str]]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for c in MAJOR_COLUMNS:
        val = row.get(c, NULL_VALUE)
        if isinstance(val, list):
            out[c] = "\n".join(v.rstrip() for v in val) if val else NULL_VALUE
        else:
            v = str(val).rstrip()
            out[c] = v if v else NULL_VALUE
    return out


def iter_major_rows(lines: Iterable[str]) -> Iterable[Dict[str, str]]:
    header_cache: Dict[str, str] = {RECORD_MAP_MAJOR[r]: NULL_VALUE for r in HEADER_RECORDS if r in RECORD_MAP_MAJOR}

    current: Optional[Dict[str, Union[str, List[str]]]] = None

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue

        rec_id = get_record_id(line)

        # capture header records before first ticket (and also if they appear later)
        if rec_id in HEADER_RECORDS:
            col = RECORD_MAP_MAJOR.get(rec_id)
            if col:
                header_cache[col] = line
            continue

        # new ticket
        if rec_id == TICKET_START_RECORD:
            if current is not None:
                yield finalize_major_row(current)
            current = init_major_row(header_cache)

        if current is None:
            continue

        col = RECORD_MAP_MAJOR.get(rec_id)
        if not col:
            continue

        if col in REPEATABLE_MAJOR:
            current[col].append(line)  # type: ignore
        else:
            if current[col] == NULL_VALUE:
                current[col] = line

    if current is not None:
        yield finalize_major_row(current)


# ==========================
# FURTHER CLASSES (OUTPUT 2)
# ==========================
def parse_bks24(line: str) -> Dict[str, str]:
    return {
        "DAIS": fw(line, 14, 6).strip(),
        "TDNR": fw(line, 26, 14).strip(),
        "AGTN": fw(line, 48, 8).strip(),
        "PNRR": fw(line, 86, 13).strip(),
        "TRNC": fw(line, 72, 4).strip(),
    }


def parse_bks30(line: str) -> Dict[str, str]:
    return {
        "COBL": fw(line, 41, 11).strip(),
        "CUTP": fw(line, 133, 4).strip(),
    }


def parse_bar65(line: str) -> Dict[str, str]:
    return {
        "PXNM": fw(line, 41, 49).strip(),
        "PXTP": fw(line, 126, 3).strip(),
    }


def parse_bki63(line: str) -> Dict[str, str]:
    return {
        "ORAC": fw(line, 53, 5).strip(),
        "DSTC": fw(line, 58, 5).strip(),
        "CABI": fw(line, 66, 1).strip(),
        "RBKD": fw(line, 72, 2).strip(),
        "FTDA": fw(line, 74, 7).strip(),
    }


def parse_bki62(line: str) -> Dict[str, str]:
    return {
        "FTAD": fw(line, 69, 7).strip(),
    }


def build_route(bki63_list: List[Dict[str, str]]) -> str:
    if not bki63_list:
        return NULL_VALUE
    seq: List[str] = []
    first_or = (bki63_list[0].get("ORAC") or "").strip()
    if first_or:
        seq.append(first_or)
    for s in bki63_list:
        dst = (s.get("DSTC") or "").strip()
        if dst:
            seq.append(dst)
    # remove consecutive duplicates
    norm: List[str] = []
    for c in seq:
        if not norm or norm[-1] != c:
            norm.append(c)
    route = "-".join([x for x in norm if x])
    return route if route else NULL_VALUE


def classify_trip(route: str, segs: int) -> str:
    if route == NULL_VALUE or segs <= 0:
        return "Other"
    cities = [c for c in route.split("-") if c]
    if len(cities) < 2:
        return "Other"
    origin = cities[0]
    final = cities[-1]
    if segs == 1 and final != origin:
        return "Single"
    if final == origin and segs == 2:
        return "Return"
    if final == origin and segs > 2:
        return "Round"
    if segs > 1 and final != origin:
        return "Multi"
    return "Other"


def classify_transaction(trnc: str) -> str:
    t = (trnc or "").upper().strip()
    if not t:
        return "Other"
    if "EX" in t:
        return "Exchange"
    if "RF" in t or "RD" in t or t.startswith("R"):
        return "Refund"
    if "CX" in t or "CAN" in t:
        return "Cancel"
    return "Sale"


def init_further_state() -> Dict[str, object]:
    return {"bks24": None, "bks30": None, "bar65": None, "bki63": [], "bki62": []}


def finalize_further_row(state: Dict[str, object]) -> Dict[str, str]:
    bks24 = state.get("bks24") or {}
    bks30 = state.get("bks30") or {}
    bar65 = state.get("bar65") or {}
    bki63_list: List[Dict[str, str]] = state.get("bki63") or []
    bki62_list: List[Dict[str, str]] = state.get("bki62") or []

    segs = len(bki63_list)
    route = build_route(bki63_list)
    trip_type = classify_trip(route, segs)

    first_dep = bki63_list[0].get("FTDA", "").strip() if bki63_list else ""
    cabin = bki63_list[0].get("CABI", "").strip() if bki63_list else ""
    rbkd = bki63_list[0].get("RBKD", "").strip() if bki63_list else ""

    last_arr = bki62_list[-1].get("FTAD", "").strip() if bki62_list else ""

    trnc = (bks24.get("TRNC") or "").strip()

    out = {
        "TicketNo": (bks24.get("TDNR") or "").strip() or NULL_VALUE,
        "AgentNo": (bks24.get("AGTN") or "").strip() or NULL_VALUE,
        "PassengerType": (bar65.get("PXTP") or "").strip() or "ADT",
        "PNR": (bks24.get("PNRR") or "").strip() or NULL_VALUE,
        "BookingDate": (bks24.get("DAIS") or "").strip() or NULL_VALUE,
        "FirstDepartureDate": first_dep or NULL_VALUE,
        "LastArrivalDate": last_arr or NULL_VALUE,
        "TripType": trip_type,
        "TripRoute": route,
        "SegmentsCount": str(segs),
        "TransactionCode": trnc or NULL_VALUE,
        "TransactionType": classify_transaction(trnc),
        "BaseFare": (bks30.get("COBL") or "").strip() or NULL_VALUE,
        "Currency": (bks30.get("CUTP") or "").strip() or NULL_VALUE,
        "CabinClass": cabin or NULL_VALUE,
        "BookingClassCode": rbkd or NULL_VALUE,
        "Name": (bar65.get("PXNM") or "").strip() or NULL_VALUE,
    }
    for c in FURTHER_COLUMNS:
        out.setdefault(c, NULL_VALUE)
    return out


def iter_further_rows(lines: Iterable[str]) -> Iterable[Dict[str, str]]:
    current: Optional[Dict[str, object]] = None

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue

        rec_id = get_record_id(line)

        if rec_id == TICKET_START_RECORD:
            if current is not None:
                yield finalize_further_row(current)
            current = init_further_state()

        if current is None:
            continue

        if rec_id == "BKS24":
            current["bks24"] = parse_bks24(line)
        elif rec_id == "BKS30":
            current["bks30"] = parse_bks30(line)
        elif rec_id == "BAR65":
            current["bar65"] = parse_bar65(line)
        elif rec_id == "BKI63":
            current["bki63"].append(parse_bki63(line))  # type: ignore
        elif rec_id == "BKI62":
            current["bki62"].append(parse_bki62(line))  # type: ignore

    if current is not None:
        yield finalize_further_row(current)


# ==========================
# FILE CONVERSION (BOTH OUTPUTS)
# ==========================
def major_out_name(input_file: Path) -> str:
    return f"{input_file.name}_major_classes.csv"


def further_out_name(input_file: Path) -> str:
    return f"{input_file.name}_further_classes.csv"


def convert_one_input_file(input_path: Path, output_dir: Path) -> Dict[str, int]:
    # Read once into memory (safe for your sizes; if needed later we can stream twice)
    with open(input_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    major_path = output_dir / major_out_name(input_path)
    further_path = output_dir / further_out_name(input_path)

    major_count = safe_write_csv(iter_major_rows(lines), MAJOR_COLUMNS, major_path)
    further_count = safe_write_csv(iter_further_rows(lines), FURTHER_COLUMNS, further_path)

    return {"major": major_count, "further": further_count}


def main() -> None:
    input_dir = Path(INPUT_FOLDER)
    if not input_dir.exists():
        raise FileNotFoundError(f"{input_dir.resolve()} not found")

    output_dir = Path(OUTPUT_FOLDER)
    output_dir.mkdir(parents=True, exist_ok=True)

    total_major = 0
    total_further = 0

    for fp in input_dir.iterdir():
        if not fp.is_file():
            continue

        counts = convert_one_input_file(fp, output_dir)
        total_major += counts["major"]
        total_further += counts["further"]

        print(f"{fp.name} -> major: {counts['major']} | further: {counts['further']}")

    print("===================================")
    print(f"Total tickets written (major):   {total_major}")
    print(f"Total tickets written (further): {total_further}")
    print("===================================")


if __name__ == "__main__":
    main()