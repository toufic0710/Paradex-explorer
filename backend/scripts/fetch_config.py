"""Simple utility script to fetch the Paradex oracle contract address and config."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, Tuple

import aiohttp


async def fetch_oracle_address() -> Tuple[str, Dict[str, Any]]:
    """Return the oracle contract address and full config from the Paradex config payload."""
    
    url = "https://api.testnet.paradex.trade/v1/system/config"
    timeout = aiohttp.ClientTimeout(total=15)
    headers = {"User-Agent": "paradex-oracle-fetcher/1.0"}

    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        try:
            async with session.get(url) as response:
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status}: {await response.text()}")
                
                payload: Dict[str, Any] = await response.json(content_type=None)
                
                if "oracle_address" not in payload:
                    raise RuntimeError("Missing 'oracle_address' in config response")
                
                oracle_address_raw = payload["oracle_address"]
                if isinstance(oracle_address_raw, int):
                    oracle_address = hex(oracle_address_raw)
                else:
                    oracle_address = str(oracle_address_raw)
                
                return oracle_address, payload
                
        except aiohttp.ClientError as exc:
            raise RuntimeError(f"Network error: {exc}")


async def main() -> None:
    oracle_address, config = await fetch_oracle_address()
    
    print(f"Oracle address: {oracle_address}")
    print("\nFull config:")
    print(json.dumps(config, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
