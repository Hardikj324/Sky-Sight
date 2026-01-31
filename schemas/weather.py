from pydantic import BaseModel
from typing import Optional

class Location(BaseModel):
    user_id:int
    current_latitude:float
    current_longitude:float

class SaveLocationBase(BaseModel):
    save_location_1: Optional[str] = None
    save_location_2: Optional[str] = None
    save_location_3: Optional[str] = None
    save_location_4: Optional[str] = None
