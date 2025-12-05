from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .db import Base, engine
from .routers import tasks, health, agent, debug_tx, tools, auth, advisor, wallet, approvals  # type: ignore


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create DB tables
    Base.metadata.create_all(bind=engine)
    yield
    # Shutdown: cleanup if needed


app = FastAPI(
    title="Qubic Autopilot Worker",
    version="1.0.0",
    description="AI-powered autonomous agent for Qubic blockchain with DeFi, RWA, and infrastructure tools",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
# Public routes
app.include_router(health.router)
app.include_router(auth.router)

# Protected routes (require authentication)
app.include_router(wallet.router)  # Virtual Wallet
app.include_router(approvals.router)  # Transaction Approvals
app.include_router(advisor.router)  # LLM Advisor
app.include_router(tasks.router)
app.include_router(agent.router)
app.include_router(debug_tx.router)
app.include_router(tools.router)