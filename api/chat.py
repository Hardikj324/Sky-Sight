from backend.utils import security
import os
import shutil
import uuid
import jwt
from typing import List, Dict,Any
from datetime import datetime, timedelta,UTC
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend.models.chat import ChatMessage
from backend.models.auth import User
from backend.schemas.chat import ChatHistoryResponse
from backend.api.alerts import get_current_user_id
from backend.config import settings
from backend.utils.encryption import encrypt_content, decrypt_content
from backend.services.cache_service import get_pubsub_client
import json
import asyncio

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
        self.redis_tasks: Dict[str, asyncio.Task] = {}
        self.pubsubs: Dict[str, Any] = {}

    async def connect(self, city: str, websocket: WebSocket):
        await websocket.accept()
        if city not in self.active_connections:
            self.active_connections[city] = []
        self.active_connections[city].append(websocket)

        if city not in self.redis_tasks:
            task = asyncio.create_task(self._start_redis_listener(city))
            self.redis_tasks[city] = task
    
    async def _start_redis_listener(self,city:str):
        """Runs ONCE per city per worker process."""
        client = await get_pubsub_client()

        if client is None:
            return 

        pubsub = client.pubsub()
        await pubsub.subscribe(city)
        self.pubsubs[city] = pubsub

        try:
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    try:
                        data = json.loads(message['data'])
                        await self.broadcast_local(city,data)
                    except Exception as e:
                        print(f"Error broadcasting message: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Redis listener error for {city}: {e}")
        finally:
            ps = self.pubsubs.pop(city, None)

            if ps:
                try:
                    await ps.unsubscribe(city)
                    await ps.aclose()
                except Exception as e:
                    print(f"Error unsubscribing from Redis: {e}")

            self.redis_tasks.pop(city, None)

            
    def disconnect(self, city: str, websocket: WebSocket):
        if city in self.active_connections and websocket in self.active_connections[city]:
            self.active_connections[city].remove(websocket)
            if not self.active_connections[city]:
                del self.active_connections[city]
            
        # Cancel the Redis listener task when no more connections exist for this city
        if city not in self.active_connections:
            task = self.redis_tasks.pop(city,None)
            if task:          # ← add this guard
                task.cancel()
            
    async def publish(self, city: str, message: dict):
        """Publish to Redis — delivered to ALL workers subscribed to this city."""
        client = await get_pubsub_client()
        if client:
            await client.publish(city, json.dumps(message)) # ← Normal path (Redis UP)
        else:
            await self.broadcast_local(city, message)  # ← Fallback (Redis DOWN)

    async def broadcast_local(self, city: str, message: dict):
        """Send to all sockets connected to THIS worker only."""
        if city not in self.active_connections:
            return
        dead = []
        for connection in list(self.active_connections.get(city, [])):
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
    
    # Step 1: Authenticate — grab DB only for a split second
    with SessionLocal() as db:
        # Authenticate via token in query params
        user = get_user_from_token(token, db)
        if not user:
            await websocket.close(code=1008) # Policy Violation
            return
    await manager.connect(city, websocket)
    

    # Step 4: Main loop — receive from THIS user, save to DB, publish to Redis

    try:
        while True:
            # Wait for any incoming messages from this user's socket
            data = await websocket.receive_json()
            # Construct DB Message
            content = data.get("content")
            media_url = data.get("media_url")
            
            if content or media_url:
                # Encrypt text content before saving to Database
                encrypted_text = await asyncio.to_thread(encrypt_content, content) if content else None

                msg_created_at = datetime.now(UTC)
                with SessionLocal() as db:
                    try:
                        new_msg = ChatMessage(
                            city=city,
                            user_id=user.id,
                            content=encrypted_text,
                            media_url=media_url,
                            created_at=datetime.now(UTC)
                        )
                        db.add(new_msg)
                        db.flush() # get id without committing
                        msg_id = new_msg.id
                        db.commit()
                    except Exception as e:
                        db.rollback()
                        print(f"Error saving chat message: {e}")
                        continue  # Skip broadcasting — message was not saved

                # Broadcast to everyone in the room (plain text, not encrypted)
                broadcast_data = {
                    "id": msg_id,
                    "city": city,
                    "user_id": user.id,
                    "user_name": user.name,
                    "content": content,
                    "media_url": media_url,
                    "created_at": msg_created_at.isoformat()
                }
                await manager.publish(city, broadcast_data)



    except WebSocketDisconnect:
        pass
    
    finally:
        manager.disconnect(city,websocket)

@router.get("/history/{city}", response_model=ChatHistoryResponse)
async def get_chat_history(city: str, db: Session = Depends(get_db), current_user_id: int = Depends(get_current_user_id)):
    """Fetch the last 24 hours of messages for a given city."""
    yesterday = datetime.now(UTC) - timedelta(hours=24)
    
    messages = db.query(ChatMessage).filter(
        ChatMessage.city == city,
        ChatMessage.created_at >= yesterday
    ).order_by(ChatMessage.created_at.asc()).all()

    payload = []
    # 1. Decrypt all messages in parallel (OUTSIDE the loop)
    decrypted_texts = await asyncio.gather(
        *[asyncio.to_thread(decrypt_content, msg.content) for msg in messages]
    )

    # 2. Pair each message with its decrypted text
    payload = [
        {
            "id": msg.id,
            "city": msg.city,
            "user_id": msg.user_id,
            "user_name": msg.user.name if msg.user else "Unknown",
            "content": decrypted_text,
            "media_url": msg.media_url,
            "created_at": msg.created_at
        }
        for msg, decrypted_text in zip(messages, decrypted_texts)
    ]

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