from typing import Generator
from sqlalchemy import create_engine, Column, String, JSON, DateTime, Boolean, Integer, Numeric, Text, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship
from datetime import datetime
from .config import settings

# databse conection
DATABASE_URL = settings.database_url


engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


from .db_models.base import Base
from .db_models.user import User
from .db_models.task import TaskRecord
from .db_models.wallet import WalletAccount, WalletBalance, WalletLedger
from .db_models.approval import ApprovalRequest


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()