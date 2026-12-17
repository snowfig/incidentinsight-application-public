import base64
import json
import os
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

STORAGE_ACCOUNT = os.getenv("AZURE_STORAGE_ACCOUNT")
CONTAINER_NAME = os.getenv("AZURE_STORAGE_CONTAINER", "incident-reports")
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

app = FastAPI(title="IncidentInsight API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def container_client():
    from azure.identity import ManagedIdentityCredential
    from azure.storage.blob import BlobServiceClient

    service = BlobServiceClient(
        account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net",
        credential=ManagedIdentityCredential(),
    )
    return service.get_container_client(CONTAINER_NAME)


def encode_metadata(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def decode_metadata(value: str) -> str:
    return base64.b64decode(value).decode("utf-8")


def valid_report_id(report_id: str) -> bool:
    return len(report_id) == 32 and all(
        character in "0123456789abcdef" for character in report_id
    )


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/reports")
async def upload_report(
    description: str = Form(...),
    file: UploadFile = File(...),
):
    try:
        if not description.strip():
            raise HTTPException(
                status_code=400,
                detail="Description is required.",
            )

        # Read one byte beyond the limit so oversized files are rejected.
        content = await file.read(MAX_UPLOAD_BYTES + 1)

        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File is too large. Maximum size is 5 MB.",
            )

        report_id = uuid4().hex
        filename = Path(file.filename or "file").name
        description = description.strip()

        report = {
            "id": report_id,
            "filename": filename,
            "description": description,
        }

        if STORAGE_ACCOUNT:
            container_client().upload_blob(
                name=report_id,
                data=content,
                metadata={
                    "filename": encode_metadata(filename),
                    "description": encode_metadata(description),
                },
            )
        else:
            data_path = UPLOAD_DIR / f"{report_id}.data"
            metadata_path = UPLOAD_DIR / f"{report_id}.json"

            data_path.write_bytes(content)
            metadata_path.write_text(
                json.dumps(report),
                encoding="utf-8",
            )

        return report
    finally:
        await file.close()

@app.get("/reports")
def list_reports():
    if STORAGE_ACCOUNT:
        reports = []
        for blob in container_client().list_blobs(include=["metadata"]):
            if not valid_report_id(blob.name):
                continue

            metadata = blob.metadata or {}
            reports.append({
                "id": blob.name,
                "filename": decode_metadata(metadata["filename"]),
                "description": decode_metadata(metadata["description"]),
            })
        return reports

    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in UPLOAD_DIR.glob("*.json")
    ]


@app.get("/reports/{report_id}/download")
def download_report(report_id: str):
    if not valid_report_id(report_id):
        raise HTTPException(status_code=404, detail="Report not found.")

    if STORAGE_ACCOUNT:
        from azure.core.exceptions import ResourceNotFoundError

        blob = container_client().get_blob_client(report_id)
        try:
            properties = blob.get_blob_properties()
            content = blob.download_blob().readall()
        except ResourceNotFoundError:
            raise HTTPException(status_code=404, detail="Report not found.")

        # Use the saved original filename while forcing a download.
        from urllib.parse import quote

        filename = decode_metadata(properties.metadata["filename"])
        encoded_filename = quote(filename, safe="")

        return Response(
            content=content,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition":
                    f"attachment; filename*=UTF-8''{encoded_filename}"
            },
        )

    metadata_path = UPLOAD_DIR / f"{report_id}.json"
    data_path = UPLOAD_DIR / f"{report_id}.data"

    if not metadata_path.is_file() or not data_path.is_file():
        raise HTTPException(status_code=404, detail="Report not found.")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    return FileResponse(data_path, filename=metadata["filename"])
