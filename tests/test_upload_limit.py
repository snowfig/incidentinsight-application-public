from fastapi.testclient import TestClient

import api.app as api


def test_rejects_file_larger_than_limit(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "STORAGE_ACCOUNT", None)
    monkeypatch.setattr(api, "UPLOAD_DIR", tmp_path)

    client = TestClient(api.app)
    response = client.post(
        "/reports",
        data={"description": "Oversized fictional report"},
        files={
            "file": (
                "large.txt",
                b"x" * (api.MAX_UPLOAD_BYTES + 1),
                "text/plain",
            )
        },
    )

    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_accepts_small_file(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "STORAGE_ACCOUNT", None)
    monkeypatch.setattr(api, "UPLOAD_DIR", tmp_path)

    client = TestClient(api.app)
    response = client.post(
        "/reports",
        data={"description": "Small fictional report"},
        files={"file": ("small.txt", b"test report", "text/plain")},
    )

    assert response.status_code == 200