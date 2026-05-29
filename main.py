import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Optional

import pandas as pd
import pyodbc
import streamlit as st

# ==========================
# CONFIG
# ==========================
SQL_SERVER = r".\SQLEXPRESS"
SQL_DATABASE = "PIA_Tickets"

HOT_RAW_DIR = Path("hot_input")
FROP_RAW_DIR = Path("frop_input")

# Set these to your actual script filenames
HOT_SCRIPT = "hot.py"
FROP_SCRIPT = "frop.py"
MERGE_SCRIPT = "merge_hot_frop.py"

CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SQL_SERVER};"
    f"DATABASE={SQL_DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

TABLE_OPTIONS = {
    "Reconciled Data": "dbo.hot_frop_merged",
    "HOT Further": "dbo.hot_further",
    "FROP Data": "dbo.frop_data",
}


# ==========================
# APP SETUP
# ==========================
st.set_page_config(page_title="PIA Fare Integrity Analysis System", layout="wide")
st.title("PIA Fare Integrity Analysis System")


# ==========================
# HELPERS
# ==========================
def get_connection():
    return pyodbc.connect(CONN_STR)


def run_select_df(sql: str, params=None) -> pd.DataFrame:
    params = params or []
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description]
        return pd.DataFrame.from_records(rows, columns=cols)


@st.cache_data(show_spinner=False, ttl=30)
def get_table_columns(table_name: str) -> list[str]:
    sql = """
    SELECT COLUMN_NAME
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = PARSENAME(?, 2)
      AND TABLE_NAME = PARSENAME(?, 1)
    ORDER BY ORDINAL_POSITION
    """
    df = run_select_df(sql, [table_name, table_name])
    if df.empty:
        return []
    return df["COLUMN_NAME"].tolist()


@st.cache_data(show_spinner=False, ttl=30)
def get_table_count(table_name: str) -> int:
    df = run_select_df(f"SELECT COUNT(*) AS cnt FROM {table_name}")
    return int(df.iloc[0]["cnt"])


@st.cache_data(show_spinner=False, ttl=30)
def get_reconciliation_summary() -> pd.DataFrame:
    rows = []
    for label, table_name in TABLE_OPTIONS.items():
        try:
            rows.append({"Table": label, "Rows": get_table_count(table_name)})
        except Exception:
            rows.append({"Table": label, "Rows": 0})
    return pd.DataFrame(rows)


def find_date_column(cols: list[str]) -> Optional[str]:
    preferred = [
        "BookingDate",
        "date",
        "CreatedAt",
        "FirstSaleDate",
        "first_sale_date",
    ]
    for c in preferred:
        if c in cols:
            return c
    return None


def build_order_clause(table_name: str, cols: list[str]) -> str:
    if table_name == "dbo.hot_frop_merged" and "merge_id" in cols:
        return " ORDER BY [merge_id] ASC"
    if table_name == "dbo.hot_further" and "id" in cols:
        return " ORDER BY [id] ASC"
    return ""


@st.cache_data(show_spinner=False, ttl=30)
def load_table_data(
    table_name: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 5000,
) -> pd.DataFrame:
    cols = get_table_columns(table_name)
    if not cols:
        return pd.DataFrame()

    date_col = find_date_column(cols)

    sql = f"SELECT TOP {limit} * FROM {table_name}"
    params = []

    if start_date and end_date and date_col:
        sql += f" WHERE TRY_CONVERT(date, [{date_col}]) BETWEEN ? AND ?"
        params.extend([start_date, end_date])

    sql += build_order_clause(table_name, cols)

    df = run_select_df(sql, params)

    # Keep FROP unsorted; order only where sequence columns exist
    if table_name == "dbo.hot_frop_merged" and "merge_id" in df.columns:
        df = df.sort_values("merge_id", ascending=True).reset_index(drop=True)
    elif table_name == "dbo.hot_further" and "id" in df.columns:
        df = df.sort_values("id", ascending=True).reset_index(drop=True)

    return df


@st.cache_data(show_spinner=False, ttl=30)
def get_reconciled_export(start_date: Optional[date], end_date: Optional[date]) -> pd.DataFrame:
    table_name = "dbo.hot_frop_merged"
    cols = get_table_columns(table_name)
    if not cols:
        return pd.DataFrame()

    sql = f"SELECT * FROM {table_name}"
    params = []

    if start_date and end_date and "BookingDate" in cols:
        sql += " WHERE [BookingDate] BETWEEN ? AND ?"
        params.extend([start_date, end_date])

    if "merge_id" in cols:
        sql += " ORDER BY [merge_id] ASC"

    df = run_select_df(sql, params)
    if "merge_id" in df.columns:
        df = df.sort_values("merge_id", ascending=True).reset_index(drop=True)
    return df


def clear_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    for item in path.iterdir():
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)


def save_uploaded_files(files, target_dir: Path):
    target_dir.mkdir(parents=True, exist_ok=True)
    for uploaded in files:
        out_path = target_dir / uploaded.name
        with open(out_path, "wb") as f:
            f.write(uploaded.getbuffer())


def run_script(script_name: str):
    if not Path(script_name).exists():
        raise FileNotFoundError(f"Script not found: {script_name}")

    result = subprocess.run(
        ["python", script_name],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


def clear_cache():
    st.cache_data.clear()


# ==========================
# SIDEBAR
# ==========================
st.sidebar.header("Uploads")

hot_files = st.sidebar.file_uploader(
    "HOT file (raw) upload",
    accept_multiple_files=True,
    key="hot_upload",
)

frop_files = st.sidebar.file_uploader(
    "FROP file (raw) upload",
    accept_multiple_files=True,
    key="frop_upload",
)

run_hot = st.sidebar.button("Load HOT to SQL", width="stretch")
run_frop = st.sidebar.button("Load FROP to SQL", width="stretch")
run_merge = st.sidebar.button("Run Reconciliation", width="stretch")
run_all = st.sidebar.button("Run Full Pipeline", width="stretch")

if run_hot:
    try:
        clear_dir(HOT_RAW_DIR)
        save_uploaded_files(hot_files or [], HOT_RAW_DIR)
        code, out, err = run_script(HOT_SCRIPT)
        clear_cache()
        if code == 0:
            st.sidebar.success("HOT loaded successfully.")
        else:
            st.sidebar.error("HOT load failed.")
        if out:
            st.sidebar.code(out)
        if err:
            st.sidebar.code(err)
    except Exception as e:
        st.sidebar.error(str(e))

if run_frop:
    try:
        clear_dir(FROP_RAW_DIR)
        save_uploaded_files(frop_files or [], FROP_RAW_DIR)
        code, out, err = run_script(FROP_SCRIPT)
        clear_cache()
        if code == 0:
            st.sidebar.success("FROP loaded successfully.")
        else:
            st.sidebar.error("FROP load failed.")
        if out:
            st.sidebar.code(out)
        if err:
            st.sidebar.code(err)
    except Exception as e:
        st.sidebar.error(str(e))

if run_merge:
    try:
        code, out, err = run_script(MERGE_SCRIPT)
        clear_cache()
        if code == 0:
            st.sidebar.success("Reconciliation completed.")
        else:
            st.sidebar.error("Reconciliation failed.")
        if out:
            st.sidebar.code(out)
        if err:
            st.sidebar.code(err)
    except Exception as e:
        st.sidebar.error(str(e))

if run_all:
    try:
        clear_dir(HOT_RAW_DIR)
        clear_dir(FROP_RAW_DIR)

        save_uploaded_files(hot_files or [], HOT_RAW_DIR)
        save_uploaded_files(frop_files or [], FROP_RAW_DIR)

        outputs = []
        for script in [HOT_SCRIPT, FROP_SCRIPT, MERGE_SCRIPT]:
            code, out, err = run_script(script)
            outputs.append((script, code, out, err))
            if code != 0:
                break

        clear_cache()

        failed = next((x for x in outputs if x[1] != 0), None)
        if failed is None:
            st.sidebar.success("Full pipeline completed successfully.")
        else:
            st.sidebar.error(f"Pipeline failed at {failed[0]}")

        for script, code, out, err in outputs:
            st.sidebar.markdown(f"**{script}**")
            if out:
                st.sidebar.code(out)
            if err:
                st.sidebar.code(err)

    except Exception as e:
        st.sidebar.error(str(e))


# ==========================
# SUMMARY
# ==========================
left, right = st.columns([1, 2])

with left:
    st.subheader("Row Summary")
    try:
        st.dataframe(
            get_reconciliation_summary(),
            width="stretch",
            hide_index=True,
        )
    except Exception as e:
        st.warning(f"Could not load summary: {e}")

with right:
    st.subheader("Interface Controls")
    st.write(
        "Use the uploaders in the sidebar to place raw HOT and FROP files into their input folders, "
        "run the loaders, then run reconciliation. Below, you can filter by date range, view separate "
        "or reconciled tables, and export reconciled data to CSV."
    )


# ==========================
# FILTERS + GRID
# ==========================
st.subheader("View Data")

c1, c2, c3 = st.columns([1.2, 1, 1])

with c1:
    table_label = st.selectbox("Grid view", list(TABLE_OPTIONS.keys()))
    table_name = TABLE_OPTIONS[table_label]

with c2:
    start_date = st.date_input("Start date", value=None)

with c3:
    end_date = st.date_input("End date", value=None)

if start_date and end_date and start_date > end_date:
    st.error("Start date cannot be after end date.")
else:
    try:
        df = load_table_data(table_name, start_date, end_date)
        st.dataframe(df, width="stretch", height=520)
        st.caption(f"Showing {len(df):,} rows from {table_name}")
    except Exception as e:
        st.warning(f"Could not load table data: {e}")


# ==========================
# EXPORT
# ==========================
st.subheader("Export Reconciled Data")

try:
    export_df = get_reconciled_export(start_date, end_date)
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Export CSV of Reconciled Data",
        data=csv_bytes,
        file_name="reconciled_data.csv",
        mime="text/csv",
        width="stretch",
    )
except Exception as e:
    st.warning(f"Export not available: {e}")