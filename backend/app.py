"""FastAPI application exposing Paradex onboarding helpers."""

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from starknet_py.net.signer.stark_curve_signer import KeyPair

# ==== ⬇️ tes utilitaires existants (mêmes imports que dans ton onboarding.py) ====
from .auth import get_jwt_token
from .utils import generate_paradex_account, get_l1_eth_account, get_acc_contract_address_and_call_data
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
    perform_onboarding,
)
# ================================================================================

paradex_http_url = "https://api.testnet.paradex.trade/v1"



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
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:5173",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# sessions éphémères en mémoire: sid -> { jwt, exp, l2, eth }
SESSIONS: Dict[str, Dict[str, Any]] = {}


class AuthIn(BaseModel):
    """Paradex private key."""
    paradex_private_key: str


async def _http_json(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    json: Optional[Dict[str, Any]] = None,
):
    session = await get_shared_session()
    async with session.request(method, url, headers=headers, json=json) as r:
        data = await r.json(content_type=None)
        return r.status, data


@app.get("/api/config")
async def api_config():
    cfg = await get_paradex_config(paradex_http_url)  # tu l’as déjà dans ton projet
    # renvoi "friendly" pour le frontend
    return {
        "chainId": cfg.get("starknet_chain_id") or cfg.get("chainId"),
        "starknet_fullnode_rpc_url": cfg.get("starknet_fullnode_rpc_url"),
    }

@app.post("/api/auth")
async def api_auth(p: AuthIn):

    # Load Paradex config
    paradex_config = await get_paradex_config(paradex_http_url)

    # Get Paradex account address
    paradex_account_private_key_hex = p.paradex_private_key
    paradex_key_pair = KeyPair.from_private_key(paradex_account_private_key_hex)
    paradex_account_address = get_acc_contract_address_and_call_data(
        paradex_config['paraclear_account_proxy_hash'],
        paradex_config['paraclear_account_hash'],
        hex(paradex_key_pair.public_key),
    )

    # Get a JWT token to interact with private endpoints
    print("Getting JWT...")
    paradex_jwt = await get_jwt_token(
        paradex_config,
        paradex_http_url,
        paradex_account_address,
        paradex_account_private_key_hex,
    )

    # Get account information using the JWT token
    print("Getting account...")
    #print(f"Account: {account}")

    # Get account's open positions using the JWT token
    print("Getting account's open positions...")
    #print(f"Open Positions: {open_positions}")

    # Get account's orders history using the JWT token
    print("Getting account's orders history...")
    #print(f"Orders History: {orders_history}")

    # Get account's vaults balance using the JWT token
    #print("Getting account's vaults balance...")
    #vaults_balance = await get_vaults_balance(paradex_http_url, paradex_jwt)
    #print(f"Vaults Balance: {vaults_balance}")

    # Get account's balance using the JWT token
    print("Getting account's balance...")
    #print(f"Balance: {balance}")

    # Get account's open orders using the JWT token
    print("Getting account's open orders...")
    #print(f"Open Orders: {open_orders}")

    # Get account's fills using the JWT token
    print("Getting account's fills...")
    #print(f"Fills: {fills}")

    (
        account,
        open_positions,
        orders_history,
        balance,
        open_orders,
        fills,
    ) = await asyncio.gather(
        get_account_infos(paradex_http_url, paradex_jwt),
        get_open_positions(paradex_http_url, paradex_jwt),
        get_orders_history(paradex_http_url, paradex_jwt),
        get_balance(paradex_http_url, paradex_jwt),
        get_open_orders(paradex_http_url, paradex_jwt),
        get_fills(paradex_http_url, paradex_jwt),
    )

    now = int(time.time())
    sid = str(uuid.uuid4())
    SESSIONS[sid] = {
        "jwt": paradex_jwt,
        "exp": now + 10 * 60,  # 10 min
        "l2": paradex_account_address,
        #"eth": eth_account.address,
    }

    # 8) Return JSON to frontend
    return {
        "session_id": sid,
        #"ethereum_address": eth_account.address,
        "l2_address": paradex_account_address,
        "expires_in": 10 * 60,
        "account": account,
        "positions": open_positions,
        "orders_history": orders_history,
        #"vaults_balance": vaults_balance,
        "balance": balance,
        "open_orders": open_orders,
        "fills": fills,
    }


def _get_session(session_id: str):
    sess = SESSIONS.get(session_id)
    if not sess:
        raise HTTPException(401, "Invalid session")
    if time.time() >= sess["exp"]:
        raise HTTPException(401, "Session expired")
    return sess


async def _proxy_private(path: str, session_id: str):
    sess = _get_session(session_id)
    headers = {"Authorization": f"Bearer {sess['jwt']}"}
    status, data = await _http_json("GET", f"{paradex_http_url}{path}", headers=headers)
    if status != 200:
        raise HTTPException(status, data)
    return data


@app.get("/api/account")
async def api_account(session_id: str = Query(...)):
    return await _proxy_private("/account", session_id)

@app.get("/api/orders")
async def api_orders(session_id: str = Query(...)):
    return await _proxy_private("/orders", session_id)


@app.get("/api/fills")
async def api_fills(session_id: str = Query(...)):
    return await _proxy_private("/fills", session_id)

# app.py  (keep ONE definition)
@app.get("/api/positions")
async def api_positions(session_id: str = Query(...)):
    logging.info("GET /api/positions called")  # <- sanity log
    data = await _proxy_private("/positions", session_id)
    logging.info(f"Raw positions from Paradex: {data!r}")

    # Always return a list for the frontend
    if isinstance(data, dict) and "results" in data:
        return data["results"]
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    if isinstance(data, list):
        return data
    return []

@app.get("/api/orders-history")
async def api_orders_history(session_id: str = Query(...)):
    data = await _proxy_private("/orders-history", session_id)
    if isinstance(data, dict) and "orders" in data:
        return data["orders"]
    if isinstance(data, dict) and "results" in data:
        return data["results"]
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    if isinstance(data, list):
        return data
    return []



# Vaults balance
@app.get("/api/vaults/balance")
async def api_vaults_balance(session_id: str = Query(...)):
    return await _proxy_private("/vaults/balance", session_id)

# Account balance
@app.get("/api/balance")
async def api_balance(session_id: str = Query(...)):
    return await _proxy_private("/balance", session_id)
