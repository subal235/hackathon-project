# app/services/qubic_client.py

import os
from typing import Dict, Any, Optional

import httpx

# Qubic RPC configuration
QUBIC_RPC_URL = os.getenv("QUBIC_RPC_URL", "https://rpc.qubic.org")
QUBIC_WALLET_IDENTITY = os.getenv("QUBIC_WALLET_IDENTITY")  # your public ID
QUBIC_AGENT_SEED = os.getenv("QUBIC_AGENT_SEED")            # hot wallet seed (for future use)


def _rpc_base() -> str:
    """Ensure we have a clean base URL without trailing slash."""
    if QUBIC_RPC_URL.endswith("/"):
        return QUBIC_RPC_URL[:-1]
    return QUBIC_RPC_URL


def _request(
    method: str,
    path: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Internal helper to call Qubic RPC with basic error handling.
    Returns a dict with either the response JSON or an 'error' field.
    """
    url = f"{_rpc_base()}{path}"

    try:
        with httpx.Client(timeout=10.0) as client:
            if method.upper() == "GET":
                resp = client.get(url, params=params)
            else:
                resp = client.post(url, json=json_body)

            resp.raise_for_status()
            data = resp.json()

            return {
                "url": url,
                "ok": True,
                "data": data,
            }
    except Exception as e:
        return {
            "url": url,
            "ok": False,
            "error": str(e),
        }


# ---------------------------------------------------------------------------
# 1. General Network Information
# ---------------------------------------------------------------------------

def get_status() -> Dict[str, Any]:
    return _request("GET", "/v1/status")


def get_current_tick() -> Dict[str, Any]:
    return _request("GET", "/v1/tick")


# ---------------------------------------------------------------------------
# 2. Account and Balance Queries
# ---------------------------------------------------------------------------

def get_wallet_balance(identity: Optional[str] = None) -> Dict[str, Any]:
    identity = identity or QUBIC_WALLET_IDENTITY
    if not identity:
        return {
            "ok": False,
            "error": "No identity provided and QUBIC_WALLET_IDENTITY is not set.",
        }

    path = f"/v1/balances/{identity}"
    result = _request("GET", path)

    # Attach identity for caller convenience
    result.setdefault("extra", {})
    result["extra"]["identity"] = identity
    return result


def get_transfers_for_identity(
    identity: str,
    from_tick: int,
    to_tick: int,
) -> Dict[str, Any]:
    path = f"/v1/transfers/{identity}/{from_tick}/{to_tick}"
    return _request("GET", path)


# ---------------------------------------------------------------------------
# 3. Transaction Handling (read via RPC HTTP)
# ---------------------------------------------------------------------------

def broadcast_transaction(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _request("POST", "/v1/broadcast-transaction", json_body=payload)


def get_tick_transactions(tick: int) -> Dict[str, Any]:
    path = f"/v1/tick-transactions/{tick}"
    return _request("GET", path)


def get_transaction(tx_id: str) -> Dict[str, Any]:
    path = f"/v1/transaction/{tx_id}"
    return _request("GET", path)


def get_transaction_status(tx_id: str) -> Dict[str, Any]:
    path = f"/v1/transaction-status/{tx_id}"
    return _request("GET", path)


# ---------------------------------------------------------------------------
# 4. Advanced Blockchain Data
# ---------------------------------------------------------------------------

def get_tick_info(tick: int) -> Dict[str, Any]:
    path = f"/v1/tick-info/{tick}"
    return _request("GET", path)


def get_chain_hash(tick: int) -> Dict[str, Any]:
    path = f"/v1/chain-hash/{tick}"
    return _request("GET", path)


def get_quorum_tick(tick: int) -> Dict[str, Any]:
    path = f"/v1/quorum-tick/{tick}"
    return _request("GET", path)


def get_store_hash(tick: int) -> Dict[str, Any]:
    path = f"/v1/store-hash/{tick}"
    return _request("GET", path)


# ---------------------------------------------------------------------------
# 5. Smart Contract Interaction (read)
# ---------------------------------------------------------------------------

def query_smart_contract(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _request("POST", "/v1/querySmartContract", json_body=payload)


# ---------------------------------------------------------------------------
# 6. WRITE: send QU using QubiPy (NEW)
# ---------------------------------------------------------------------------

def send_qu_to_identity(
    destination_id: str,
    amount: int,
    tick_offset: int = 10,
) -> Dict[str, Any]:
    """
    Send QU from the agent wallet to destination_id.
    
    NOTE: Transaction signing requires native crypto libraries that are not
    available on ARM architecture (Apple Silicon).
    
    For transaction signing, use one of these alternatives:
    1. Deploy to x86/AMD64 server where QubiPy crypto.so can be compiled
    2. Use Qubic CLI for transaction signing
    3. Use a hardware wallet or external signing service
    4. Call this endpoint from an x86 environment
    
    This function currently returns a placeholder response.
    """
    return {
        "ok": False,
        "error": "Transaction signing not available on ARM architecture. "
                "Please use Qubic CLI, hardware wallet, or deploy to x86 server.",
        "destination_id": destination_id,
        "amount": amount,
        "alternatives": [
            "Use Qubic CLI: qubic-cli send --to {destination_id} --amount {amount}",
            "Deploy to x86/AMD64 server where QubiPy can compile native libraries",
            "Use external signing service or hardware wallet"
        ]
    }