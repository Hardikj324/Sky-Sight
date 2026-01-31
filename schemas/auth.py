from pydantic import BaseModel,constr

class UserCreate(BaseModel):
    name:str
    email:str
    password: constr(min_length=8, max_length=72) # type: ignore

class UserLogin(BaseModel):
    email: str
    password: str

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
