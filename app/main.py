from contextlib import asynccontextmanager
from fastapi import FastAPI
from .db import Base, engine
from .routers import tasks, health, agent, debug_tx # type: ignore


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create DB tables
    Base.metadata.create_all(bind=engine)
    yield
    # Shutdown: cleanup if needed


app = FastAPI(title="Autopilot Worker", version="0.1.0", lifespan=lifespan)

# include routers
app.include_router(health.router)
app.include_router(tasks.router)
app.include_router(agent.router)
app.include_router(debug_tx.router)