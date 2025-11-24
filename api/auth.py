import hmac
import hashlib
from urllib.parse import parse_qsl
from typing import Optional, Dict, Any
from fastapi import HTTPException, Header

from shared.config import config


def validate_telegram_webapp_data(init_data: str) -> Dict[str, Any]:
    """
    Validate Telegram WebApp initData using HMAC-SHA256

    Args:
        init_data: String from Telegram.WebApp.initData

    Returns:
        Parsed and validated data

    Raises:
        HTTPException: If validation fails
    """
    try:
        # Parse init_data
        parsed_data = dict(parse_qsl(init_data))

        # Extract hash
        received_hash = parsed_data.pop('hash', None)
        if not received_hash:
            raise HTTPException(status_code=401, detail="Hash not found in initData")

        # Sort and create data_check_string
        data_check_arr = [f"{k}={v}" for k, v in sorted(parsed_data.items())]
        data_check_string = '\n'.join(data_check_arr)

        # Calculate secret key
        secret_key = hmac.new(
            key=b"WebAppData",
            msg=config.TELEGRAM_BOT_TOKEN.encode(),
            digestmod=hashlib.sha256
        ).digest()

        # Calculate hash
        calculated_hash = hmac.new(
            key=secret_key,
            msg=data_check_string.encode(),
            digestmod=hashlib.sha256
        ).hexdigest()

        # Compare hashes
        if not hmac.compare_digest(calculated_hash, received_hash):
            raise HTTPException(status_code=401, detail="Invalid initData hash")

        return parsed_data

    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Failed to validate initData: {str(e)}")


def get_telegram_user_id(init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data")) -> int:
    """
    FastAPI dependency to get and validate Telegram user ID

    Args:
        init_data: initData from Telegram WebApp (from header)

    Returns:
        telegram_id: Validated Telegram user ID

    Raises:
        HTTPException: If validation fails
    """
    if not init_data:
        raise HTTPException(status_code=401, detail="X-Telegram-Init-Data header is required")

    validated_data = validate_telegram_webapp_data(init_data)

    # Extract user data
    import json
    user_json = validated_data.get('user')
    if not user_json:
        raise HTTPException(status_code=401, detail="User data not found")

    user_data = json.loads(user_json)
    telegram_id = user_data.get('id')

    if not telegram_id:
        raise HTTPException(status_code=401, detail="Telegram user ID not found")

    return telegram_id
