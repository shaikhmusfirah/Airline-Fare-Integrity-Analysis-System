let currentRawData = [];
let currentFilteredData = [];

function showMessage(text, type = "info") {
    const box = document.getElementById("messageBox");
    box.textContent = text;
    box.className = `message ${type}`;
    box.classList.remove("hidden");
}

function hideMessage() {
    const box = document.getElementById("messageBox");
    box.className = "message hidden";
    box.textContent = "";
}

async function checkStatus() {
    try {
        const res = await fetch("/api/status");
        const data = await res.json();
        document.getElementById("systemStatus").textContent = data.status || "Connected";
    } catch (err) {
        document.getElementById("systemStatus").textContent = "Error";
    }
}

async function uploadFile(type) {
    hideMessage();

    const inputId = type === "hot" ? "hotFile" : "fropFile";
    const input = document.getElementById(inputId);

    if (!input.files.length) {
        showMessage(`Please select a ${type.toUpperCase()} file first.`, "error");
        return;
    }

    const file = input.files[0];
    const formData = new FormData();
    formData.append("file", file);

    showMessage(`Uploading ${file.name} and running ${type.toUpperCase()} pipeline...`, "info");

    try {
        const res = await fetch(`/api/upload/${type}`, {
            method: "POST",
            body: formData
        });

        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.error || "Upload failed");
        }

        showMessage(data.message, "info");

        document.getElementById("datasetSelect").value = "merged";
        await loadGrid();

    } catch (err) {
        showMessage(err.message, "error");
    }
}

async function loadGrid() {
    hideMessage();

    const dataset = document.getElementById("datasetSelect").value;
    const startDate = document.getElementById("startDate").value;
    const endDate = document.getElementById("endDate").value;

    const params = new URLSearchParams();
    params.append("dataset", dataset);
    if (startDate) params.append("start_date", startDate);
    if (endDate) params.append("end_date", endDate);

    try {
        const res = await fetch(`/api/data?${params.toString()}`);
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.error || "Could not load data");
        }

        currentRawData = Array.isArray(data) ? data : [];
        currentFilteredData = [...currentRawData];

        renderTable(currentFilteredData);

        document.getElementById("currentView").textContent =
            dataset === "merged" ? "Reconciled Data" :
            dataset === "hot" ? "HOT Table" : "FROP Table";

        document.getElementById("rowCount").textContent = currentFilteredData.length;
        document.getElementById("columnCount").textContent =
            currentFilteredData.length ? Object.keys(currentFilteredData[0]).length : 0;

        document.getElementById("gridMeta").textContent =
            `${currentFilteredData.length} row(s) loaded for ${document.getElementById("currentView").textContent}`;
    } catch (err) {
        showMessage(err.message, "error");
    }
}

function renderTable(data) {
    const wrap = document.getElementById("tableWrap");

    if (!data.length) {
        wrap.innerHTML = `
            <div class="empty-state">
                <div>
                    <h3>No data found</h3>
                    <p>No records match the selected filters.</p>
                </div>
            </div>
        `;
        return;
    }

    const columns = Object.keys(data[0]);

    let html = `<table class="data-table"><thead><tr>`;
    columns.forEach(col => {
        html += `<th>${escapeHtml(col)}</th>`;
    });
    html += `</tr></thead><tbody>`;

    data.forEach(row => {
        html += "<tr>";
        columns.forEach(col => {
            const value = row[col] ?? "";
            html += `<td>${formatCell(String(value))}</td>`;
        });
        html += "</tr>";
    });

    html += "</tbody></table>";
    wrap.innerHTML = html;
}

function filterGrid() {
    const term = document.getElementById("searchBox").value.trim().toLowerCase();

    if (!term) {
        currentFilteredData = [...currentRawData];
    } else {
        currentFilteredData = currentRawData.filter(row =>
            Object.values(row).some(val =>
                String(val ?? "").toLowerCase().includes(term)
            )
        );
    }

    renderTable(currentFilteredData);
    document.getElementById("rowCount").textContent = currentFilteredData.length;
}

function clearFilters() {
    document.getElementById("startDate").value = "";
    document.getElementById("endDate").value = "";
    document.getElementById("searchBox").value = "";
    document.getElementById("datasetSelect").value = "merged";
    loadGrid();
}

function refreshGrid() {
    loadGrid();
}

function exportMergedCSV() {
    const startDate = document.getElementById("startDate").value;
    const endDate = document.getElementById("endDate").value;

    const params = new URLSearchParams();
    if (startDate) params.append("start_date", startDate);
    if (endDate) params.append("end_date", endDate);

    window.location.href = `/api/export/merged?${params.toString()}`;
}

function formatCell(value) {
    const safe = escapeHtml(value);
    if (safe.length <= 45) return safe;
    return `<span title="${safe}">${safe.slice(0, 45)}...</span>`;
}

function escapeHtml(str) {
    return String(str)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

window.onload = () => {
    checkStatus();
    loadGrid();
};