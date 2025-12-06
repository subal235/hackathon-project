from sqlalchemy import Column, String, DateTime, Numeric, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .base import Base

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
