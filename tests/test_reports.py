from fastapi.testclient import TestClient

import api.app as application


def test_upload_list_and_download(tmp_path, monkeypatch):
    # Store this test's files in a temporary directory.
    monkeypatch.setattr(application, "UPLOAD_DIR", tmp_path)

    client = TestClient(application.app)
    content = b"Fictional incident report"

    upload = client.post(
        "/reports",
        data={"description": "Test incident"},
        files={"file": ("report.txt", content, "text/plain")},
    )

    assert upload.status_code == 200
    report = upload.json()
    assert report["filename"] == "report.txt"
    assert report["description"] == "Test incident"

    listing = client.get("/reports")
    assert listing.status_code == 200
    assert report in listing.json()

    download = client.get(f"/reports/{report['id']}/download")
    assert download.status_code == 200
    assert download.content == content
