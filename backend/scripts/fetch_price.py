#!/usr/bin/env python3
import requests
from datetime import datetime

RPC_URL = "https://pathfinder.api.testnet.paradex.trade/rpc/v0_8"
ORACLE_ADDRESS = "0x7e6ebfbd4538f082fd3469437ebe28c1bd26a7d11c2de76174bdfff1668576"
GET_VALUE_SELECTOR = "0x26813d396fdb198e9ead934e4f7a592a8b88a059e45ab0eb6ee53494e8d45b0"

def main():
    market = "HYPE-USD-PERP"
    market_felt = hex(int.from_bytes(market.encode(), "big"))

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "starknet_call",
        "params": [
            {
                "contract_address": ORACLE_ADDRESS,
                "entry_point_selector": GET_VALUE_SELECTOR,
                "calldata": [market_felt],
            },
            "latest",
        ],
    }

    r = requests.post(RPC_URL, json=payload, timeout=30)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"])

    result = data["result"]
    asset_value = int(result[1], 16)
    decimals = int(result[2], 16)
    timestamp_ns = int(result[3], 16)

    price = asset_value / (10**decimals)
    ts = datetime.utcfromtimestamp(timestamp_ns / 1e9)

    print(f"Market: {market}")
    print(f"Price:  {price}")
    print(f"Last updated: {ts.isoformat()}Z")

if __name__ == "__main__":
    main()
