"""Tests for Local OCR and Baidu Unlimited-OCR 2 integrations."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.credential_manager import (
    set_baidu_credentials, get_baidu_credentials, clear_baidu_credentials, has_baidu_credentials
)
from app.services.quota_tracker import (
    get_monthly_quota_limit, set_monthly_quota_limit, get_monthly_usage_pages,
    record_ocr_usage, check_baidu_quota_safety
)
from app.services.baidu_ocr import BaiduOCRClient, BaiduOCRError
from app.services.ocr_engine import OCREngineRouter

def test_credential_storage_and_masking():
    """Test secure storage and retrieval of Baidu API credentials."""
    clear_baidu_credentials()
    assert not has_baidu_credentials()

    success = set_baidu_credentials("test_ak_12345", "test_sk_abcde")
    assert success is True
    assert has_baidu_credentials() is True

    ak, sk = get_baidu_credentials()
    assert ak == "test_ak_12345"
    assert sk == "test_sk_abcde"

    clear_baidu_credentials()
    assert not has_baidu_credentials()

def test_baidu_quota_tracking_and_safety_cutoff(db_session):
    """Test monthly quota tracking and automatic safety fallback to Local OCR."""
    set_monthly_quota_limit(db_session, 5)
    assert get_monthly_quota_limit(db_session) == 5

    # Initially 0 used
    initial_used = get_monthly_usage_pages(db_session)
    is_safe, msg, stats = check_baidu_quota_safety(db_session, incoming_pages=2)
    assert is_safe is True
    assert stats["remaining_pages"] == 5

    # Record 4 pages
    record_ocr_usage(db_session, "baidu", 4, "doc_1")
    used_after = get_monthly_usage_pages(db_session)
    assert used_after == 4

    # Now request 2 more pages -> exceeds limit of 5 -> Safety stop triggers!
    is_safe, msg, stats = check_baidu_quota_safety(db_session, incoming_pages=2)
    assert is_safe is False
    assert "quota protection triggered" in msg
    assert stats["is_exhausted"] is False

    # Record 1 more page to hit exact limit of 5
    record_ocr_usage(db_session, "baidu", 1, "doc_2")
    is_safe, msg, stats = check_baidu_quota_safety(db_session, incoming_pages=1)
    assert is_safe is False
    assert stats["is_exhausted"] is True

@pytest.mark.asyncio
async def test_mocked_baidu_api_workflow():
    """Test Baidu OAuth token acquisition and OCR response parsing using mocks."""
    client = BaiduOCRClient(api_key="mock_key", secret_key="mock_secret")

    # Mock OAuth response
    mock_oauth_resp = MagicMock()
    mock_oauth_resp.json.return_value = {
        "access_token": "mock_token_xyz",
        "expires_in": 2592000
    }

    # Mock OCR response
    mock_ocr_resp = MagicMock()
    mock_ocr_resp.json.return_value = {
        "words_result": [
            {"words": "Confidential Document Page 1"},
            {"words": "Quarterly Financial Analysis"}
        ]
    }

    with patch("httpx.AsyncClient.post") as mock_post:
        mock_post.side_effect = [mock_oauth_resp, mock_ocr_resp]

        token = await client.get_access_token()
        assert token == "mock_token_xyz"

        extracted = await client.recognize_image_bytes(b"dummy_png_bytes")
        assert "Confidential Document Page 1" in extracted
        assert "Quarterly Financial Analysis" in extracted

@pytest.mark.asyncio
async def test_ocr_engine_router_fallback(db_session):
    """Test engine router automatically falls back to Local OCR when quota is exhausted."""
    from PIL import Image
    import io

    # Set limit to 0 so quota is instantly exceeded
    set_monthly_quota_limit(db_session, 0)

    # Generate real valid image bytes using PIL
    img = Image.new("RGB", (100, 50), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    valid_png_bytes = buf.getvalue()

    text, engine_used, quota_warning = await OCREngineRouter.process_page_ocr(
        image_bytes=valid_png_bytes,
        requested_engine="baidu",
        db_session=db_session,
        document_id="doc_test_1"
    )

    # Must fall back to local OCR with quota warning
    assert "local" in engine_used
    assert quota_warning is True
