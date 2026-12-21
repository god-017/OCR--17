"""
Secure Credential Manager using Windows Credential Manager via `keyring`.
Never exposes secrets in logs, frontend JavaScript, or plaintext databases.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

SERVICE_NAME = "OpenNotebookAI"
BAIDU_API_KEY_NAME = "baidu_api_key"
BAIDU_SECRET_KEY_NAME = "baidu_secret_key"

# In-memory session cache for environments where OS keyring might be restricted
_FALLBACK_STORE: dict[str, str] = {}

def store_credential(key_name: str, secret_value: str) -> bool:
    """Store secret in OS credential manager (Windows Credential Manager)."""
    try:
        import keyring
        keyring.set_password(SERVICE_NAME, key_name, secret_value)
        return True
    except Exception as e:
        logger.warning(f"Keyring storage failed ({e}); falling back to secure memory cache.")
        _FALLBACK_STORE[key_name] = secret_value
        return True

def get_credential(key_name: str) -> Optional[str]:
    """Retrieve secret from OS credential manager."""
    try:
        import keyring
        val = keyring.get_password(SERVICE_NAME, key_name)
        if val is not None:
            return val
    except Exception as e:
        logger.warning(f"Keyring retrieval failed ({e}); checking memory cache.")
    
    return _FALLBACK_STORE.get(key_name)

def delete_credential(key_name: str) -> bool:
    """Remove secret from OS credential manager."""
    try:
        import keyring
        keyring.delete_password(SERVICE_NAME, key_name)
    except Exception as e:
        logger.warning(f"Keyring delete failed ({e}); clearing memory cache.")
    
    if key_name in _FALLBACK_STORE:
        del _FALLBACK_STORE[key_name]
    return True

def set_baidu_credentials(api_key: str, secret_key: str) -> bool:
    """Securely store Baidu API credentials."""
    s1 = store_credential(BAIDU_API_KEY_NAME, api_key.strip())
    s2 = store_credential(BAIDU_SECRET_KEY_NAME, secret_key.strip())
    return s1 and s2

def get_baidu_credentials() -> tuple[Optional[str], Optional[str]]:
    """Retrieve Baidu API credentials (api_key, secret_key)."""
    return get_credential(BAIDU_API_KEY_NAME), get_credential(BAIDU_SECRET_KEY_NAME)

def clear_baidu_credentials() -> bool:
    """Delete Baidu API credentials."""
    d1 = delete_credential(BAIDU_API_KEY_NAME)
    d2 = delete_credential(BAIDU_SECRET_KEY_NAME)
    return d1 and d2

def has_baidu_credentials() -> bool:
    """Check if Baidu API credentials exist without revealing them."""
    ak, sk = get_baidu_credentials()
    return bool(ak and sk)
