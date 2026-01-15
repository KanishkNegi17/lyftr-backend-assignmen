from datetime import datetime
from sqlalchemy import Column, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Message(Base):
    __tablename__ = "messages"

    # The PDF requires these exact fields [cite: 190-201]
    message_id = Column(String, primary_key=True, index=True)
    from_msisdn = Column(String, nullable=False)  # Renamed from 'from' to avoid python keyword
    to_msisdn = Column(String, nullable=False)    # Renamed from 'to'
    ts = Column(String, nullable=False)           # The raw timestamp string
    text = Column(Text, nullable=True)
    
    # We add this for our own record keeping
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())