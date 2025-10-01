"""Utilities for sharing a single aiohttp session across the backend."""

from __future__ import annotations

import asyncio
from typing import Optional

import aiohttp

_session: Optional[aiohttp.ClientSession] = None
_session_lock = asyncio.Lock()


async def get_shared_session() -> aiohttp.ClientSession:
    """Return a shared aiohttp session, creating it on first use."""
    global _session
    if _session is None or _session.closed:
        async with _session_lock:
            if _session is None or _session.closed:
                _session = aiohttp.ClientSession()
    return _session


async def close_shared_session() -> None:
    """Close the shared aiohttp session if it is open."""
    global _session
    if _session is not None and not _session.closed:
        await _session.close()
    _session = None
