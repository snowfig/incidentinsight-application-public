import re
import threading
import time
import os
from collections import deque

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

app = Flask(__name__, static_folder=None)

# Maximum HTTP request size: 5 MB file plus room for form fields.
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024 + 128 * 1024

API_BASE = os.environ["API_BASE_URL"].rstrip("/")
REPORT_ID = re.compile(r"^[0-9a-f]{32}$")

# Basic limit for this website process: at most 10 uploads per minute.
upload_times = deque()
upload_lock = threading.Lock()


def upload_allowed():
    now = time.monotonic()

    with upload_lock:
        while upload_times and now - upload_times[0] >= 60:
            upload_times.popleft()

        if len(upload_times) >= 10:
            return False

        upload_times.append(now)
        return True


@app.get("/")
def index():
    return send_from_directory(".", "index.html")


@app.get("/reports")
def list_reports():
    try:
        response = requests.get(
            f"{API_BASE}/reports",
            timeout=10,
        )
        return Response(
            response.content,
            status=response.status_code,
            content_type="application/json",
        )
    except requests.RequestException:
        return jsonify({"detail": "Report service unavailable."}), 502


@app.post("/reports")
def upload_report():
    if not upload_allowed():
        return jsonify({"detail": "Too many uploads. Try again shortly."}), 429

    file = request.files.get("file")
    description = request.form.get("description", "").strip()

    if not file or not description:
        return jsonify({"detail": "Description and file are required."}), 400

    try:
        response = requests.post(
            f"{API_BASE}/reports",
            data={"description": description},
            files={
                "file": (
                    file.filename,
                    file.stream,
                    file.content_type or "application/octet-stream",
                )
            },
            timeout=30,
        )
        return Response(
            response.content,
            status=response.status_code,
            content_type="application/json",
        )
    except requests.RequestException:
        return jsonify({"detail": "Report service unavailable."}), 502


@app.get("/reports/<report_id>/download")
def download_report(report_id):
    if not REPORT_ID.fullmatch(report_id):
        return jsonify({"detail": "Report not found."}), 404

    try:
        response = requests.get(
            f"{API_BASE}/reports/{report_id}/download",
            timeout=30,
        )

        headers = {}
        disposition = response.headers.get("Content-Disposition")
        if disposition:
            headers["Content-Disposition"] = disposition

        return Response(
            response.content,
            status=response.status_code,
            content_type=response.headers.get(
                "Content-Type", "application/octet-stream"
            ),
            headers=headers,
        )
    except requests.RequestException:
        return jsonify({"detail": "Report service unavailable."}), 502