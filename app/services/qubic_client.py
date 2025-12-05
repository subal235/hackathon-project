# app/services/qubic_client.py

import os
from typing import Dict, Any, Optional

import httpx

# Try to import QubiPy - should work on x86 Docker images
try:
    from qubipy.rpc.rpc_client import QubiPy_RPC
    from qubipy.tx.utils import create_tx
    QUBIPY_AVAILABLE = True
    print("✅ QubiPy loaded successfully - transaction signing enabled")
except (ImportError, OSError) as e:
    print(f"⚠️  QubiPy not available: {e}")
    print("⚠️  Transaction signing will be disabled. RPC read operations will still work.")
    QUBIPY_AVAILABLE = False
    QubiPy_RPC = None  # type: ignore
    create_tx = None  # type: ignore

# Qubic RPC configuration
QUBIC_RPC_URL = os.getenv("QUBIC_RPC_URL", "https://rpc.qubic.org")
QUBIC_WALLET_IDENTITY = os.getenv("QUBIC_WALLET_IDENTITY")  # your public ID
QUBIC_AGENT_SEED = os.getenv("QUBIC_AGENT_SEED")            # hot wallet seed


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
# ---------------------------------------------------------------------------
# 6. WRITE: send QU using QubiPy (NEW)
# ---------------------------------------------------------------------------

def send_qu_to_identity(
    destination_id: str,
    amount: int,
    tick_offset: int = 10,
) -> Dict[str, Any]:
    """
    Send QU from the agent wallet (QUBIC_AGENT_SEED) to destination_id.

    Steps:
      1. Ensure QubiPy + agent seed are available.
      2. Get latest tick from Qubic network.
      3. Build & sign a transaction:
           - using QUBIC_AGENT_SEED (64-byte seed / private key)
           - to destination_id
           - for given amount
           - scheduled at (latest_tick + tick_offset)
      4. Broadcast signed transaction bytes via QubiPy RPC client.

    Returns a JSON-serializable dict with:
      {
        "ok": bool,
        "tx_id": str | None,
        "latest_tick": int | None,
        "scheduled_tick": int | None,
        "broadcast_result": Any | None,
        "error": str | None,
        "destination_id": str,
        "amount": int,
      }
    """
    # 1) Environment / library checks
    if not QUBIPY_AVAILABLE:
        return {
            "ok": False,
            "error": (
                "QubiPy is not available. Native libraries failed to load. "
                "Make sure the container is running on x86_64/AMD64 and "
                "that 'qubipy' is installed."
            ),
            "destination_id": destination_id,
            "amount": amount,
        }

    if not QUBIC_AGENT_SEED:
        return {
            "ok": False,
            "error": "QUBIC_AGENT_SEED is not configured in environment.",
            "destination_id": destination_id,
            "amount": amount,
        }

    try:
        # 2) QubiPy RPC client
        rpc = QubiPy_RPC()  # uses default RPC; can be given QUBIC_RPC_URL if needed

        # 3) Get the latest tick from the network (chain head)
        latest_tick = rpc.get_latest_tick()

        # 4) Build & sign transaction
        #    create_tx(seed, to_identity, amount, target_tick)
        tx, signed_tx, signature, tx_hash = create_tx(
            QUBIC_AGENT_SEED,
            destination_id,
            amount,
            latest_tick + tick_offset,
        )

        # 5) Broadcast the signed transaction
        #    QubiPy typically handles encoding/JSON shape internally.
        broadcast_result = rpc.broadcast_transaction(signed_tx)

        return {
            "ok": True,
            "tx_id": tx_hash,
            "latest_tick": latest_tick,
            "scheduled_tick": latest_tick + tick_offset,
            "broadcast_result": broadcast_result,
            "destination_id": destination_id,
            "amount": amount,
        }

    except Exception as e:
        return {
            "ok": False,
            "error": f"Failed to send QU: {e}",
            "destination_id": destination_id,
            "amount": amount,
        }