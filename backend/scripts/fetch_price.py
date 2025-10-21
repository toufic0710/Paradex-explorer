#!/usr/bin/env python3
import requests
from datetime import datetime
from starknet_py.hash.selector import get_selector_from_name

RPC_URL = "https://rpc.api.prod.paradex.trade/rpc/v0_8"
PARACLEAR_ADDRESS = "0x3ca9388f8d4e04adecbd7b06b9b24a33030a593522248a7bddd87afc0b61a0c"
ORACLE_ADDRESS = "0x662d75749ee4b4afa63f891308cb0bae63ce10999d1c332d92b53eb9ac0a0d3"  # Oracle mainnet
GET_VALUE_SELECTOR = "0x26813d396fdb198e9ead934e4f7a592a8b88a059e45ab0eb6ee53494e8d45b0"

def main():
    market = "BTC-USD-PERP"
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
