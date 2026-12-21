"""
Official Baidu AI Cloud OCR Integration (Baidu Unlimited-OCR 2).
Uses official Baidu AI Open Platform OAuth 2.0 and OCR API format.
Handles authentication, token caching, rate limits, and error codes.
"""
import base64
import time
import logging
from typing import Optional, Dict, Any
import httpx
from app.services.credential_manager import get_baidu_credentials

logger = logging.getLogger(__name__)

# Baidu AI API Endpoints
BAIDU_OAUTH_URL = "https://aip.baidubce.com/oauth/2.0/token"
BAIDU_OCR_GENERAL_BASIC_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic"
BAIDU_OCR_ACCURATE_BASIC_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic"

# In-memory Token Cache: (token, expiry_timestamp)
_TOKEN_CACHE: Dict[str, tuple[str, float]] = {}

class BaiduOCRError(Exception):
    def __init__(self, message: str, error_code: Optional[int] = None):
        super().__init__(message)
        self.error_code = error_code

class BaiduOCRClient:
    def __init__(self, api_key: Optional[str] = None, secret_key: Optional[str] = None):
        stored_ak, stored_sk = get_baidu_credentials()
        self.api_key = api_key or stored_ak
        self.secret_key = secret_key or stored_sk

    async def get_access_token(self) -> str:
        """
        Acquire OAuth 2.0 access token from Baidu AI Platform.
        Doc: https://ai.baidu.com/ai-doc/REFERENCE/Ck3dwjhhu
        """
        if not self.api_key or not self.secret_key:
            raise BaiduOCRError("Baidu API credentials not configured. Please add your API Key and Secret Key in settings.")

        cache_key = f"{self.api_key}:{self.secret_key}"
        cached = _TOKEN_CACHE.get(cache_key)
        if cached:
            token, expires_at = cached
            # Reuse if more than 5 minutes remain
            if time.time() < (expires_at - 300):
                return token

        params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                response = await client.post(BAIDU_OAUTH_URL, params=params)
                data = response.json()
            except Exception as e:
                raise BaiduOCRError(f"Network error connecting to Baidu OAuth: {str(e)}")

        if "error" in data:
            error_desc = data.get("error_description", data.get("error", "Unknown OAuth error"))
            raise BaiduOCRError(f"Baidu Authentication Error: {error_desc}")

        access_token = data.get("access_token")
        expires_in = data.get("expires_in", 2592000)  # Default 30 days
        if not access_token:
            raise BaiduOCRError("Failed to obtain access token from Baidu API response.")

        _TOKEN_CACHE[cache_key] = (access_token, time.time() + expires_in)
        return access_token

    async def recognize_image_bytes(self, image_bytes: bytes, accurate: bool = False) -> str:
        """
        Send image to Baidu OCR API (accurate_basic or general_basic).
        Doc: https://ai.baidu.com/ai-doc/OCR/1k3h7y3db
        """
        token = await self.get_access_token()
        img_b64 = base64.b64encode(image_bytes).decode("utf-8")

        url = BAIDU_OCR_ACCURATE_BASIC_URL if accurate else BAIDU_OCR_GENERAL_BASIC_URL
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json"
        }
        data = {
            "image": img_b64,
            "detect_direction": "true",
            "language_type": "CHN_ENG"
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    f"{url}?access_token={token}",
                    headers=headers,
                    data=data
                )
                res_data = response.json()
            except Exception as e:
                raise BaiduOCRError(f"Network error calling Baidu OCR endpoint: {str(e)}")

        if "error_code" in res_data:
            code = res_data.get("error_code")
            msg = res_data.get("error_msg", "Unknown error")
            
            # Known Baidu Error Codes
            if code == 17:
                raise BaiduOCRError("Baidu API Daily Request Limit Reached (Error 17).", error_code=code)
            elif code == 18:
                raise BaiduOCRError("Baidu API QPS Limit Exceeded (Error 18). Please slow down.", error_code=code)
            elif code == 19:
                raise BaiduOCRError("Baidu API Total Quota Exhausted (Error 19).", error_code=code)
            elif code in (110, 111):
                # Token expired or invalid, invalidate cache
                _TOKEN_CACHE.clear()
                raise BaiduOCRError("Baidu Access Token expired or invalid. Please re-authenticate.", error_code=code)
            else:
                raise BaiduOCRError(f"Baidu OCR API Error ({code}): {msg}", error_code=code)

        words_result = res_data.get("words_result", [])
        extracted_lines = [item.get("words", "") for item in words_result if item.get("words")]
        return "\n".join(extracted_lines)

    async def validate_credentials(self) -> Dict[str, Any]:
        """Test authentication and run a minimal validation against Baidu OCR API."""
        try:
            token = await self.get_access_token()
            
            # Test minimal 1x1 white pixel image PNG
            minimal_png = (
                b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
                b'\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00'
                b'\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82'
            )
            
            # Run test recognition call
            img_b64 = base64.b64encode(minimal_png).decode("utf-8")
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            data = {"image": img_b64}
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{BAIDU_OCR_GENERAL_BASIC_URL}?access_token={token}",
                    headers=headers,
                    data=data
                )
                res_data = res.json()
            
            if "error_code" in res_data:
                code = res_data.get("error_code")
                msg = res_data.get("error_msg", "")
                return {
                    "is_valid": False,
                    "message": f"Credential check failed at OCR test ({code}): {msg}",
                    "access_token_obtained": True,
                    "sample_ocr_tested": False
                }

            return {
                "is_valid": True,
                "message": "Successfully connected and verified Baidu OCR API credentials.",
                "access_token_obtained": True,
                "sample_ocr_tested": True
            }
        except Exception as e:
            return {
                "is_valid": False,
                "message": f"Validation failed: {str(e)}",
                "access_token_obtained": False,
                "sample_ocr_tested": False
            }
