"""Shared authentication helpers for Paradex backend scripts."""

from __future__ import annotations

import logging
import time
from typing import Dict, Sequence, Tuple

import aiohttp
from starknet_py.common import int_from_bytes

from .shared.api_client_utils import auth_message, flatten_signature, get_account

AUTH_PATH = "/auth"
DEFAULT_TOKEN_TTL_SECONDS = 24 * 60 * 60


def get_auth_timestamps(expiry_seconds: int = DEFAULT_TOKEN_TTL_SECONDS) -> Tuple[int, int]:
    """Return (now, expiry) timestamps for JWT signing."""
    now = int(time.time())
    return now, now + expiry_seconds


def build_auth_headers(
    account_address: str, signature: Sequence[str], now: int, expiry: int
) -> Dict[str, str]:
    """Create the headers required to authenticate against the Paradex API."""
    return {
        "PARADEX-STARKNET-ACCOUNT": account_address,
        "PARADEX-STARKNET-SIGNATURE": flatten_signature(signature),
        "PARADEX-TIMESTAMP": str(now),
        "PARADEX-SIGNATURE-EXPIRATION": str(expiry),
    }


async def get_jwt_token(
    paradex_config: Dict, paradex_http_url: str, account_address: str, private_key: str
) -> str:
    """Request a Paradex JWT token for the provided Starknet account."""

    logging.info("get_jwt_token")

    chain_id = int_from_bytes(paradex_config["starknet_chain_id"].encode())
    account = get_account(
        account_address=account_address, account_key=private_key, paradex_config=paradex_config
    )

    now, expiry = get_auth_timestamps()
    message = auth_message(chain_id, now, expiry)
    signature = account.sign_message(message)
    headers = build_auth_headers(account_address, signature, now, expiry)

    url = paradex_http_url + AUTH_PATH
    logging.info("POST %s", url)
    logging.info("Headers: %s", headers)

    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers) as response:
            status_code: int = response.status
            payload: Dict = await response.json()
            if status_code != 200:
                message = "Unable to [POST] /auth"
                logging.error(message)
                logging.error("Status Code: %s", status_code)
                logging.error("Response Text: %s", payload)
            else:
                logging.info("Get JWT successful")
                logging.debug("Response: %s", payload)

            token = payload["jwt_token"]

    logging.info("get_jwt_token done")
    return token
