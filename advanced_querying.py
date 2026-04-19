from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, Query, HTTPException
from sqlalchemy import (
    create_engine,
    func,
    extract,
    Column,
    Integer,
    String,
    DateTime as SA_DateTime,
    Boolean,
    Index
)
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base
from typing import List, Optional
from pydantic import BaseModel, EmailStr
import logging


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATABASE_URL = "postgresql://postgres:Oralbek@localhost:2028/pgg"

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True)
    email = Column(String(100), unique=True, index=True)
    hashed_password = Column(String(255))
    created_at = Column(SA_DateTime, default=datetime.utcnow)
    last_activity = Column(SA_DateTime)
    is_active = Column(Boolean, default=True)




class UserBase(BaseModel):
    username: str
    email: EmailStr

class UserResponse(UserBase):
    id: int
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True

class DomainStatsResponse(BaseModel):
    domain: str
    user_count: int
    percentage: float


app = FastAPI(
    title="Enterprise User API",
    description="Advanced user data retrieval service",
    version="1.0.0"
)

def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/users/recent", response_model=List[UserResponse])
async def get_recent_users(
    days: int = Query(7, gt=0, le=365, description="Lookback period in days"),
    db: Session = Depends(get_db)
):
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        users = db.query(User).filter(
            User.created_at >= cutoff_date,
            User.is_active == True
        ).order_by(User.created_at.desc()).all()
        return users
    except Exception as e:
        logger.error(f"Recent users query failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Database operation failed")

@app.get("/users/domain-stats", response_model=List[DomainStatsResponse])
async def get_domain_distribution(
    min_users: int = Query(1, description="Minimum user threshold per domain"),
    db: Session = Depends(get_db)
):
    try:
        domain_expr = func.substr(
            User.email,
            func.instr(User.email, "@") + 1
        ).label("domain")

        total_users = db.query(func.count(User.id)).scalar()
        results = db.query(
            domain_expr,
            func.count(User.id).label("user_count")
        ).group_by("domain").having(func.count(User.id) >= min_users).all()

        return [DomainStatsResponse(
            domain=domain,
            user_count=count,
            percentage=(count / total_users) * 100 if total_users > 0 else 0
        ) for domain, count in results]
    except Exception as e:
        logger.error(f"Domain stats calculation failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Statistical operation failed")

@app.get("/users/activity", response_model=List[UserResponse])
async def get_active_users(
    active_threshold: int = Query(30, description="Days since last activity"),
    db: Session = Depends(get_db)
):
    try:
        activity_cutoff = datetime.utcnow() - timedelta(days=active_threshold)
        return db.query(User).filter(
            User.last_activity >= activity_cutoff,
            User.is_active == True
        ).order_by(User.last_activity.desc()).limit(1000).all()
    except Exception as e:
        logger.error(f"Active users query failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Activity query failed")

# Кестелерді құру
Base.metadata.create_all(bind=engine)
