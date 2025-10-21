#!/usr/bin/env python3
"""
Decode real Paraclear transactions on Paradex by using the authenticated RPC proxy
(EIP-712 signed requests with Poseidon hashing), and map function selectors to names
using the on-chain ABI.

Env vars:
  - PARADEX_PRIVKEY (hex, required)
  - PARADEX_ACCOUNT_ADDRESS (hex, required)
  - PARADEX_RPC_URL (optional, full URL incl. /rpc/v0_7; default testnet)
  - PARADEX_CHAIN_ID (optional, hex; default testnet chain id)
  - N_BLOCKS (optional, default 10)
"""

from __future__ import annotations

import os
import json
import asyncio
from typing import Any, Dict, List, Optional

import aiohttp

from abi_utils import load_and_prepare_abis, create_event_selector_maps_by_address, decode_events
from auth import make_authenticated_rpc_request, make_plain_rpc_request

from starknet_py.net.full_node_client import FullNodeClient
from starknet_py.net.account.account import Account
from starknet_py.net.models.address import parse_address
from starknet_py.net.signer.stark_curve_signer import KeyPair
from starknet_py.hash.selector import get_selector_from_name


#DEFAULT_RPC_URL = "https://pathfinder.api.testnet.paradex.trade/rpc/v0_8"
DEFAULT_RPC_URL = "https://rpc.api.prod.paradex.trade/rpc/v0_8"
DEFAULT_CHAIN_ID = "0x505249564154455f534e5f50415241434c4541525f4d41494e4e4554" 





def ensure_hex_prefix(value: str) -> str:
    return value if value.startswith("0x") else "0x" + value





async def analyze_blocks(
    rpc_url: str,
    chain_id: str,
    account_address: str,
    private_key_hex: str,
    n_blocks: int = 2,
) -> None:
    key_pair = KeyPair.from_private_key(int(private_key_hex, 16))
    dummy_client = FullNodeClient(node_url=rpc_url)  # required by Account ctor, but not used for calls
    account = Account(
        client=dummy_client,
        address=parse_address(account_address),
        key_pair=key_pair,
        chain=chain_id,
    )

    async with aiohttp.ClientSession() as session:
        
        # === Load and prepare ABIs ===
        abi_data = load_and_prepare_abis(["paraclear"])
        event_selector_maps_by_name = abi_data["event_selector_maps"]
        paraclear_addr = "0x3ca9388f8d4e04adecbd7b06b9b24a33030a593522248a7bddd87afc0b61a0c"
        address_mapping = {
            "paraclear": paraclear_addr,
        }
        event_selector_maps = create_event_selector_maps_by_address(
            event_selector_maps_by_name, 
            address_mapping
        )
        abi_cache: Dict[str, List[Dict[str, Any]]] = {}


        """latest_block_num = await make_authenticated_rpc_request(
            session, account, chain_id, 
            "starknet_blockNumber", 
            [])
        print(f"Latest block: {latest_block_num}")


        block = await make_authenticated_rpc_request(
            session, account, chain_id,
            "starknet_getBlockWithTxs",
            [{"block_number": 1057427}]
        )
        txs = block.get("transactions", [])
        print(f"\nBlock {latest_block_num}: {len(txs)} txs")"""
        

        ### === Get transaction and receipt by hash ===

        my_tx_hash = "0x7b0452a0f98bfcf0eb0784facfe21a4892bf9fb9c633c23b0abcd2490d08774" # https://voyager.prod.paradex.trade/tx/0x7b0452a0f98bfcf0eb0784facfe21a4892bf9fb9c633c23b0abcd2490d08774
        
        
        my_tx_auth = await make_authenticated_rpc_request(
            session, account, chain_id,
            "starknet_getTransactionByHash",
            [my_tx_hash]
        )
        """print("\n Transaction auth :")
        print(json.dumps(my_tx_auth, indent=2))"""
        my_receipt_auth = await make_authenticated_rpc_request(
                session, account, chain_id,
                "starknet_getTransactionReceipt",
                [my_tx_hash]
            )
        my_ev_out_auth = decode_events(my_receipt_auth, event_selector_maps, abi_cache)
        print("\n Events decoded auth :")
        print(json.dumps({
            "receipt_tx": my_tx_hash,
            "n_events": len(my_receipt_auth.get("events", [])),
            "events_decoded": my_ev_out_auth
        }, indent=2))

        my_tx_plain = await make_plain_rpc_request(
            session,
            "starknet_getTransactionByHash",
            [my_tx_hash]
        )
        #print("\n Transaction plain :")
        #print(json.dumps(my_tx_plain, indent=2))

        my_receipt_plain = await make_plain_rpc_request(
            session,
            "starknet_getTransactionReceipt",
            [my_tx_hash]
        )

        my_ev_out_plain = decode_events(my_receipt_plain, event_selector_maps, abi_cache)
        """print(" \n Events decoded plain :")
        print(json.dumps({
            "receipt_tx": my_tx_hash,
            "n_events": len(my_receipt_plain.get("events", [])),
            "events_decoded": my_ev_out_plain[:6] 
        }, indent=2))"""
        
        print("=== COMPARAISON ===")
        compare_json_objects(my_ev_out_auth, my_ev_out_plain, "AUTH", "PLAIN")
        
        

        


        ### === Get account state ===

        account_address = "0x24fed8cbad3dfd9a9e4f1053401c1f7c22252d40a9b7bb5178cd29dc14fe0a9"
        contract_address = "0x03ca9388f8d4e04adecbd7b06b9b24a33030a593522248a7bddd87afc0b61a0c"  # Paraclear mainnet        
        params = {
            "block_id": {"block_number": 1057427},
            "request": {
                "contract_address": contract_address,
                "entry_point_selector": hex(get_selector_from_name("getAccountState")),
                "calldata": [account_address]
            }
        }
        result = await make_authenticated_rpc_request(
            session, account, chain_id,
            "starknet_call",
            params
        )

        print("\n Account state :")
        print(json.dumps(result, indent=2)) #https://voyager.prod.paradex.trade/contract/0x03ca9388f8d4e04adecbd7b06b9b24a33030a593522248a7bddd87afc0b61a0c#readContract





def compare_json_objects(obj1, obj2, label1="OBJ1", label2="OBJ2", path=""):
    
    if isinstance(obj1, dict):
        all_keys = set(obj1.keys()) | set(obj2.keys())
        for key in sorted(all_keys):
            new_path = f"{path}.{key}" if path else key
            if key not in obj1:
                print(f"false  {new_path}: {label1}=MISSING, {label2}={obj2[key]}")
            elif key not in obj2:
                print(f"false  {new_path}: {label1}={obj1[key]}, {label2}=MISSING")
            else:
                compare_json_objects(obj1[key], obj2[key], label1, label2, new_path)
    
    elif isinstance(obj1, list):
        max_len = max(len(obj1), len(obj2))
        for i in range(max_len):
            new_path = f"{path}[{i}]"
            if i >= len(obj1):
                print(f"false  {new_path}: {label1}=MISSING, {label2}={obj2[i]}")
            elif i >= len(obj2):
                print(f"false  {new_path}: {label1}={obj1[i]}, {label2}=MISSING")
            else:
                compare_json_objects(obj1[i], obj2[i], label1, label2, new_path)
    
    else:
        # Valeurs primitives
        is_equal = obj1 == obj2
        status = "true " if is_equal else "false"
        print(f"{status}  {path}: {label1}={obj1}, {label2}={obj2}")

            



if __name__ == "__main__":
    import sys
    import logging

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    priv = os.getenv("PARADEX_PRIVKEY")
    acct = os.getenv("PARADEX_ACCOUNT_ADDRESS")
    if not priv or not acct:
        print("Set PARADEX_PRIVKEY and PARADEX_ACCOUNT_ADDRESS in your environment.")
        sys.exit(1)

    rpc_url = os.getenv("PARADEX_RPC_URL", DEFAULT_RPC_URL).strip()
    chain_id = os.getenv("PARADEX_CHAIN_ID", DEFAULT_CHAIN_ID).strip()
    n_blocks = int(os.getenv("N_BLOCKS", "2"))

    auth_n = int(os.getenv("AUTH_N", n_blocks))  
    plain_n = int(os.getenv("PLAIN_N", n_blocks))  

    async def main():
        await analyze_blocks(
            rpc_url=rpc_url,
            chain_id=chain_id,
            account_address=ensure_hex_prefix(acct),
            private_key_hex=ensure_hex_prefix(priv),
            n_blocks=auth_n,
        )

    asyncio.run(main())