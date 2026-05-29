import pyodbc
from pathlib import Path

# --------------------------------
# CONFIG
# --------------------------------

INPUT_FOLDER = "frop_input"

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

# --------------------------------
# CREATE DATABASE IF NOT EXISTS
# --------------------------------

master_conn = pyodbc.connect(MASTER_CONN_STR)
master_conn.autocommit = True
master_cursor = master_conn.cursor()

master_cursor.execute(f"""
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = '{SQL_DATABASE}')
BEGIN
    CREATE DATABASE [{SQL_DATABASE}]
END
""")

master_conn.close()

# --------------------------------
# CONNECT TO DATABASE
# --------------------------------

conn = pyodbc.connect(DB_CONN_STR)
cur = conn.cursor()
cur.fast_executemany = True

# --------------------------------
# CREATE TABLE
# --------------------------------

cur.execute("""
IF OBJECT_ID('dbo.frop_data', 'U') IS NULL
CREATE TABLE dbo.frop_data (

[date] VARCHAR(10),
[time] VARCHAR(10),
[record_count] VARCHAR(20),
[version] VARCHAR(10),

[origin] VARCHAR(5),
[destination] VARCHAR(5),
[fare_class] VARCHAR(20),

[ow_fare] FLOAT,
[rt_fare] FLOAT,

[fare_tag] VARCHAR(10),
[min_stay] VARCHAR(10),
[max_stay] VARCHAR(10),

[poa_first] VARCHAR(10),
[poa_last] VARCHAR(10),
[poa_each_trip] VARCHAR(2),
[rbd] VARCHAR(5),

[rout_flag] VARCHAR(2),
[routing_number] VARCHAR(10),
[rule_number] VARCHAR(10),

[first_travel_date] VARCHAR(10),
[first_sale_date] VARCHAR(10),

[child_discount] VARCHAR(10),
[spec_construct] VARCHAR(2),

[global_indicator] VARCHAR(5),
[carrier] VARCHAR(5),
[currency] VARCHAR(5),

[travel_end_date] VARCHAR(10),
[last_sale_date] VARCHAR(10),

[tariff_number] VARCHAR(10),

[public_private] VARCHAR(2),
[fare_type] VARCHAR(10),

[dow_outbound] VARCHAR(10),
[dow_inbound] VARCHAR(10),

[advance_purchase] VARCHAR(10),
[fare_reference] VARCHAR(20)

)
""")

conn.commit()

# --------------------------------
# HELPERS
# --------------------------------

def parse_header(line):
    return (
        line[2:10].strip(),
        line[10:16].strip(),
        line[16:30].strip(),
        line[30:34].strip()
    )


def determine_tag(ow, rt):
    if ow and rt:
        return "Tag1"
    elif rt and not ow:
        return "Tag2"
    elif ow and not rt:
        return "Tag3"
    else:
        return ""


def parse_record(line, header):
    ow_raw = line[14:26].strip()
    rt_raw = line[26:38].strip()

    ow_fare = float(ow_raw) / 1000 if ow_raw else None
    rt_fare = float(rt_raw) / 1000 if rt_raw else None

    min_stay = line[41:45].strip()

    max_stay = line[45:49].strip()
    if max_stay == "":
        max_stay = "12M"

    return (
        header[0], header[1], header[2], header[3],

        line[0:3].strip(),
        line[3:6].strip(),
        line[6:14].strip(),

        ow_fare,
        rt_fare,

        determine_tag(ow_raw, rt_raw),

        min_stay,
        max_stay,

        line[49:55].strip(),
        line[56:62].strip(),
        line[62:63].strip(),
        line[63:64].strip(),

        line[64:65].strip(),
        line[65:69].strip(),
        line[69:74].strip(),

        line[74:80].strip(),
        line[80:86].strip(),

        line[86:92].strip(),
        line[92:93].strip(),

        line[93:95].strip(),
        line[95:98].strip(),
        line[98:101].strip(),

        line[101:107].strip(),
        line[107:113].strip(),

        line[113:118].strip(),

        line[118:119].strip(),
        line[120:123].strip(),

        line[123:130].strip(),
        line[130:137].strip(),

        line[138:142].strip(),
        line[142:148].strip()
    )


# --------------------------------
# DYNAMIC INSERT QUERY
# --------------------------------

columns = [
    "date", "time", "record_count", "version",
    "origin", "destination", "fare_class",
    "ow_fare", "rt_fare",
    "fare_tag", "min_stay", "max_stay",
    "poa_first", "poa_last", "poa_each_trip", "rbd",
    "rout_flag", "routing_number", "rule_number",
    "first_travel_date", "first_sale_date",
    "child_discount", "spec_construct",
    "global_indicator", "carrier", "currency",
    "travel_end_date", "last_sale_date",
    "tariff_number",
    "public_private", "fare_type",
    "dow_outbound", "dow_inbound",
    "advance_purchase", "fare_reference"
]

placeholders = ",".join(["?"] * len(columns))

insert_query = f"""
INSERT INTO dbo.frop_data ({",".join(f'[{c}]' for c in columns)})
VALUES ({placeholders})
"""

# --------------------------------
# LOAD FILES FROM FOLDER
# --------------------------------

batch_size = 5000
total = 0

input_path = Path(INPUT_FOLDER)

if not input_path.exists():
    raise FileNotFoundError(f"Folder not found: {input_path.resolve()}")

for file_path in input_path.iterdir():
    if not file_path.is_file():
        continue

    rows = []

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        header_line = f.readline()
        if not header_line:
            continue

        header = parse_header(header_line)

        for line in f:
            if not line.strip():
                continue

            rows.append(parse_record(line, header))
            total += 1

            if len(rows) >= batch_size:
                cur.executemany(insert_query, rows)
                conn.commit()
                print(f"{total} rows inserted...")
                rows = []

        if rows:
            cur.executemany(insert_query, rows)
            conn.commit()

# --------------------------------
# DONE
# --------------------------------

conn.close()

print(f"\nDONE: {total} rows loaded into SQL Server!")