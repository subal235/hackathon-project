# app/routers/agent.py

from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db, TaskRecord, User
from ..model import (
    Task,
    TaskStatus,
    TaskResponse,
    CreateTaskRequest,
)
from ..services.task_engine import plan_steps_for_goal, run_task
from ..core.deps import get_current_user

router = APIRouter(prefix="/agent", tags=["agent"])


def save_task(db: Session, task: Task, user_id: str = None) -> None:
    """
    Persist a Task into the tasks table as JSON.

    Uses Pydantic v2 .model_dump(mode="json") so datetimes/enums
    are converted to JSON-friendly values.
    """
    data = task.model_dump(mode="json")

    record = db.query(TaskRecord).filter(TaskRecord.id == task.id).first()
    if record:
        record.data = data
        if user_id:
            record.user_id = user_id
    else:
        record = TaskRecord(id=task.id, user_id=user_id, data=data)
        db.add(record)

    db.commit()


# ---------------------------------------------------------------------------
# 1) One-shot agent: clean goal-based endpoint
#    POST /agent/run
# ---------------------------------------------------------------------------

@router.post("/run", response_model=TaskResponse)
def run_goal(
    req: CreateTaskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    One-shot agent endpoint.

    Flow:
      1) Plan steps for the given goal (AI planner).
      2) Create and store a PENDING task.
      3) Immediately execute the task with run_task.
      4) Store the final state and return it.

    Request body:
      { "goal": "<your natural language goal>" }
    """
    task_id = str(uuid4())
    now = datetime.utcnow()
    steps = plan_steps_for_goal(req.goal)

    task = Task(
        id=task_id,
        goal=req.goal,
        steps=steps,
        created_at=now,
        updated_at=now,
        status=TaskStatus.PENDING,
        logs=[f"[{now.isoformat()}] Task created with goal: {req.goal}"],
    )

    # Save initial state
    save_task(db, task, user_id=current_user.id)

    # Execute
    task = run_task(task)

    # Save final state
    save_task(db, task, user_id=current_user.id)

    return task


# ---------------------------------------------------------------------------
# 2) Generic trigger endpoint (EasyConnect / Make / n8n / webhooks)
#    POST /agent/trigger
# ---------------------------------------------------------------------------

@router.post("/trigger", response_model=TaskResponse)
def trigger_agent(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generic trigger for AutoPilot Worker.

    Example payload from EasyConnect / Make:
    {
      "source": "easyconnect",
      "event_type": "LargeDeposit",
      "goal": "Handle LargeDeposit for contract XYZ"
    }

    If 'goal' is missing, it will be synthesized from 'source'.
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

    # Persist initial state
    save_task(db, task, user_id=current_user.id)

    # Auto-run immediately
    task = run_task(task)

    # Persist final state
    save_task(db, task, user_id=current_user.id)

    return task