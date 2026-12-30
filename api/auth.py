from fastapi import APIRouter, Depends, Body, HTTPException, status, Request
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer
from backend.database import SessionLocal
from backend.schemas.auth import UserCreate, UserLogin, Token
from backend.services.auth_services import signup, login, refresh
from backend.utils.security import decode_token
from backend.models.auth import User
from backend.utils.rate_limit import limiter


router = APIRouter(prefix="/auth", tags=["auth"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


@router.post("/signup", response_model=Token)
@limiter.limit("3/minute")
def signup_user(request: Request, user: UserCreate, db: Session = Depends(get_db)):
    new_user = signup(db, user)
    if not new_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to Signup"
        )
    login_data = UserLogin(email=user.email, password=user.password)
    return login(db, login_data)


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
def login_user(request: Request, user: UserLogin, db: Session = Depends(get_db)):
    return login(db, user)


@router.post("/refresh", response_model=Token)
@limiter.limit("3/minute")
def refresh_token_endpoint(
    request: Request,
    db: Session = Depends(get_db),
    refresh_token: str = Body(..., embed=True)
):
    return refresh(db, refresh_token)


@router.get("/me")
def read_me(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    user_id = payload.get("user_id")
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return {"email": user.email, "name": user.name, "id": user.id}