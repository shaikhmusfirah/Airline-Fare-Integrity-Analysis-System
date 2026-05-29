from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import pyodbc
import csv
import io
import os
import sys
import subprocess
from datetime import datetime

app = Flask(__name__)

# =========================
# CONFIG
# =========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 MB

SQL_SERVER = r".\SQLEXPRESS"
SQL_DATABASE = "PIA_Tickets"

CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SQL_SERVER};"
    f"DATABASE={SQL_DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# Actual script names from your project
HOT_SCRIPT = os.path.join(PROJECT_ROOT, "convert_hot.py")
FROP_SCRIPT = os.path.join(PROJECT_ROOT, "convert_frop.py")
MERGE_SCRIPT = os.path.join(PROJECT_ROOT, "merge_hot_frop.py")

# Input folders expected by your scripts
HOT_INPUT_DIR = os.path.join(PROJECT_ROOT, "hot_input")
FROP_INPUT_DIR = os.path.join(PROJECT_ROOT, "frop_input")

os.makedirs(HOT_INPUT_DIR, exist_ok=True)
os.makedirs(FROP_INPUT_DIR, exist_ok=True)

# Adjust these only if your actual date columns differ
DATE_COLUMN_MAP = {
    "hot": "BookingDate",
    "frop": "first_sale_date",
    "merged": "BookingDate"
}

TABLE_MAP = {
    "hot": "dbo.hot_data",
    "frop": "dbo.frop_data",
    "merged": "dbo.hot_frop_merged"
}


# =========================
# DB HELPERS
# =========================
def get_connection():
    return pyodbc.connect(CONN_STR)


def fetch_data(dataset, start_date=None, end_date=None, top_n=500):
    table_name = TABLE_MAP[dataset]
    date_col = DATE_COLUMN_MAP.get(dataset)

    conn = get_connection()
    cur = conn.cursor()

    sql = f"SELECT TOP {top_n} * FROM {table_name}"
    params = []

    if start_date and end_date and date_col:
        sql += f" WHERE TRY_CONVERT(date, [{date_col}]) BETWEEN ? AND ?"
        params.extend([start_date, end_date])

    cur.execute(sql, params)
    columns = [col[0] for col in cur.description]
    rows = cur.fetchall()
    conn.close()

    data = []
    for row in rows:
        record = {}
        for i, col in enumerate(columns):
            val = row[i]
            record[col] = "" if val is None else str(val)
        data.append(record)

    return data


def export_merged_csv(start_date=None, end_date=None):
    data = fetch_data("merged", start_date, end_date, top_n=100000)

    output = io.StringIO()
    if data:
        writer = csv.DictWriter(output, fieldnames=list(data[0].keys()))
        writer.writeheader()
        writer.writerows(data)
    else:
        writer = csv.writer(output)
        writer.writerow(["No data found"])

    mem = io.BytesIO()
    mem.write(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)
    return mem


# =========================
# FILE + SCRIPT HELPERS
# =========================
def clear_folder(folder_path):
    for name in os.listdir(folder_path):
        path = os.path.join(folder_path, name)
        if os.path.isfile(path):
            os.remove(path)


def save_uploaded_file(file_obj, target_folder):
    filename = secure_filename(file_obj.filename)
    save_path = os.path.join(target_folder, filename)
    file_obj.save(save_path)
    return filename, save_path


def run_python_script(script_path):
    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Script not found: {script_path}")

    result = subprocess.run(
        [sys.executable, script_path],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Script failed: {os.path.basename(script_path)}\n"
            f"STDOUT:\n{result.stdout}\n\nSTDERR:\n{result.stderr}"
        )

    return {
        "script": os.path.basename(script_path),
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip()
    }


def process_hot_pipeline(uploaded_file):
    clear_folder(HOT_INPUT_DIR)
    filename, save_path = save_uploaded_file(uploaded_file, HOT_INPUT_DIR)

    hot_result = run_python_script(HOT_SCRIPT)
    merge_result = run_python_script(MERGE_SCRIPT)

    return {
        "message": "HOT file uploaded, parsed, loaded to SQL, and merged successfully",
        "filename": filename,
        "saved_to": save_path,
        "hot_stdout": hot_result["stdout"],
        "merge_stdout": merge_result["stdout"]
    }


def process_frop_pipeline(uploaded_file):
    clear_folder(FROP_INPUT_DIR)
    filename, save_path = save_uploaded_file(uploaded_file, FROP_INPUT_DIR)

    frop_result = run_python_script(FROP_SCRIPT)
    merge_result = run_python_script(MERGE_SCRIPT)

    return {
        "message": "FROP file uploaded, parsed, loaded to SQL, and merged successfully",
        "filename": filename,
        "saved_to": save_path,
        "frop_stdout": frop_result["stdout"],
        "merge_stdout": merge_result["stdout"]
    }


# =========================
# ROUTES
# =========================
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/status")
def status():
    try:
        conn = get_connection()
        conn.close()
        return jsonify({
            "status": "Connected",
            "message": "SQL Server connection successful"
        })
    except Exception as e:
        return jsonify({
            "status": "Error",
            "message": str(e)
        }), 500


@app.route("/api/upload/hot", methods=["POST"])
def upload_hot():
    try:
        if "file" not in request.files:
            return jsonify({"error": "No HOT file selected"}), 400

        file = request.files["file"]
        if not file.filename:
            return jsonify({"error": "HOT file name is empty"}), 400

        result = process_hot_pipeline(file)
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/upload/frop", methods=["POST"])
def upload_frop():
    try:
        if "file" not in request.files:
            return jsonify({"error": "No FROP file selected"}), 400

        file = request.files["file"]
        if not file.filename:
            return jsonify({"error": "FROP file name is empty"}), 400

        result = process_frop_pipeline(file)
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/data")
def get_data():
    try:
        dataset = request.args.get("dataset", "merged").strip().lower()
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        if dataset not in TABLE_MAP:
            return jsonify({"error": "Invalid dataset"}), 400

        data = fetch_data(dataset, start_date, end_date, top_n=500)
        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/export/merged")
def export_merged():
    try:
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        mem = export_merged_csv(start_date, end_date)
        filename = f"reconciled_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

        return send_file(
            mem,
            mimetype="text/csv",
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)