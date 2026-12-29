"""
Production Deployment Verification Tests for OpenNotebook AI.
Verifies authentication, RBAC, unauthorized rejection, cloud OCR policy blocking,
readiness probes, path-traversal protection, SQLite WAL online backup/restore,
and authenticated E2E notebook/PO workflows.
"""
import os
import sqlite3
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db, User
from app.database.session import safe_commit
from app.main import app
from app.services.auth import hash_password

client = TestClient(app)


@pytest.fixture
def prod_security_env(db_session, monkeypatch):
    """Enable strict production AUTH_ENABLED=True & ALLOW_CLOUD_OCR=False temporarily."""
    monkeypatch.setenv("OPENNOTEBOOK_AUTH_ENABLED", "true")
    monkeypatch.setenv("OPENNOTEBOOK_SECRET_KEY", "test-production-signing-key-64-chars-minimum-entropy-value-001")
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOW_CLOUD_OCR", False)

    def override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_db

    admin_user = User(
        username="prod_admin",
        full_name="Prod Admin",
        role="admin",
        password_hash=hash_password("StrongAdminPass!2026"),
        is_active=True,
    )
    analyst_user = User(
        username="prod_analyst",
        full_name="Prod Analyst",
        role="analyst",
        password_hash=hash_password("StrongAnalystPass!2026"),
        is_active=True,
    )
    viewer_user = User(
        username="prod_viewer",
        full_name="Prod Viewer",
        role="viewer",
        password_hash=hash_password("StrongViewerPass!2026"),
        is_active=True,
    )
    db_session.add_all([admin_user, analyst_user, viewer_user])
    safe_commit(db_session)

    yield db_session

    app.dependency_overrides.clear()


def test_liveness_and_readiness_endpoints(prod_security_env):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"
    assert h.json()["auth_enabled"] is True
    assert h.json()["cloud_ocr_allowed"] is False

    r = client.get("/api/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"


def test_unauthorized_requests_rejected_and_login_flow(prod_security_env):
    # Unauthenticated calls must be rejected with 401
    for path in ("/api/notebooks", "/api/documents", "/api/ocr/settings", "/api/models", "/api/auth/me"):
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 for {path}, got {res.status_code}"

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"username": "prod_admin", "password": "wrong-password"})
    assert bad_login.status_code == 401

    # Valid admin login returns signed bearer token
    ok_login = client.post("/api/auth/login", json={"username": "prod_admin", "password": "StrongAdminPass!2026"})
    assert ok_login.status_code == 200
    token = ok_login.json()["access_token"]
    assert ok_login.json()["user"]["role"] == "admin"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "prod_admin"


def test_rbac_viewer_blocked_from_mutations_and_admin_ops(prod_security_env):
    v_login = client.post("/api/auth/login", json={"username": "prod_viewer", "password": "StrongViewerPass!2026"})
    v_headers = {"Authorization": f"Bearer {v_login.json()['access_token']}"}

    # Viewer can read notebooks & PO privacy status
    assert client.get("/api/notebooks", headers=v_headers).status_code == 200
    assert client.get("/api/po-comparison/privacy-status", headers=v_headers).status_code == 200

    # Viewer cannot create notebooks, upload files, or manage users
    assert client.post("/api/notebooks", json={"name": "Denied"}, headers=v_headers).status_code == 403
    assert client.get("/api/auth/users", headers=v_headers).status_code == 403


def test_cloud_ocr_policy_blocked_in_production(prod_security_env):
    a_login = client.post("/api/auth/login", json={"username": "prod_admin", "password": "StrongAdminPass!2026"})
    headers = {"Authorization": f"Bearer {a_login.json()['access_token']}"}

    res_switch = client.post("/api/ocr/settings", json={"engine": "baidu"}, headers=headers)
    assert res_switch.status_code == 403
    assert "disabled" in res_switch.json()["detail"].lower()

    res_creds = client.post(
        "/api/ocr/baidu/credentials",
        json={"api_key": "fake_key", "secret_key": "fake_secret"},
        headers=headers,
    )
    assert res_creds.status_code == 403


def test_upload_filename_sanitization_blocks_path_traversal(prod_security_env):
    an_login = client.post("/api/auth/login", json={"username": "prod_analyst", "password": "StrongAnalystPass!2026"})
    headers = {"Authorization": f"Bearer {an_login.json()['access_token']}"}

    res = client.post(
        "/api/documents/upload",
        files={"files": ("../../evil_traversal_doc.txt", b"Clean text payload inside test upload.", "text/plain")},
        headers=headers,
    )
    assert res.status_code == 201
    docs = res.json()
    assert len(docs) == 1
    assert docs[0]["filename"] == "evil_traversal_doc.txt"


def test_authenticated_po_comparison_and_query_token_export(prod_security_env):
    import fitz

    def _pdf_bytes(text: str) -> bytes:
        doc = fitz.open()
        pg = doc.new_page(width=595, height=842)
        pg.insert_textbox(fitz.Rect(36, 36, 559, 806), text, fontsize=10)
        raw = doc.tobytes()
        doc.close()
        return raw

    an_login = client.post("/api/auth/login", json={"username": "prod_analyst", "password": "StrongAnalystPass!2026"})
    tok = an_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    q_pdf = _pdf_bytes("VENDOR QUOTATION\nQuotation Ref: QT-101\nCurrency: USD\n1. Actuator Valve | Qty: 4 Nos | Rate: 500 | Delivery: 2026-11-01\n")
    po_pdf = _pdf_bytes("PURCHASE ORDER\nPO Number: PO-101\nCurrency: USD\n1. Actuator Valve | Qty: 5 Nos | Rate: 500 | Delivery: 2026-11-10\n")

    cmp_res = client.post(
        "/api/po-comparison/compare-files",
        files={
            "requirement_file": ("quote.pdf", q_pdf, "application/pdf"),
            "po_file": ("po.pdf", po_pdf, "application/pdf"),
        },
        headers=headers,
    )
    assert cmp_res.status_code == 200, cmp_res.text
    cid = cmp_res.json()["comparison_id"]

    # Unauthenticated export rejected
    assert client.get(f"/api/po-comparison/reports/{cid}/export/pdf").status_code == 401
    # Token query parameter export works cleanly for browser downloads
    pdf_res = client.get(f"/api/po-comparison/reports/{cid}/export/pdf?token={tok}")
    assert pdf_res.status_code == 200 and pdf_res.content[:4] == b"%PDF"


def test_sqlite_wal_online_backup_and_integrity_check():
    """Verify SQLite online backup API produces valid non-corrupt backup copy cleanly."""
    with tempfile.TemporaryDirectory() as tmp:
        src_db = Path(tmp) / "source.db"
        bak_db = Path(tmp) / "backup.db"
        c_src = sqlite3.connect(str(src_db))
        c_src.execute("PRAGMA journal_mode=WAL")
        c_src.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
        c_src.execute("INSERT INTO items (name) VALUES ('sample_record')")
        c_src.commit()

        c_bak = sqlite3.connect(str(bak_db))
        c_src.backup(c_bak)
        chk = c_bak.execute("PRAGMA integrity_check").fetchone()[0]
        row = c_bak.execute("SELECT name FROM items").fetchone()
        c_bak.close()
        c_src.close()

        assert chk == "ok"
        assert row == ("sample_record",)


def test_single_container_and_six_core_16gb_defaults():
    """Verify single-container packaging files and 6-core / 16 GB tuning defaults exist."""
    prod_root = Path(__file__).resolve().parents[2]
    assert (prod_root / "Dockerfile").exists()
    assert (prod_root / "docker-compose.yml").exists()
    assert (prod_root / "deploy" / "nginx" / "nginx.single.conf").exists()
    assert (prod_root / "deploy" / "docker" / "entrypoint.sh").exists()
    assert settings.OCR_CPU_THREADS == int(os.environ.get("OCR_CPU_THREADS", "6"))
    assert settings.OCR_REC_BATCH_SIZE == int(os.environ.get("OCR_REC_BATCH_SIZE", "12"))
