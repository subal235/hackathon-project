from typing import Generator
from sqlalchemy import create_engine, Column, String, JSON, DateTime, Boolean, Integer, Numeric, Text, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship
from datetime import datetime
from .config import settings

# databse conection
DATABASE_URL = settings.database_url

Base = declarative_base()

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class User(Base):
    """User model for authentication"""
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # User preferences for personalized advice
    preferences = Column(JSON, nullable=True, default={})
    
    # Approval settings for transactions
    approval_settings = Column(JSON, nullable=True, default={
        "auto_approve_threshold": 100.0,
        "require_approval_for_withdrawals": True,
        "require_approval_for_trades": False,
        "require_approval_for_defi": False,
        "notify_on_auto_approve": True,
        "approval_timeout_hours": 24
    })
    
    # Relationships
    tasks = relationship("TaskRecord", back_populates="user", cascade="all, delete-orphan")
    wallet_accounts = relationship("WalletAccount", back_populates="user", cascade="all, delete-orphan")
    approval_requests = relationship("ApprovalRequest", back_populates="user", cascade="all, delete-orphan")


class WalletAccount(Base):
    """Virtual wallet account for each user"""
    __tablename__ = "wallet_accounts"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Account type
    type = Column(String, default="agent_custody")  # agent_custody, external, etc.
    
    # On-chain identity (agent's wallet for custodial accounts)
    onchain_identity = Column(String, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="wallet_accounts")
    balances = relationship("WalletBalance", back_populates="wallet_account", cascade="all, delete-orphan")
    ledger_entries = relationship("WalletLedger", back_populates="wallet_account", cascade="all, delete-orphan")


class WalletBalance(Base):
    """Balance for each asset in a wallet account"""
    __tablename__ = "wallet_balances"
    
    id = Column(String, primary_key=True, index=True)
    wallet_account_id = Column(String, ForeignKey("wallet_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Asset details
    asset = Column(String, nullable=False, default="QUBIC")  # QUBIC, USDT, BTC, etc.
    
    # Balance tracking
    balance = Column(Numeric(precision=20, scale=8), default=0, nullable=False)  # Available balance
    reserved = Column(Numeric(precision=20, scale=8), default=0, nullable=False)  # Reserved for pending orders/tx
    
    # Metadata
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    wallet_account = relationship("WalletAccount", back_populates="balances")


class WalletLedger(Base):
    """Internal ledger tracking all wallet movements"""
    __tablename__ = "wallet_ledger"
    
    id = Column(String, primary_key=True, index=True)
    wallet_account_id = Column(String, ForeignKey("wallet_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Transaction type
    kind = Column(String, nullable=False)  # DEPOSIT, WITHDRAWAL, INTERNAL_TRADE, FEE, AGENT_EXECUTION, etc.
    
    # Amount details
    amount = Column(Numeric(precision=20, scale=8), nullable=False)
    asset = Column(String, nullable=False, default="QUBIC")
    
    # On-chain transaction reference (if applicable)
    tx_id = Column(String, nullable=True, index=True)
    tx_tick = Column(Integer, nullable=True)
    
    # Source/destination for internal transfers
    source_wallet_id = Column(String, nullable=True)
    dest_wallet_id = Column(String, nullable=True)
    
    # Metadata
    meta = Column(JSON, nullable=True)  # task_id, reason, description, etc.
    description = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    wallet_account = relationship("WalletAccount", back_populates="ledger_entries")


class ApprovalRequest(Base):
    """Transaction approval requests"""
    __tablename__ = "approval_requests"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String, nullable=True, index=True)
    
    # Transaction details
    action = Column(String, nullable=False)  # "send_qu", "stake", "swap", etc.
    amount = Column(Numeric(precision=20, scale=8), nullable=False)
    asset = Column(String, default="QUBIC")
    destination = Column(String, nullable=True)
    
    # Additional context
    description = Column(Text, nullable=False)
    estimated_fees = Column(Numeric(precision=20, scale=8), nullable=True)
    risk_level = Column(String, default="low")  # low, medium, high
    
    # Status
    status = Column(String, default="pending", index=True)  # pending, approved, rejected, auto_approved, expired
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    expires_at = Column(DateTime, nullable=False)
    approved_at = Column(DateTime, nullable=True)
    rejected_at = Column(DateTime, nullable=True)
    
    # Metadata
    meta = Column(JSON, nullable=True)
    decision_note = Column(Text, nullable=True)  # User's reason for approval/rejection
    
    # Relationship
    user = relationship("User", back_populates="approval_requests")


class TaskRecord(Base):
    """Task record for storing task execution data"""
    __tablename__ = "tasks"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    data = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship: Each task belongs to one user
    user = relationship("User", back_populates="tasks")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()