from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class ChatMessageResponse(BaseModel):
    id: int
    city: str
    user_id: int
    user_name: str
    content: Optional[str] = None
    media_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ChatHistoryResponse(BaseModel):
    messages: List[ChatMessageResponse]
    city: str
