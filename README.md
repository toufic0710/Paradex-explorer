# Paradex Demo Application

This repository contains a minimal end-to-end demo for onboarding a Paradex testnet account and browsing private account data. It is composed of a FastAPI backend that talks to the Paradex HTTP API and a static frontend that consumes the backend endpoints.

## Repository layout

- `backend/` – FastAPI application, onboarding helpers, and supporting modules shared by both the API and the CLI tooling.
- `frontend/` – Static HTML/JS dashboard that interacts with the backend.

## Prerequisites

- Python 3.9 or newer
- A Paradex testnet private key (hex-encoded) that can sign requests against `https://api.testnet.paradex.trade/v1`
- (Optional for CLI usage) An Ethereum private key for generating a matching Paradex account during onboarding

## Running the backend

Create and activate a virtual environment, install dependencies, and start the development server:

```bash
python3.9 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
export PYTHONPATH="$PWD:$PYTHONPATH"
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```

The backend exposes the following endpoints:

- `POST /api/auth` – Accepts `{ "paradex_private_key": "0x…" }`, exchanges it for a Paradex JWT, and returns account data plus a short-lived session identifier.
- `GET /api/config` – Fetches Paradex chain configuration used by the frontend.
- `GET /api/account`, `/api/balance`, `/api/orders`, `/api/orders-history`, `/api/fills`, `/api/positions`, `/api/vaults/balance` – Proxy Paradex private API resources. Each endpoint requires the `session_id` query parameter obtained from `/api/auth`.

All requests are routed to the Paradex testnet base URL defined in `backend/app.py`.

## Running the frontend

The frontend is a static site that expects the backend to be reachable at `http://127.0.0.1:8000`. Serve it from the repository root while the backend is running:

```bash
python3.9 -m http.server 5500 --directory frontend
```

Then open `http://127.0.0.1:5500/index.html` in a browser to complete the onboarding flow and browse account information.

## CLI onboarding helper

A script version of the onboarding flow is available for automation and debugging:

```bash
export ETHEREUM_PRIVATE_KEY="0x..."  # required to derive the Paradex account
python -m backend.onboarding
```

The script provisions a Paradex testnet account, completes onboarding, retrieves a JWT, and prints sample data (open orders and positions). Review `backend/onboarding.py` for implementation details.
