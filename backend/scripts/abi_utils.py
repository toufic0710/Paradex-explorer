import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from starknet_py.hash.selector import get_selector_from_name


HERE = Path(__file__).resolve().parent
DEFAULT_ABI_DIR = HERE.parent / "abis"

_ABI_FILES = {
    "paraclear": "paraclear_abi.json",
    "paravault": "paravault_abi.json",
    "oracle": "oracle_abi.json",
}


def _parse_json(data: Any) -> Any:
    """Parse JSON data, handling both string and dict inputs."""
    return json.loads(data) if isinstance(data, str) else data


def _to_hex(val: Any) -> str:
    """Convert value to hex string with 0x prefix."""
    if isinstance(val, int):
        return hex(val)
    s = str(val)
    return s if s.startswith("0x") else f"0x{s}"


def load_local_abi(name: str, abi_dir: Path = DEFAULT_ABI_DIR) -> List[Dict[str, Any]]:
    """Load ABI from local JSON file."""
    if name.endswith(".json"):
        path = abi_dir / name
    else:
        file = _ABI_FILES.get(name, f"{name}_abi.json")
        path = abi_dir / file
    
    if not path.exists():
        raise FileNotFoundError(f"ABI not found: {path}")
    
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return _parse_json(data)


def _build_selector_map(abi: List[Dict[str, Any]], item_type: str) -> Dict[str, str]:
    """Build selector -> name mapping from ABI for functions or events."""
    selector_map = {}
    for item in abi or []:
        if item.get("type") == item_type and item.get("name"):
            name = item["name"]
            candidates = {name}
            
            # For events with ::, try different name variations for Cairo events
            if item_type == "event" and "::" in name:
                parts = name.split("::")
                candidates.update([
                    parts[-1],
                    "::".join(parts[-2:]),
                    "::".join(parts[-3:])
                ])
            
            for candidate in candidates:
                try:
                    selector = _to_hex(get_selector_from_name(candidate))
                    selector_map[selector] = name  # Store canonical name
                except Exception:
                    pass
    return selector_map


def build_selector_map(abi: List[Dict[str, Any]]) -> Dict[str, str]:
    """Build selector -> function name mapping from ABI."""
    return _build_selector_map(abi, "function")


def make_event_selector_map(abi: List[Dict[str, Any]]) -> Dict[str, str]:
    """Build selector -> event name mapping from ABI."""
    return _build_selector_map(abi, "event")


def decode_account_v3_single_call(
    calldata: List[str],
    target_abi: List[Dict[str, Any]],
    selector_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Decode Account V3 single-call transaction."""
    if not calldata or len(calldata) < 4 or int(calldata[0], 16) != 1:
        raise ValueError("Not a single-call account V3 calldata payload")

    to_addr = _to_hex(calldata[1])
    selector_hex = _to_hex(calldata[2])
    data_len = int(calldata[3], 16)
    data = calldata[4: 4 + data_len]

    # Get function name
    fn_name = selector_map.get(selector_hex) if selector_map else "unknown_function"
    if fn_name == "unknown_function" and target_abi:
        fn_name = _resolve_selector_name(selector_hex, target_abi) or "unknown_function"

    return {
        "to": to_addr,
        "selector": selector_hex,
        "function": fn_name,
        "args_raw": data,
    }


def decode_events(
    receipt: Dict[str, Any], 
    event_selector_maps: Dict[str, Dict[str, str]], 
    abi_cache: Dict[str, List[Dict[str, Any]]]
) -> List[Dict[str, Any]]:
    """Decode all events from a receipt."""
    events = receipt.get("events", []) or []
    decoded_events = []
    
    for event in events:
        from_addr = _to_hex(event.get("from_address", "0x0"))
        keys = event.get("keys") or []
        data = event.get("data") or []
        
        # Get event name
        event_name = "unknown_event"
        if keys and from_addr in event_selector_maps:
            selector_hex = _to_hex(keys[0])
            event_name = event_selector_maps[from_addr].get(selector_hex, "unknown_event")
        
        # Try to decode event data
        decoded_args = None
        if from_addr in abi_cache and event_name != "unknown_event":
            event_abi = _find_event_abi_by_name(abi_cache[from_addr], event_name)
            if event_abi:
                try:
                    decoded_args = _decode_event_data(event_abi, data)
                except Exception:
                    decoded_args = None
        
        decoded_events.append({
            "from": from_addr,
            "name": event_name,
            "args": decoded_args if decoded_args is not None else {
                "data_len": len(data),
                "data_head": data[:6],
            },
        })
    
    return decoded_events


# =========================
# RPC helper functions
# =========================

async def get_class_abi(
    session,
    account,
    chain_id: str,
    rpc_url: str,
    contract_address: str,
    make_authenticated_rpc_request,
) -> List[Dict[str, Any]]:
    """Fetch ABI via authenticated RPC."""
    addr_int = int(contract_address, 16)
    res = await make_authenticated_rpc_request(
        session, account, chain_id,
        method="starknet_getClassAt",
        params=["latest", hex(addr_int)]
    )
    abi_raw = res.get("abi")
    return _parse_json(abi_raw)


async def get_selector_map(
    session,
    account,
    chain_id: str,
    rpc_url: str,
    contract_address: str,
    make_authenticated_rpc_request,
) -> Dict[str, str]:
    """Build selector map from on-chain class."""
    cls = await make_authenticated_rpc_request(
        session, account, chain_id, rpc_url,
        method="starknet_getClassAt",
        params=["latest", hex(int(contract_address, 16))]
    )

    abi_raw = cls.get("abi")
    abi = _parse_json(abi_raw) or []
    epts = cls.get("entry_points_by_type") or {}
    externals = epts.get("EXTERNAL") or epts.get("external") or []

    selector_map = {}
    for ep in externals:
        sel = ep.get("selector")
        sel_hex = _to_hex(sel)
        name = ep.get("name")
        if not name and "function_idx" in ep:
            idx = ep["function_idx"]
            if isinstance(idx, int) and 0 <= idx < len(abi):
                name = abi[idx].get("name")
        if name:
            selector_map[sel_hex] = name
    return selector_map


# =========================
# Helper functions
# =========================

def _resolve_selector_name(selector_hex: str, abi: List[Dict[str, Any]]) -> Optional[str]:
    """Resolve selector to function name from ABI."""
    target = int(selector_hex, 16)
    for item in abi or []:
        if item.get("type") == "function" and item.get("name"):
            try:
                if get_selector_from_name(item["name"]) == target:
                    return item["name"]
            except Exception:
                pass
    return None


def _find_event_abi_by_name(abi: List[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    """Find event ABI by name."""
    for item in abi or []:
        if item.get("type") == "event" and item.get("name") == name:
            return item
    return None


def _decode_event_data(event_abi: Dict[str, Any], data: List[str]) -> Dict[str, Any]:
    """Decode event data using ABI."""
    inputs = event_abi.get("inputs") or []
    result = {}
    i = 0
    
    for inp in inputs:
        type_str = inp.get("type") or inp.get("type_name") or inp.get("type_string") or ""
        name = inp.get("name") or f"arg_{i}"
        
        # Simple decoding - just convert to int or hex
        try:
            if "u256" in type_str and i + 1 < len(data):
                # u256 = 2 felts (low, high)
                low = int(data[i], 16)
                high = int(data[i + 1], 16)
                result[name] = (high << 128) + low
                i += 2
            elif any(x in type_str for x in ["u128", "u64", "u32", "usize", "isize"]):
                result[name] = int(data[i], 16)
                i += 1
            else:
                # Default: try int, fallback to hex
                try:
                    result[name] = int(data[i], 16)
                except ValueError:
                    result[name] = _to_hex(data[i])
                i += 1
        except (IndexError, ValueError):
            result[name] = _to_hex(data[i]) if i < len(data) else "0x0"
            i += 1
    
    # Add extra data if any
    if i < len(data):
        result["_extra"] = data[i:]
    
    return result


# =========================
# ABI Management Functions
# =========================

def load_and_prepare_abis(abi_names: List[str]) -> Dict[str, Any]:
    abis = {}
    selector_maps = {}
    event_selector_maps = {}
    all_abis = []
    
    for abi_name in abi_names:
        try:
            # Load ABI
            abi_data = load_local_abi(abi_name)
            abis[abi_name] = abi_data
            all_abis.extend(abi_data)
            
            # Build selector maps
            selector_maps[abi_name] = build_selector_map(abi_data)
            event_selector_maps[abi_name] = make_event_selector_map(abi_data)
            
        except FileNotFoundError as e:
            print(f"Warning: Could not load ABI '{abi_name}': {e}")
            abis[abi_name] = []
            selector_maps[abi_name] = {}
            event_selector_maps[abi_name] = {}
    
    return {
        "abis": abis,
        "selector_maps": selector_maps,
        "event_selector_maps": event_selector_maps,
        "all_abis": all_abis
    }


def create_event_selector_maps_by_address(
    event_selector_maps: Dict[str, Dict[str, str]], 
    address_mapping: Dict[str, str]
) -> Dict[str, Dict[str, str]]:
    result = {}
    for abi_name, address in address_mapping.items():
        if abi_name in event_selector_maps:
            result[address] = event_selector_maps[abi_name]
    return result