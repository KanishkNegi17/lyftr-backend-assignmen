import os
from pydantic_settings import BaseSettings
from pydantic import BaseModel, Field
from typing import Optional


class Settings(BaseSettings):
    # Default to local file for testing, but can be overridden by Docker later
    DATABASE_URL: str = "sqlite:////data/lyftr.db"
    WEBHOOK_SECRET: str = "mysecretkey123"
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"

settings = Settings()

class WebhookPayload(BaseModel):
    # We define the fields exactly as required
    message_id: str = Field(..., min_length=1)
    from_msisdn: str = Field(..., alias="from") 
    to_msisdn: str = Field(..., alias="to")     
    ts: str                                     
    text: Optional[str] = Field(None, max_length=4096) 
    
    class Config:
        populate_by_name = True