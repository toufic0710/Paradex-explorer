#!/usr/bin/env python3
"""
Authentication utilities for Paradex RPC requests.
Handles EIP-712 typed data signing and authenticated RPC calls.
"""

import json
import time
import aiohttp
from typing import Any, Dict, List, Optional
from poseidon_py.poseidon_hash import poseidon_hash_many
from starknet_py.net.account.account import Account
from starknet_py.serialization.data_serializers.byte_array_serializer import ByteArraySerializer


def build_auth_message(chain_id: str, account: str, json_payload: str, signature_timestamp: int, signature_version: str):
    """Build EIP-712 typed data for authentication"""
    byte_array_serializer = ByteArraySerializer()
    input_felts = byte_array_serializer.serialize(json_payload)
    payload_hash = poseidon_hash_many(input_felts)
    
    return {
        "message": {
            "account": account,
            "payload": payload_hash,
            "timestamp": signature_timestamp,
            "version": signature_version
        },
        "domain": {
            "name": "Paradex",
            "chainId": chain_id,
            "version": "1"
        },
        "primaryType": "Request",
        "types": {
            "StarkNetDomain": [
                {"name": "name", "type": "felt"},
                {"name": "chainId", "type": "felt"},
                {"name": "version", "type": "felt"}
            ],
            "Request": [
                {"name": "account", "type": "felt"},
                {"name": "payload", "type": "felt"},
                {"name": "timestamp", "type": "felt"},
                {"name": "version", "type": "felt"}
            ]
        }
    }


async def make_authenticated_rpc_request(
    session: aiohttp.ClientSession, 
    account: Account, 
    chain_id: str, 
    method: str, 
    params: list = None, 
    rpc_version: str = "v0_8"
):
    """Make an authenticated RPC request through the proxy"""
    
    # Prepare RPC payload
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or [],
        "id": 1
    }
    json_payload = json.dumps(payload)
    
    # Create signature
    signature_timestamp = int(time.time())
    signature_version = "1.0.0"
    
    # Build typed data
    typed_data = build_auth_message(chain_id, hex(account.address), json_payload, signature_timestamp, signature_version)
    
    # Sign the message
    signature = account.sign_message(typed_data)
    
    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "PARADEX-STARKNET-ACCOUNT": hex(account.address),
        "PARADEX-STARKNET-SIGNATURE": json.dumps([hex(coord) for coord in signature]),
        "PARADEX-STARKNET-SIGNATURE-TIMESTAMP": str(signature_timestamp),
        "PARADEX-STARKNET-SIGNATURE-VERSION": signature_version
    }

    rpc_url = f"https://rpc.api.prod.paradex.trade/rpc/{rpc_version}"
    async with session.post(rpc_url, data=json_payload, headers=headers, timeout=60) as resp:
        data = await resp.json(content_type=None)
        if "error" in data:
            raise RuntimeError(f"RPC error for {method}: {data['error']}")
        return data.get("result")


async def make_plain_rpc_request(
    session: aiohttp.ClientSession,
    method: str,
    params: list | None = None,
    rpc_version: str = "v0_8",
    rpc_url: str | None = None,
):
    """
    Same as make_authenticated_rpc_request but WITHOUT auth headers.
    Useful to compare masked vs unmasked views from the proxy.
    """
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or [],
        "id": 1,
    }
    rpc_url = f"https://rpc.api.prod.paradex.trade/rpc/{rpc_version}"
    headers = {"Content-Type": "application/json"}

    async with session.post(rpc_url, data=json.dumps(payload), headers=headers, timeout=60) as resp:
        text = await resp.text()
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError(f"Non-JSON RPC response ({resp.status}): {text[:300]}")
        if "error" in data:
            raise RuntimeError(f"RPC error for {method}: {data['error']}")
        return data.get("result")
