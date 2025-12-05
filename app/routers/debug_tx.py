# in routers/debug_tx.py (for example)
from fastapi import APIRouter
from ..services import qubic_client

router = APIRouter(prefix="/debug", tags=["debug"])

@router.get("/tx/{tx_id}")
def debug_tx(tx_id: str):
    tx = qubic_client.get_transaction(tx_id)
    status = qubic_client.get_transaction_status(tx_id)
    return {"tx": tx, "status": status}