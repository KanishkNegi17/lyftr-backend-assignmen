from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models import Base

# Create the connection
engine = create_engine(
    settings.DATABASE_URL, 
    connect_args={"check_same_thread": False} # Needed for SQLite
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Creates the tables if they don't exist"""
    Base.metadata.create_all(bind=engine)

def get_db():
    """Helper to get a DB session for each request"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()