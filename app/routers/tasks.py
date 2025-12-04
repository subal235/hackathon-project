from uuid import uuid4
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..services import task_engine 

from ..db import get_db, TaskRecord
from ..model import CreateTaskRequest, Task, TaskResponse, TaskStatus
from ..services.task_engine import plan_steps_for_goal, run_task


router = APIRouter(prefix="/tasks", tags=["tasks"])


def load_task_or_404(db: Session, task_id: str) -> Task:
    record = (
        db.query(TaskRecord)
        .filter(TaskRecord.id == task_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")

    # Safely reconstruct Pydantic model from JSON data
    return Task.model_validate(record.data)


def save_task(db: Session, task: Task) -> None:
    # ✅ Use JSON-safe dump so datetimes + Enums become strings
    data = task.model_dump(mode="json")

    record = (
        db.query(TaskRecord)
        .filter(TaskRecord.id == task.id)
        .first()
    )

    if record:
        record.data = data
    else:
        record = TaskRecord(id=task.id, data=data)
        db.add(record)

    db.commit()


@router.post("", response_model=TaskResponse)
def create_task(req: CreateTaskRequest, db: Session = Depends(get_db)):
    # Optional: log incoming request body
    print("Incoming request:", req.model_dump())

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

    save_task(db, task)
    return task


@router.post("/{task_id}/run", response_model=TaskResponse)
def run_task_endpoint(task_id: str, db: Session = Depends(get_db)):
    task = load_task_or_404(db, task_id)

    if task.status in [TaskStatus.RUNNING, TaskStatus.COMPLETED]:
        raise HTTPException(status_code=400, detail=f"Task already {task.status}")

    task = run_task(task)
    save_task(db, task)
    return task


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str, db: Session = Depends(get_db)):
    task = load_task_or_404(db, task_id)
    return task