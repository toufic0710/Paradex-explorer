"""FastAPI application exposing Paradex onboarding helpers."""

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional, Tuple, Union

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starknet_py.net.signer.stark_curve_signer import KeyPair

from .auth import get_jwt_token
from .utils import get_acc_contract_address_and_call_data
from .shared.api_client import get_paradex_config
from .shared.http_session import close_shared_session, get_shared_session
from .onboarding import (
    get_account_infos,
    get_balance,
    get_fills,
    get_open_orders,
    get_open_positions,
    get_orders_history,
    get_vaults_balance,
)

# Configuration
PARADEX_HTTP_URL = "https://api.testnet.paradex.trade/v1"
SESSION_TIMEOUT = 10 * 60  # 10 minutes
CORS_ORIGINS = [
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://localhost:5173",
    "http://localhost:8080",
]

logger = logging.getLogger(__name__)



@asynccontextmanager
async def lifespan(app: FastAPI):
    await get_shared_session()
    try:
        yield
    finally:
        await close_shared_session()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory sessions: session_id -> { jwt, exp, l2 }
SESSIONS: Dict[str, Dict[str, Any]] = {}


class AuthIn(BaseModel):
    """Paradex private key."""
    paradex_private_key: str


def _extract_list_from_response(data: Union[Dict[str, Any], List[Any]]) -> List[Any]:
    """Extract list from various API response formats."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        # Try common keys
        for key in ["results", "data", "orders"]:
            if key in data:
                return data[key]
    return []


async def _http_json(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    json: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Make HTTP request and return status and JSON data."""
    session = await get_shared_session()
    async with session.request(method, url, headers=headers, json=json) as r:
        data = await r.json(content_type=None)
        return r.status, data


@app.get("/api/config")
async def api_config() -> Dict[str, str]:
    """Get Paradex chain configuration."""
    cfg = await get_paradex_config(PARADEX_HTTP_URL)
    return {
        "chainId": cfg.get("starknet_chain_id") or cfg.get("chainId"),
        "starknet_fullnode_rpc_url": cfg.get("starknet_fullnode_rpc_url"),
    }

@app.post("/api/auth")
async def api_auth(p: AuthIn) -> Dict[str, Any]:
    """Authenticate user and return session with account data."""
    logger.info("Authenticating user")

    # Load Paradex config
    paradex_config = await get_paradex_config(PARADEX_HTTP_URL)

    # Get Paradex account address
    paradex_key_pair = KeyPair.from_private_key(p.paradex_private_key)
    paradex_account_address = get_acc_contract_address_and_call_data(
        paradex_config['paraclear_account_proxy_hash'],
        paradex_config['paraclear_account_hash'],
        hex(paradex_key_pair.public_key),
    )

    # Get JWT token for private endpoints
    logger.info("Getting JWT token")
    paradex_jwt = await get_jwt_token(
        paradex_config,
        PARADEX_HTTP_URL,
        paradex_account_address,
        p.paradex_private_key,
    )

    # Fetch account data concurrently
    logger.info("Fetching account data")
    (
        account,
        open_positions,
        orders_history,
        balance,
        open_orders,
        fills,
    ) = await asyncio.gather(
        get_account_infos(PARADEX_HTTP_URL, paradex_jwt),
        get_open_positions(PARADEX_HTTP_URL, paradex_jwt),
        get_orders_history(PARADEX_HTTP_URL, paradex_jwt),
        get_balance(PARADEX_HTTP_URL, paradex_jwt),
        get_open_orders(PARADEX_HTTP_URL, paradex_jwt),
        get_fills(PARADEX_HTTP_URL, paradex_jwt),
    )

    # Create session
    now = int(time.time())
    sid = str(uuid.uuid4())
    SESSIONS[sid] = {
        "jwt": paradex_jwt,
        "exp": now + SESSION_TIMEOUT,
        "l2": paradex_account_address,
    }

    logger.info(f"Session created: {sid}")
    return {
        "session_id": sid,
        "l2_address": paradex_account_address,
        "expires_in": SESSION_TIMEOUT,
        "account": account,
        "positions": open_positions,
        "orders_history": orders_history,
        "balance": balance,
        "open_orders": open_orders,
        "fills": fills,
    }


def _get_session(session_id: str) -> Dict[str, Any]:
    """Get session by ID, validating it exists and hasn't expired."""
    sess = SESSIONS.get(session_id)
    if not sess:
        raise HTTPException(401, "Invalid session")
    if time.time() >= sess["exp"]:
        raise HTTPException(401, "Session expired")
    return sess


async def _proxy_private(path: str, session_id: str) -> Dict[str, Any]:
    """Proxy request to private Paradex API endpoint."""
    sess = _get_session(session_id)
    headers = {"Authorization": f"Bearer {sess['jwt']}"}
    status, data = await _http_json("GET", f"{PARADEX_HTTP_URL}{path}", headers=headers)
    if status != 200:
        raise HTTPException(status, data)
    return data


@app.get("/api/account")
async def api_account(session_id: str = Query(...)) -> Dict[str, Any]:
    """Get account information."""
    return await _proxy_private("/account", session_id)


@app.get("/api/orders")
async def api_orders(session_id: str = Query(...)) -> List[Any]:
    """Get open orders."""
    data = await _proxy_private("/orders", session_id)
    return _extract_list_from_response(data)


@app.get("/api/fills")
async def api_fills(session_id: str = Query(...)) -> List[Any]:
    """Get fills."""
    data = await _proxy_private("/fills", session_id)
    return _extract_list_from_response(data)


@app.get("/api/positions")
async def api_positions(session_id: str = Query(...)) -> List[Any]:
    """Get open positions."""
    data = await _proxy_private("/positions", session_id)
    return _extract_list_from_response(data)


@app.get("/api/orders-history")
async def api_orders_history(session_id: str = Query(...)) -> List[Any]:
    """Get orders history."""
    data = await _proxy_private("/orders-history", session_id)
    return _extract_list_from_response(data)


@app.get("/api/vaults/balance")
async def api_vaults_balance(session_id: str = Query(...)) -> Dict[str, Any]:
    """Get vaults balance."""
    return await _proxy_private("/vaults/balance", session_id)


@app.get("/api/balance")
async def api_balance(session_id: str = Query(...)) -> Dict[str, Any]:
    """Get account balance."""
    return await _proxy_private("/balance", session_id)
