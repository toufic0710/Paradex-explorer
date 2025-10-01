"""Helpers to onboard Paradex accounts and fetch account information."""

import asyncio
import logging
import os
import traceback
from typing import Any, Dict, List, Union

from starknet_py.common import int_from_bytes

from .auth import get_jwt_token
from .utils import (
    build_onboarding_message,
    generate_paradex_account,
    get_account,
    get_l1_eth_account,
)
from .shared.api_client import get_paradex_config
from .shared.http_session import get_shared_session

paradex_http_url = "https://api.testnet.paradex.trade/v1"


async def perform_onboarding(
    paradex_config: Dict,
    paradex_http_url: str,
    account_address: str,
    private_key: str,
    ethereum_account: str,
):
    chain_id = int_from_bytes(paradex_config["starknet_chain_id"].encode())
    account = get_account(account_address, private_key, paradex_config)

    message = build_onboarding_message(chain_id)
    sig = account.sign_message(message)

    headers = {
        "PARADEX-ETHEREUM-ACCOUNT": ethereum_account,
        "PARADEX-STARKNET-ACCOUNT": account_address,
        "PARADEX-STARKNET-SIGNATURE": f'["{sig[0]}","{sig[1]}"]',
    }

    url = paradex_http_url + '/onboarding'
    body = {'public_key': hex(account.signer.public_key)}

    logging.info(f"POST {url}")
    logging.info(f"Headers: {headers}")
    logging.info(f"Body: {body}")

    session = await get_shared_session()
    async with session.post(url, headers=headers, json=body) as response:
        status_code: int = response.status
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Onboarding successful")
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return response


async def get_open_orders(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/orders'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Open Orders successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []

async def get_account_infos(
    paradex_http_url: str,
    paradex_jwt: str,
) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/account'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Account successful")
            if isinstance(response, dict):
                for key in ("result", "results", "data"):
                    value = response.get(key)
                    if value is not None:
                        return value
            return response
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return {}

async def get_open_positions(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/positions'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Open Positions successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []

async def get_orders_history(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/orders-history'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Orders History successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []


async def get_fills(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/fills'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Fills successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []

async def get_vaults_balance(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/vaults/balance'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Vaults Balance successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []

async def get_balance(
    paradex_http_url: str,
    paradex_jwt: str,
) -> List[Dict]:
    headers = {"Authorization": f"Bearer {paradex_jwt}"}

    url = paradex_http_url + '/balance'

    logging.info(f"GET {url}")
    logging.info(f"Headers: {headers}")

    session = await get_shared_session()
    async with session.get(url, headers=headers) as response:
        status_code: int = response.status
        response: Dict = await response.json()
        if status_code == 200:
            logging.info(f"Success: {response}")
            logging.info("Get Balance successful")
            return response["results"]
        else:
            logging.error(f"Status Code: {status_code}")
            logging.error(f"Response Text: {response}")
            logging.error("Unable to POST /onboarding")
    return []




async def main(eth_private_key_hex: str) -> None:
    # Initialize Ethereum account
    _, eth_account = get_l1_eth_account(eth_private_key_hex)

    # Load Paradex config
    paradex_config = await get_paradex_config(paradex_http_url)

    # Generate Paradex account (only local)
    paradex_account_address, paradex_account_private_key_hex = generate_paradex_account(
        paradex_config, eth_account.key.hex()
    )

    # Onboard generated Paradex account
    logging.info("Onboarding...")
    await perform_onboarding(
        paradex_config,
        paradex_http_url,
        paradex_account_address,
        paradex_account_private_key_hex,
        eth_account.address,
    )

    # Get a JWT token to interact with private endpoints
    logging.info("Getting JWT...")
    paradex_jwt = await get_jwt_token(
        paradex_config,
        paradex_http_url,
        paradex_account_address,
        paradex_account_private_key_hex,
    )

    # Get account's open orders using the JWT token
    logging.info("Getting account's open orders...")
    open_orders = await get_open_orders(paradex_http_url, paradex_jwt)

    print(f"Open Orders: {open_orders}")

    # Get account's open positions using the JWT token
    logging.info("Getting account's open positions...")
    open_positions = await get_open_positions(paradex_http_url, paradex_jwt)

    print(f"Open Positions: {open_positions}")


if __name__ == "__main__":
    # Logging
    logging.basicConfig(
        level=os.getenv("LOGGING_LEVEL", "INFO"),
        format="%(asctime)s.%(msecs)03d | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Load environment variables
    eth_private_key_hex = os.getenv("ETHEREUM_PRIVATE_KEY", "")

    # Run main
    try:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(main(eth_private_key_hex))
    except Exception as exc:
        logging.error("Local Main Error")
        logging.error(exc)
        traceback.print_exc()
