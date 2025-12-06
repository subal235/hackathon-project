from sqlalchemy import Column, String, Boolean, DateTime, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base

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
