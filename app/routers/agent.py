# app/routers/agent.py

from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db, TaskRecord
from ..model import Task, TaskStatus
from ..services.task_engine import plan_steps_for_goal, run_task

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/trigger")
def trigger_agent(payload: dict, db: Session = Depends(get_db)):
    """
    Generic trigger for AutoPilot Worker.
    Example payload from EasyConnect / Make:
    {
      "source": "easyconnect",
      "event_type": "LargeDeposit",
      "goal": "Handle LargeDeposit for contract XYZ"
    }
    """
    goal = payload.get("goal") or f"Triggered task from {payload.get('source', 'unknown')}"

    task_id = str(uuid4())
    now = datetime.utcnow()
    steps = plan_steps_for_goal(goal)

    task = Task(
        id=task_id,
        goal=goal,
        steps=steps,
        created_at=now,
        updated_at=now,
        status=TaskStatus.PENDING,
        logs=[f"[{now.isoformat()}] Task created from trigger with goal: {goal}"],
    )

    # Persist - use model_dump for Pydantic v2
    record = TaskRecord(id=task_id, data=task.model_dump(mode="json"))
    db.add(record)
    db.commit()

    # Option: auto-run immediately
    task = run_task(task)
    record.data = task.model_dump(mode="json")
    db.commit()

    return task