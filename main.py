from fastapi import FastAPI
from backend.api import auth,weather
from backend.database import Base,engine

app = FastAPI(title="Sky Sight App")

Base.metadata.create_all(bind=engine)

app.include_router(auth.router)

app.include_router(weather.router)

@app.get("/")
def root():
    return {"message": "Welcome to Sky Sight App"}