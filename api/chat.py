import os
import shutil
import uuid
import jwt
from typing import List, Dict
from datetime import datetime, timedelta,UTC
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from backend.database import engine, SessionLocal
from backend.models.chat import ChatMessage
from backend.models.auth import User
from backend.schemas.chat import ChatHistoryResponse, ChatMessageResponse
from backend.api.alerts import get_current_user_id
from backend.config import settings
from backend.utils.encryption import encrypt_content, decrypt_content

# Ensure uploads directory exists
UPLOAD_DIR = os.path.join(os.getcwd(), "backend", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

router = APIRouter(prefix="/chat", tags=["chat"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ConnectionManager:
    def __init__(self):
        # city -> list of active websockets
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, city: str, websocket: WebSocket):
        await websocket.accept()
        if city not in self.active_connections:
            self.active_connections[city] = []
        self.active_connections[city].append(websocket)

    def disconnect(self, city: str, websocket: WebSocket):
        if city in self.active_connections and websocket in self.active_connections[city]:
            self.active_connections[city].remove(websocket)
            if not self.active_connections[city]:
                del self.active_connections[city]

    async def broadcast(self, city: str, message: dict):
        if city not in self.active_connections:
            return
        dead = []
        for connection in self.active_connections[city]:
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for conn in dead:
            self.disconnect(city, conn)

manager = ConnectionManager()

# Extract user from query token for WebSockets
def get_user_from_token(token: str, db: Session):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("user_id")
        if user_id is None:
            return None
        return db.query(User).filter(User.id == int(user_id)).first()
    except Exception:
        return None

@router.websocket("/ws/{city}")
async def websocket_endpoint(websocket: WebSocket, city: str, token: str):
    db: Session = SessionLocal()
    
    # Authenticate via token in query params
    user = get_user_from_token(token, db)
    if not user:
        await websocket.close(code=1008) # Policy Violation
        db.close()
        return

    await manager.connect(city, websocket)
    try:
        while True:
            # Wait for any incoming messages from this user's socket
            data = await websocket.receive_json()
            
            # Construct DB Message
            content = data.get("content")
            media_url = data.get("media_url")
            
            if content or media_url:
                try:
                    # Encrypt text content before saving to Database
                    encrypted_text = encrypt_content(content) if content else None
                    
                    new_msg = ChatMessage(
                        city=city,
                        user_id=user.id,
                        content=encrypted_text,
                        media_url=media_url,
                        created_at=datetime.now(UTC)
                    )
                    db.add(new_msg)
                    db.commit()
                    db.refresh(new_msg)

                    # Broadcast back to everyone in the room (use original content for live broadcast)
                    broadcast_data = {
                        "id": new_msg.id,
                        "city": new_msg.city,
                        "user_id": user.id,
                        "user_name": user.name,
                        "content": content, # Use plain text content for immediate broadcast
                        "media_url": new_msg.media_url,
                        "created_at": new_msg.created_at.isoformat()
                    }
                    await manager.broadcast(city, broadcast_data)

                except Exception as e:
                    db.rollback()
                    print(f"Error saving chat message: {e}")
                    # ✅ Skip broadcasting — new_msg is invalid after a rollback

    except WebSocketDisconnect:
        manager.disconnect(city, websocket)
    finally:
        db.close()



@router.get("/history/{city}", response_model=ChatHistoryResponse)
async def get_chat_history(city: str, db: Session = Depends(get_db), current_user_id: int = Depends(get_current_user_id)):
    """Fetch the last 24 hours of messages for a given city."""
    yesterday = datetime.now(UTC) - timedelta(hours=24)
    
    messages = db.query(ChatMessage).filter(
        ChatMessage.city == city,
        ChatMessage.created_at >= yesterday
    ).order_by(ChatMessage.created_at.asc()).all()
    
    payload = []
    for msg in messages:
        # Decrypt text content for the response
        decrypted_text = decrypt_content(msg.content)
        
        payload.append({
            "id": msg.id,
            "city": msg.city,
            "user_id": msg.user_id,
            "user_name": msg.user.name if msg.user else "Unknown",
            "content": decrypted_text,
            "media_url": msg.media_url,
            "created_at": msg.created_at
        })
        
    return {"city": city, "messages": payload}

@router.post("/upload")
async def upload_chat_media(file: UploadFile = File(...), current_user_id: int = Depends(get_current_user_id)):
    """Uploads an image or video to back the ephemeral chat system."""
    # Validate Extension
    allowed_exts = {".png", ".jpg", ".jpeg", ".gif", ".mp4", ".mov", ".webm"}
    ext = os.path.splitext(file.filename)[1].lower()
    
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail="Unsupported file format.")

    # Generate unique securely-random name
    filename = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # We serve the uploads folder at /uploads in main.py
    return {"url": f"/uploads/{filename}"}