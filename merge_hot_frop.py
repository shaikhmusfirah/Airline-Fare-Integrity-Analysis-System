import pyodbc

# ==========================
# CONFIG
# ==========================
SQL_SERVER = r".\SQLEXPRESS"
SQL_DATABASE = "PIA_Tickets"

HOT_TABLE = "dbo.hot_further"
FROP_TABLE = "dbo.frop_data"
MERGE_TABLE = "dbo.hot_frop_merged"

CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SQL_SERVER};"
    f"DATABASE={SQL_DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# ==========================
# COLUMN NAMES
# ==========================
# HOT
HOT_TICKET_NO = "TicketNo"
HOT_AGENT_NO = "AgentNo"
HOT_BOOKING_DATE = "BookingDate"          # YYMMDD
HOT_CLASS = "Class"                       # HOT RBD
HOT_BOOKING_CLASS = "BookingClass"        # HOT fare basis
HOT_CURRENCY = "Currency"
HOT_FIRST_ORIGIN = "FirstOrigin"
HOT_FINAL_DESTINATION = "FinalDestination"
HOT_PNR = "PNR"
HOT_NAME = "Name"
HOT_TRANSACTION_CODE = "TransactionCode"
HOT_TRANSACTION_TYPE = "TransactionType"
HOT_BASE_FARE = "BaseFare"

# FROP
FROP_ORIGIN = "origin"
FROP_DESTINATION = "destination"
FROP_RBD = "rbd"
FROP_FARE_CLASS = "fare_class"
FROP_CURRENCY = "currency"
FROP_FIRST_SALE_DATE = "first_sale_date"  # DDMMYY / blank allowed
FROP_LAST_SALE_DATE = "last_sale_date"    # DDMMYY / 999999 allowed
FROP_OW_FARE = "ow_fare"
FROP_RT_FARE = "rt_fare"
FROP_CARRIER = "carrier"
FROP_RULE_NUMBER = "rule_number"
FROP_TARIFF_NUMBER = "tariff_number"
FROP_FARE_TYPE = "fare_type"
FROP_FARE_REFERENCE = "fare_reference"


# ==========================
# CONNECTION
# ==========================
def get_connection():
    return pyodbc.connect(CONN_STR)


# ==========================
# HELPERS
# ==========================
def table_exists(cur, table_name: str) -> bool:
    sql = f"""
    SELECT 1
    FROM INFORMATION_SCHEMA.TABLES
    WHERE TABLE_SCHEMA = PARSENAME('{table_name}', 2)
      AND TABLE_NAME = PARSENAME('{table_name}', 1)
    """
    cur.execute(sql)
    return cur.fetchone() is not None


def column_exists(cur, table_name: str, column_name: str) -> bool:
    sql = f"""
    SELECT 1
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = PARSENAME('{table_name}', 2)
      AND TABLE_NAME = PARSENAME('{table_name}', 1)
      AND COLUMN_NAME = ?
    """
    cur.execute(sql, (column_name,))
    return cur.fetchone() is not None


def validate_required_objects(cur):
    if not table_exists(cur, HOT_TABLE):
        raise RuntimeError(f"Required table not found: {HOT_TABLE}")

    if not table_exists(cur, FROP_TABLE):
        raise RuntimeError(f"Required table not found: {FROP_TABLE}")

    required_hot = [
        HOT_TICKET_NO,
        HOT_AGENT_NO,
        HOT_BOOKING_DATE,
        HOT_CLASS,
        HOT_BOOKING_CLASS,
        HOT_CURRENCY,
        HOT_FIRST_ORIGIN,
        HOT_FINAL_DESTINATION,
        HOT_BASE_FARE,
    ]

    required_frop = [
        FROP_ORIGIN,
        FROP_DESTINATION,
        FROP_RBD,
        FROP_FARE_CLASS,
        FROP_CURRENCY,
        FROP_FIRST_SALE_DATE,
        FROP_LAST_SALE_DATE,
        FROP_OW_FARE,
    ]

    missing = []

    for c in required_hot:
        if not column_exists(cur, HOT_TABLE, c):
            missing.append(f"{HOT_TABLE}.[{c}]")

    for c in required_frop:
        if not column_exists(cur, FROP_TABLE, c):
            missing.append(f"{FROP_TABLE}.[{c}]")

    if missing:
        raise RuntimeError("Missing required columns:\n- " + "\n- ".join(missing))


def create_merge_table(cur):
    sql = f"""
    IF OBJECT_ID('{MERGE_TABLE}', 'U') IS NULL
    BEGIN
        CREATE TABLE {MERGE_TABLE} (
            [merge_id] BIGINT IDENTITY(1,1) PRIMARY KEY,

            -- HOT side
            [TicketNo] NVARCHAR(255) NULL,
            [AgentNo] NVARCHAR(255) NULL,
            [PNR] NVARCHAR(255) NULL,
            [Name] NVARCHAR(255) NULL,
            [BookingDate] DATE NULL,
            [TransactionCode] NVARCHAR(50) NULL,
            [TransactionType] NVARCHAR(50) NULL,
            [BaseFare] NVARCHAR(255) NULL,
            [BaseFareNumeric] FLOAT NULL,
            [HotCurrency] NVARCHAR(50) NULL,
            [HotClass] NVARCHAR(50) NULL,
            [HotBookingClass] NVARCHAR(255) NULL,
            [FirstOrigin] NVARCHAR(50) NULL,
            [FinalDestination] NVARCHAR(50) NULL,

            -- FROP side
            [FropOrigin] NVARCHAR(50) NULL,
            [FropDestination] NVARCHAR(50) NULL,
            [FropRBD] NVARCHAR(50) NULL,
            [FropFareClass] NVARCHAR(255) NULL,
            [FropCurrency] NVARCHAR(50) NULL,
            [FirstSaleDate] DATE NULL,
            [LastSaleDate] DATE NULL,
            [OwFare] FLOAT NULL,
            [RtFare] FLOAT NULL,
            [Carrier] NVARCHAR(50) NULL,
            [RuleNumber] NVARCHAR(50) NULL,
            [TariffNumber] NVARCHAR(50) NULL,
            [FareType] NVARCHAR(50) NULL,
            [FareReference] NVARCHAR(255) NULL,

            -- Comparison output
            [Status] NVARCHAR(20) NULL,
            [Difference] FLOAT NULL,

            [MatchStatus] NVARCHAR(20) NOT NULL DEFAULT 'MATCHED',
            [CreatedAt] DATETIME2 NOT NULL DEFAULT SYSDATETIME()
        );
    END
    """
    cur.execute(sql)

    alter_sqls = [
        f"""
        IF COL_LENGTH('{MERGE_TABLE}', 'BaseFareNumeric') IS NULL
            ALTER TABLE {MERGE_TABLE} ADD [BaseFareNumeric] FLOAT NULL;
        """,
        f"""
        IF COL_LENGTH('{MERGE_TABLE}', 'Status') IS NULL
            ALTER TABLE {MERGE_TABLE} ADD [Status] NVARCHAR(20) NULL;
        """,
        f"""
        IF COL_LENGTH('{MERGE_TABLE}', 'Difference') IS NULL
            ALTER TABLE {MERGE_TABLE} ADD [Difference] FLOAT NULL;
        """,
    ]
    for stmt in alter_sqls:
        cur.execute(stmt)


def create_unique_index(cur):
    sql = f"""
    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes
        WHERE name = 'UX_hot_frop_merged'
          AND object_id = OBJECT_ID('{MERGE_TABLE}')
    )
    BEGIN
        CREATE UNIQUE INDEX UX_hot_frop_merged
        ON {MERGE_TABLE} (
            [TicketNo],
            [AgentNo],
            [BookingDate],
            [HotClass],
            [HotBookingClass],
            [HotCurrency],
            [FirstOrigin],
            [FinalDestination],
            [FropOrigin],
            [FropDestination],
            [FropRBD],
            [FropFareClass],
            [FropCurrency],
            [FirstSaleDate],
            [LastSaleDate]
        );
    END
    """
    cur.execute(sql)


def build_ddmmyy_to_date_sql(field_expr: str) -> str:
    trimmed = f"LTRIM(RTRIM({field_expr}))"
    return f"""
    TRY_CONVERT(
        date,
        RIGHT({trimmed}, 2) +
        SUBSTRING({trimmed}, 3, 2) +
        LEFT({trimmed}, 2),
        12
    )
    """


def build_basefare_numeric_sql(field_expr: str) -> str:
    trimmed = f"LTRIM(RTRIM({field_expr}))"
    return f"TRY_CONVERT(float, NULLIF({trimmed}, ''))"


def build_merge_sql() -> str:
    frop_first_sale_conv = build_ddmmyy_to_date_sql(f"f.[{FROP_FIRST_SALE_DATE}]")
    frop_last_sale_conv = build_ddmmyy_to_date_sql(f"f.[{FROP_LAST_SALE_DATE}]")
    hot_basefare_numeric = build_basefare_numeric_sql(f"h.[{HOT_BASE_FARE}]")

    return f"""
    ;WITH hot_src AS (
        SELECT
            h.[{HOT_TICKET_NO}] AS TicketNo,
            h.[{HOT_AGENT_NO}] AS AgentNo,
            h.[{HOT_PNR}] AS PNR,
            h.[{HOT_NAME}] AS PassengerName,
            TRY_CONVERT(date, h.[{HOT_BOOKING_DATE}], 12) AS BookingDate,
            h.[{HOT_TRANSACTION_CODE}] AS TransactionCode,
            h.[{HOT_TRANSACTION_TYPE}] AS TransactionType,
            h.[{HOT_BASE_FARE}] AS BaseFare,
            {hot_basefare_numeric} AS BaseFareNumeric,
            UPPER(LTRIM(RTRIM(h.[{HOT_CURRENCY}]))) AS HotCurrency,
            UPPER(LTRIM(RTRIM(h.[{HOT_CLASS}]))) AS HotClass,
            UPPER(LTRIM(RTRIM(h.[{HOT_BOOKING_CLASS}]))) AS HotBookingClass,
            UPPER(LTRIM(RTRIM(h.[{HOT_FIRST_ORIGIN}]))) AS FirstOrigin,
            UPPER(LTRIM(RTRIM(h.[{HOT_FINAL_DESTINATION}]))) AS FinalDestination
        FROM {HOT_TABLE} h
        WHERE h.[{HOT_FIRST_ORIGIN}] IS NOT NULL
          AND h.[{HOT_FINAL_DESTINATION}] IS NOT NULL
          AND h.[{HOT_CLASS}] IS NOT NULL
          AND h.[{HOT_BOOKING_CLASS}] IS NOT NULL
          AND h.[{HOT_CURRENCY}] IS NOT NULL
          AND h.[{HOT_BOOKING_DATE}] IS NOT NULL
          AND TRY_CONVERT(date, h.[{HOT_BOOKING_DATE}], 12) IS NOT NULL
    ),
    frop_src AS (
        SELECT
            UPPER(LTRIM(RTRIM(f.[{FROP_ORIGIN}]))) AS FropOrigin,
            UPPER(LTRIM(RTRIM(f.[{FROP_DESTINATION}]))) AS FropDestination,
            UPPER(LTRIM(RTRIM(f.[{FROP_RBD}]))) AS FropRBD,
            UPPER(LTRIM(RTRIM(f.[{FROP_FARE_CLASS}]))) AS FropFareClass,
            UPPER(LTRIM(RTRIM(f.[{FROP_CURRENCY}]))) AS FropCurrency,

            CASE
                WHEN NULLIF(LTRIM(RTRIM(f.[{FROP_FIRST_SALE_DATE}])), '') IS NULL THEN NULL
                ELSE {frop_first_sale_conv}
            END AS FirstSaleDate,

            CASE
                WHEN LTRIM(RTRIM(f.[{FROP_LAST_SALE_DATE}])) = '999999' THEN NULL
                WHEN NULLIF(LTRIM(RTRIM(f.[{FROP_LAST_SALE_DATE}])), '') IS NULL THEN NULL
                ELSE {frop_last_sale_conv}
            END AS LastSaleDate,

            f.[{FROP_OW_FARE}] AS OwFare,
            f.[{FROP_RT_FARE}] AS RtFare,
            f.[{FROP_CARRIER}] AS Carrier,
            f.[{FROP_RULE_NUMBER}] AS RuleNumber,
            f.[{FROP_TARIFF_NUMBER}] AS TariffNumber,
            f.[{FROP_FARE_TYPE}] AS FareType,
            f.[{FROP_FARE_REFERENCE}] AS FareReference
        FROM {FROP_TABLE} f
        WHERE f.[{FROP_ORIGIN}] IS NOT NULL
          AND f.[{FROP_DESTINATION}] IS NOT NULL
          AND f.[{FROP_RBD}] IS NOT NULL
          AND f.[{FROP_FARE_CLASS}] IS NOT NULL
          AND f.[{FROP_CURRENCY}] IS NOT NULL
          AND (
                NULLIF(LTRIM(RTRIM(f.[{FROP_FIRST_SALE_DATE}])), '') IS NULL
                OR {frop_first_sale_conv} IS NOT NULL
              )
          AND (
                LTRIM(RTRIM(f.[{FROP_LAST_SALE_DATE}])) = '999999'
                OR NULLIF(LTRIM(RTRIM(f.[{FROP_LAST_SALE_DATE}])), '') IS NULL
                OR {frop_last_sale_conv} IS NOT NULL
              )
    ),
    candidate_matches AS (
        SELECT
            h.TicketNo,
            h.AgentNo,
            h.PNR,
            h.PassengerName,
            h.BookingDate,
            h.TransactionCode,
            h.TransactionType,
            h.BaseFare,
            h.BaseFareNumeric,
            h.HotCurrency,
            h.HotClass,
            h.HotBookingClass,
            h.FirstOrigin,
            h.FinalDestination,

            f.FropOrigin,
            f.FropDestination,
            f.FropRBD,
            f.FropFareClass,
            f.FropCurrency,
            f.FirstSaleDate,
            f.LastSaleDate,
            f.OwFare,
            f.RtFare,
            f.Carrier,
            f.RuleNumber,
            f.TariffNumber,
            f.FareType,
            f.FareReference,

            CASE
                WHEN h.BaseFareNumeric IS NULL OR f.OwFare IS NULL THEN NULL
                WHEN h.BaseFareNumeric > f.OwFare THEN 'Profit'
                WHEN h.BaseFareNumeric < f.OwFare THEN 'Loss'
                ELSE 'Neutral'
            END AS Status,

            CASE
                WHEN h.BaseFareNumeric IS NULL OR f.OwFare IS NULL THEN NULL
                WHEN h.BaseFareNumeric > f.OwFare THEN h.BaseFareNumeric - f.OwFare
                WHEN h.BaseFareNumeric < f.OwFare THEN -(f.OwFare - h.BaseFareNumeric)
                ELSE 0
            END AS Difference,

            ROW_NUMBER() OVER (
                PARTITION BY
                    h.TicketNo,
                    h.AgentNo,
                    h.BookingDate,
                    h.HotClass,
                    h.HotBookingClass,
                    h.HotCurrency,
                    h.FirstOrigin,
                    h.FinalDestination
                ORDER BY
                    CASE WHEN f.FirstSaleDate IS NULL THEN 1 ELSE 0 END,
                    f.FirstSaleDate DESC,
                    CASE WHEN f.LastSaleDate IS NULL THEN 1 ELSE 0 END,
                    f.LastSaleDate DESC,
                    f.FareReference
            ) AS rn
        FROM hot_src h
        INNER JOIN frop_src f
            ON h.FirstOrigin = f.FropOrigin
           AND h.FinalDestination = f.FropDestination
           AND h.HotClass = f.FropRBD
           AND h.HotBookingClass = f.FropFareClass
           AND h.HotCurrency = f.FropCurrency
           AND (f.FirstSaleDate IS NULL OR h.BookingDate >= f.FirstSaleDate)
           AND (f.LastSaleDate IS NULL OR h.BookingDate <= f.LastSaleDate)
    ),
    best_match AS (
        SELECT *
        FROM candidate_matches
        WHERE rn = 1
    )
    MERGE {MERGE_TABLE} AS tgt
    USING best_match AS src
       ON ISNULL(tgt.[TicketNo], '') = ISNULL(src.TicketNo, '')
      AND ISNULL(tgt.[AgentNo], '') = ISNULL(src.AgentNo, '')
      AND tgt.[BookingDate] = src.BookingDate
      AND ISNULL(tgt.[HotClass], '') = ISNULL(src.HotClass, '')
      AND ISNULL(tgt.[HotBookingClass], '') = ISNULL(src.HotBookingClass, '')
      AND ISNULL(tgt.[HotCurrency], '') = ISNULL(src.HotCurrency, '')
      AND ISNULL(tgt.[FirstOrigin], '') = ISNULL(src.FirstOrigin, '')
      AND ISNULL(tgt.[FinalDestination], '') = ISNULL(src.FinalDestination, '')
      AND ISNULL(tgt.[FropOrigin], '') = ISNULL(src.FropOrigin, '')
      AND ISNULL(tgt.[FropDestination], '') = ISNULL(src.FropDestination, '')
      AND ISNULL(tgt.[FropRBD], '') = ISNULL(src.FropRBD, '')
      AND ISNULL(tgt.[FropFareClass], '') = ISNULL(src.FropFareClass, '')
      AND ISNULL(tgt.[FropCurrency], '') = ISNULL(src.FropCurrency, '')
      AND (
            (tgt.[FirstSaleDate] IS NULL AND src.FirstSaleDate IS NULL)
            OR tgt.[FirstSaleDate] = src.FirstSaleDate
          )
      AND (
            (tgt.[LastSaleDate] IS NULL AND src.LastSaleDate IS NULL)
            OR tgt.[LastSaleDate] = src.LastSaleDate
          )

    WHEN MATCHED THEN
        UPDATE SET
            tgt.[PNR] = src.PNR,
            tgt.[Name] = src.PassengerName,
            tgt.[TransactionCode] = src.TransactionCode,
            tgt.[TransactionType] = src.TransactionType,
            tgt.[BaseFare] = src.BaseFare,
            tgt.[BaseFareNumeric] = src.BaseFareNumeric,
            tgt.[OwFare] = src.OwFare,
            tgt.[RtFare] = src.RtFare,
            tgt.[Carrier] = src.Carrier,
            tgt.[RuleNumber] = src.RuleNumber,
            tgt.[TariffNumber] = src.TariffNumber,
            tgt.[FareType] = src.FareType,
            tgt.[FareReference] = src.FareReference,
            tgt.[Status] = src.Status,
            tgt.[Difference] = src.Difference,
            tgt.[MatchStatus] = 'MATCHED'

    WHEN NOT MATCHED THEN
        INSERT (
            [TicketNo],
            [AgentNo],
            [PNR],
            [Name],
            [BookingDate],
            [TransactionCode],
            [TransactionType],
            [BaseFare],
            [BaseFareNumeric],
            [HotCurrency],
            [HotClass],
            [HotBookingClass],
            [FirstOrigin],
            [FinalDestination],
            [FropOrigin],
            [FropDestination],
            [FropRBD],
            [FropFareClass],
            [FropCurrency],
            [FirstSaleDate],
            [LastSaleDate],
            [OwFare],
            [RtFare],
            [Carrier],
            [RuleNumber],
            [TariffNumber],
            [FareType],
            [FareReference],
            [Status],
            [Difference],
            [MatchStatus]
        )
        VALUES (
            src.TicketNo,
            src.AgentNo,
            src.PNR,
            src.PassengerName,
            src.BookingDate,
            src.TransactionCode,
            src.TransactionType,
            src.BaseFare,
            src.BaseFareNumeric,
            src.HotCurrency,
            src.HotClass,
            src.HotBookingClass,
            src.FirstOrigin,
            src.FinalDestination,
            src.FropOrigin,
            src.FropDestination,
            src.FropRBD,
            src.FropFareClass,
            src.FropCurrency,
            src.FirstSaleDate,
            src.LastSaleDate,
            src.OwFare,
            src.RtFare,
            src.Carrier,
            src.RuleNumber,
            src.TariffNumber,
            src.FareType,
            src.FareReference,
            src.Status,
            src.Difference,
            'MATCHED'
        );
    """


def count_rows(cur, table_name: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {table_name}")
    return cur.fetchone()[0]


def preview_matches(cur, top_n: int = 20):
    sql = f"""
    SELECT TOP {top_n}
        [merge_id],
        [TicketNo],
        [AgentNo],
        [BookingDate],
        [BaseFare],
        [BaseFareNumeric],
        [OwFare],
        [Status],
        [Difference],
        [FirstOrigin],
        [FinalDestination],
        [HotClass],
        [HotBookingClass],
        [FropFareClass]
    FROM {MERGE_TABLE}
    ORDER BY [merge_id] DESC
    """
    cur.execute(sql)
    rows = cur.fetchall()

    if not rows:
        print("No matched rows found.")
        return

    print("\nSample matches:")
    for row in rows:
        print(tuple(row))


def main():
    with get_connection() as conn:
        conn.autocommit = False
        cur = conn.cursor()

        validate_required_objects(cur)
        create_merge_table(cur)
        create_unique_index(cur)

        hot_count = count_rows(cur, HOT_TABLE)
        frop_count = count_rows(cur, FROP_TABLE)

        print(f"HOT rows   : {hot_count}")
        print(f"FROP rows  : {frop_count}")

        merge_sql = build_merge_sql()
        cur.execute(merge_sql)
        conn.commit()

        merged_count = count_rows(cur, MERGE_TABLE)
        print(f"Merged rows: {merged_count}")

        preview_matches(cur, top_n=20)


if __name__ == "__main__":
    main()