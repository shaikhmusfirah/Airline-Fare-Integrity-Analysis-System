import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Union

import pyodbc

# ==========================
# CONFIG
# ==========================
INPUT_FOLDER = "hot_input"

TICKET_START_RECORD = "BKT06"
NULL_VALUE = "NULL"
MAX_SEGMENTS = 8

SQL_SERVER = r".\SQLEXPRESS"
SQL_DATABASE = "PIA_Tickets"

MASTER_CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SQL_SERVER};"
    "DATABASE=master;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

DB_CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SQL_SERVER};"
    f"DATABASE={SQL_DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# --------------------------
# OUTPUT 1 (major classes)
# --------------------------
MAJOR_COLUMNS = [
    "BFH01 - File Header",
    "BCH02 - Billing Analysis Cycle Header",
    "BOH03 - Office Header Reporting Agent",
    "BKT06 - Transaction Header",
    "BKS24 - Ticket Document Identification",
    "BKS30 - STD Document Amounts",
    "BKS31 - Coupon Tax Information",
    "BKS39 - Commission",
    "BKS42 - Tax on Commission",
    "BKS45 - Related Ticket Document Information",
    "BKS46 - Qualifying Issue Information for Sales Transactions",
    "BKS47 - Netting Values",
    "BKI61 - Unticketed Point Information",
    "BKI62 - Additional Itinerary Data",
    "BKI63 - Itinerary Data Segment",
    "BAR64 - Document Amounts",
    "BAR65 - Additional Information Passenger",
    "BAR66 - Additional Information Form of Payment",
    "BAR67 - Additional Tax Information",
    "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76 - Electronic Miscellaneous Document Remarks",
    "BKF81 - Fare Calculation",
    "BCC82 - Additional Card Information",
    "BCC83 - Card Authentication Information",
    "BCX83 - 3DS Authentication and Additional Card Payment Information",
    "BKP84 - Form of Payment",
    "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94 - Office Totals per Currency Type",
    "BCT95 - Billing Analysis Cycle Totals per Currency Type",
    "BFT99 - File Totals per Currency Type",
]

RECORD_MAP_MAJOR = {
    "BFH01": "BFH01 - File Header",
    "BCH02": "BCH02 - Billing Analysis Cycle Header",
    "BOH03": "BOH03 - Office Header Reporting Agent",
    "BKT06": "BKT06 - Transaction Header",
    "BKS24": "BKS24 - Ticket Document Identification",
    "BKS30": "BKS30 - STD Document Amounts",
    "BKS31": "BKS31 - Coupon Tax Information",
    "BKS39": "BKS39 - Commission",
    "BKS42": "BKS42 - Tax on Commission",
    "BKS45": "BKS45 - Related Ticket Document Information",
    "BKS46": "BKS46 - Qualifying Issue Information for Sales Transactions",
    "BKS47": "BKS47 - Netting Values",
    "BKI61": "BKI61 - Unticketed Point Information",
    "BKI62": "BKI62 - Additional Itinerary Data",
    "BKI63": "BKI63 - Itinerary Data Segment",
    "BAR64": "BAR64 - Document Amounts",
    "BAR65": "BAR65 - Additional Information Passenger",
    "BAR66": "BAR66 - Additional Information Form of Payment",
    "BAR67": "BAR67 - Additional Tax Information",
    "BMD75": "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76": "BMD76 - Electronic Miscellaneous Document Remarks",
    "BKF81": "BKF81 - Fare Calculation",
    "BCC82": "BCC82 - Additional Card Information",
    "BCC83": "BCC83 - Card Authentication Information",
    "BCX83": "BCX83 - 3DS Authentication and Additional Card Payment Information",
    "BKP84": "BKP84 - Form of Payment",
    "BOT93": "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94": "BOT94 - Office Totals per Currency Type",
    "BCT95": "BCT95 - Billing Analysis Cycle Totals per Currency Type",
    "BFT99": "BFT99 - File Totals per Currency Type",
}

REPEATABLE_MAJOR = {
    "BKT06 - Transaction Header",
    "BKS24 - Ticket Document Identification",
    "BKS30 - STD Document Amounts",
    "BKS31 - Coupon Tax Information",
    "BKS39 - Commission",
    "BKS42 - Tax on Commission",
    "BKS45 - Related Ticket Document Information",
    "BKS46 - Qualifying Issue Information for Sales Transactions",
    "BKS47 - Netting Values",
    "BKI61 - Unticketed Point Information",
    "BKI62 - Additional Itinerary Data",
    "BKI63 - Itinerary Data Segment",
    "BAR64 - Document Amounts",
    "BAR65 - Additional Information Passenger",
    "BAR66 - Additional Information Form of Payment",
    "BAR67 - Additional Tax Information",
    "BMD75 - Electronic Miscellaneous Document Coupon Detail",
    "BMD76 - Electronic Miscellaneous Document Remarks",
    "BKF81 - Fare Calculation",
    "BCC82 - Additional Card Information",
    "BCC83 - Card Authentication Information",
    "BCX83 - 3DS Authentication and Additional Card Payment Information",
    "BKP84 - Form of Payment",
    "BOT93 - Office Subtotals per Transaction Code and Currency Type",
    "BOT94 - Office Totals per Currency Type",
    "BCT95 - Billing Analysis Cycle Totals per Currency Type",
    "BFT99 - File Totals per Currency Type",
}

HEADER_RECORDS = ["BFH01", "BCH02", "BOH03"]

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
    "Class",
    "BookingClass",
    "Name",
    "FirstOrigin",
    "FinalDestination",
]

for seg_no in range(1, MAX_SEGMENTS + 1):
    FURTHER_COLUMNS.extend([
        f"Seg{seg_no}Origin",
        f"Seg{seg_no}Destination",
        f"Seg{seg_no}DepartureDate",
        f"Seg{seg_no}Class",
        f"Seg{seg_no}BookingClass",
    ])


# ==========================
# SQL HELPERS
# ==========================
def get_master_connection():
    return pyodbc.connect(MASTER_CONN_STR, autocommit=True)


def get_db_connection():
    return pyodbc.connect(DB_CONN_STR)


def clean_value(v):
    if v == NULL_VALUE:
        return None
    return v


def ensure_database():
    sql = f"""
    IF DB_ID(N'{SQL_DATABASE}') IS NULL
        CREATE DATABASE [{SQL_DATABASE}];
    """
    with get_master_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql)


def ensure_hot_major_table():
    column_defs = ",\n        ".join(f"[{c}] NVARCHAR(MAX) NULL" for c in MAJOR_COLUMNS)
    sql = f"""
    IF OBJECT_ID('dbo.hot_major', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.hot_major (
            [id] INT IDENTITY(1,1) PRIMARY KEY,
            {column_defs}
        );
    END
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql)
        conn.commit()


def ensure_hot_further_table():
    defs = []
    for c in FURTHER_COLUMNS:
        if c == "SegmentsCount":
            defs.append(f"[{c}] INT NULL")
        else:
            defs.append(f"[{c}] NVARCHAR(255) NULL")

    column_defs = ",\n        ".join(defs)

    sql = f"""
    IF OBJECT_ID('dbo.hot_further', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.hot_further (
            [id] INT IDENTITY(1,1) PRIMARY KEY,
            {column_defs}
        );
    END
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql)
        conn.commit()


def ensure_sql_objects():
    ensure_database()
    ensure_hot_major_table()
    ensure_hot_further_table()


def insert_hot_major(rows: List[Dict[str, str]]) -> int:
    if not rows:
        return 0

    columns = MAJOR_COLUMNS
    col_sql = ", ".join(f"[{c}]" for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO dbo.hot_major ({col_sql}) VALUES ({placeholders})"

    data = []
    for row in rows:
        data.append(tuple(clean_value(row.get(c)) for c in columns))

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.fast_executemany = True
        cursor.executemany(sql, data)
        conn.commit()

    return len(data)


def insert_hot_further(rows: List[Dict[str, str]]) -> int:
    if not rows:
        return 0

    columns = FURTHER_COLUMNS
    col_sql = ", ".join(f"[{c}]" for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO dbo.hot_further ({col_sql}) VALUES ({placeholders})"

    data = []
    for row in rows:
        values = []
        for c in columns:
            val = clean_value(row.get(c))
            if c == "SegmentsCount" and val not in (None, ""):
                val = int(val)
            values.append(val)
        data.append(tuple(values))

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.fast_executemany = True
        cursor.executemany(sql, data)
        conn.commit()

    return len(data)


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


def excel_text(value: str) -> str:
    v = (value or "").strip()
    return v if v else NULL_VALUE


# ==========================
# MAJOR CLASSES
# ==========================
def init_major_row(header_cache: Dict[str, str]) -> Dict[str, Union[str, List[str]]]:
    row: Dict[str, Union[str, List[str]]] = {c: NULL_VALUE for c in MAJOR_COLUMNS}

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
    header_cache: Dict[str, str] = {
        RECORD_MAP_MAJOR[r]: NULL_VALUE
        for r in HEADER_RECORDS
        if r in RECORD_MAP_MAJOR
    }
    current: Optional[Dict[str, Union[str, List[str]]]] = None

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue

        rec_id = get_record_id(line)

        if rec_id in HEADER_RECORDS:
            col = RECORD_MAP_MAJOR.get(rec_id)
            if col:
                header_cache[col] = line
            continue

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
            current[col].append(line)
        else:
            if current[col] == NULL_VALUE:
                current[col] = line

    if current is not None:
        yield finalize_major_row(current)


# ==========================
# FURTHER CLASSES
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


def parse_bar64(line: str) -> Dict[str, str]:
    fare_field = line[40:53] if len(line) >= 53 else ""
    match = re.search(r"([A-Z]{3})\s*([0-9]+(?:\.[0-9]+)?)", fare_field)
    if match:
        return {
            "CURR": match.group(1).strip(),
            "FARE": match.group(2).strip(),
        }
    return {"CURR": "", "FARE": ""}


def parse_bar65(line: str) -> Dict[str, str]:
    return {
        "PXNM": fw(line, 41, 49).strip(),
        "PXTP": fw(line, 126, 3).strip(),
    }


def parse_bki63(line: str) -> Dict[str, str]:
    return {
        "ORAC": fw(line, 53, 5).strip(),
        "DSTC": fw(line, 58, 5).strip(),
        "RBKD": fw(line, 72, 2).strip(),
        "FTDA": fw(line, 74, 7).strip(),
        "FBTD": fw(line, 91, 15).strip(),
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

    for seg in bki63_list:
        dst = (seg.get("DSTC") or "").strip()
        if dst:
            seq.append(dst)

    norm: List[str] = []
    for city in seq:
        if not norm or norm[-1] != city:
            norm.append(city)

    route = "-".join(x for x in norm if x)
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
    return {
        "bks24": None,
        "bks30": None,
        "bar64": None,
        "bar65": None,
        "bki63": [],
        "bki62": [],
    }


def add_segment_columns(out: Dict[str, str], bki63_list: List[Dict[str, str]]) -> None:
    for seg_no in range(1, MAX_SEGMENTS + 1):
        seg_key_prefix = f"Seg{seg_no}"
        if seg_no <= len(bki63_list):
            seg = bki63_list[seg_no - 1]
            out[f"{seg_key_prefix}Origin"] = (seg.get("ORAC") or "").strip() or NULL_VALUE
            out[f"{seg_key_prefix}Destination"] = (seg.get("DSTC") or "").strip() or NULL_VALUE
            out[f"{seg_key_prefix}DepartureDate"] = (seg.get("FTDA") or "").strip() or NULL_VALUE
            out[f"{seg_key_prefix}Class"] = (seg.get("RBKD") or "").strip() or NULL_VALUE
            out[f"{seg_key_prefix}BookingClass"] = (seg.get("FBTD") or "").strip() or NULL_VALUE
        else:
            out[f"{seg_key_prefix}Origin"] = NULL_VALUE
            out[f"{seg_key_prefix}Destination"] = NULL_VALUE
            out[f"{seg_key_prefix}DepartureDate"] = NULL_VALUE
            out[f"{seg_key_prefix}Class"] = NULL_VALUE
            out[f"{seg_key_prefix}BookingClass"] = NULL_VALUE


def finalize_further_row(state: Dict[str, object]) -> Dict[str, str]:
    bks24 = state.get("bks24") or {}
    bks30 = state.get("bks30") or {}
    bar64 = state.get("bar64") or {}
    bar65 = state.get("bar65") or {}
    bki63_list: List[Dict[str, str]] = state.get("bki63") or []
    bki62_list: List[Dict[str, str]] = state.get("bki62") or []

    segs = len(bki63_list)
    route = build_route(bki63_list)
    trip_type = classify_trip(route, segs)

    first_dep = bki63_list[0].get("FTDA", "").strip() if bki63_list else ""
    travel_class = bki63_list[0].get("RBKD", "").strip() if bki63_list else ""
    booking_class = bki63_list[0].get("FBTD", "").strip() if bki63_list else ""
    first_origin = bki63_list[0].get("ORAC", "").strip() if bki63_list else ""
    final_destination = bki63_list[-1].get("DSTC", "").strip() if bki63_list else ""
    last_arr = bki62_list[-1].get("FTAD", "").strip() if bki62_list else ""
    trnc = (bks24.get("TRNC") or "").strip()

    base_fare = (bar64.get("FARE") or "").strip()
    currency = (bar64.get("CURR") or "").strip()

    if not base_fare:
        base_fare = (bks30.get("COBL") or "").strip()

    if not currency:
        currency = (bks30.get("CUTP") or "").strip()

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
        "BaseFare": base_fare or NULL_VALUE,
        "Currency": currency or NULL_VALUE,
        "Class": travel_class or NULL_VALUE,
        "BookingClass": booking_class or NULL_VALUE,
        "Name": (bar65.get("PXNM") or "").strip() or NULL_VALUE,
        "FirstOrigin": first_origin or NULL_VALUE,
        "FinalDestination": final_destination or NULL_VALUE,
    }

    add_segment_columns(out, bki63_list)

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
        elif rec_id == "BAR64":
            current["bar64"] = parse_bar64(line)
        elif rec_id == "BAR65":
            current["bar65"] = parse_bar65(line)
        elif rec_id == "BKI63":
            current["bki63"].append(parse_bki63(line))
        elif rec_id == "BKI62":
            current["bki62"].append(parse_bki62(line))

    if current is not None:
        yield finalize_further_row(current)


# ==========================
# FILE CONVERSION
# ==========================
def convert_one_input_file(input_path: Path) -> Dict[str, int]:
    with open(input_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    major_rows = list(iter_major_rows(lines))
    further_rows = list(iter_further_rows(lines))

    inserted_major = insert_hot_major(major_rows)
    inserted_further = insert_hot_further(further_rows)

    print(
        f"{input_path.name} -> "
        f"major sql: {inserted_major} | "
        f"further sql: {inserted_further}"
    )

    return {"major": inserted_major, "further": inserted_further}


def main() -> None:
    input_dir = Path(INPUT_FOLDER)
    if not input_dir.exists():
        raise FileNotFoundError(f"{input_dir.resolve()} not found")

    ensure_sql_objects()

    total_major = 0
    total_further = 0

    for fp in input_dir.iterdir():
        if not fp.is_file():
            continue

        counts = convert_one_input_file(fp)
        total_major += counts["major"]
        total_further += counts["further"]

    print("===================================")
    print(f"Total tickets uploaded (major):   {total_major}")
    print(f"Total tickets uploaded (further): {total_further}")
    print("===================================")


if __name__ == "__main__":
    main()