import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field

from notify_service import Notification

app = FastAPI(title="User Service", version="1.0.0")
secret = os.getenv("JWT_SECRET") or secrets.token_hex(32)
notify_url = os.getenv("NOTIFY_URL", "http://127.0.0.1:8001/notify/")
posts_url = os.getenv("POSTS_URL", "https://jsonplaceholder.typicode.com/posts")
bearer = HTTPBearer(auto_error=False)


class UserCreate(BaseModel):
    name: str = Field(min_length=1)
    email: EmailStr
    age: int | None = Field(default=None, ge=0)


class User(UserCreate):
    id: int
    created_at: datetime
    is_active: bool = True


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


users: dict[int, User] = {}
accounts: dict[str, tuple[bytes, bytes]] = {}
next_id = 1


def issue_token(email):
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    return {
        "access_token": jwt.encode(
            {"sub": email, "exp": expires}, secret, algorithm="HS256"
        ),
        "token_type": "bearer",
    }


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


@app.post("/signup", status_code=201)
def signup(data: Credentials):
    email = data.email.casefold()
    salt = secrets.token_bytes(16)
    record = (salt, password_hash(data.password, salt))
    if accounts.setdefault(email, record) is not record:
        raise HTTPException(409, "Account already exists")
    return issue_token(email)


@app.post("/login")
def login(data: Credentials):
    email = data.email.casefold()
    record = accounts.get(email)
    if not record or not hmac.compare_digest(
        record[1], password_hash(data.password, record[0])
    ):
        raise HTTPException(401, "Invalid credentials")
    return issue_token(email)


def authorized(auth: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if auth:
        try:
            payload = jwt.decode(
                auth.credentials,
                secret,
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]},
            )
            if payload["sub"] in accounts:
                return
        except jwt.InvalidTokenError:
            pass
    raise HTTPException(
        401, "Invalid bearer token", headers={"WWW-Authenticate": "Bearer"}
    )


def check_email(email, current_id=None):
    if any(
        u.email.casefold() == email.casefold() and u.id != current_id
        for u in users.values()
    ):
        raise HTTPException(400, "Email already registered")


def lookup(user_id):
    if user_id not in users:
        raise HTTPException(404, "User not found")
    return users[user_id]


@app.get("/")
async def root():
    return {"message": "User Service is running!", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc)}


@app.post("/users/", response_model=User, status_code=201)
async def create(data: UserCreate):
    global next_id
    check_email(data.email)
    user = User(**data.model_dump(), id=next_id, created_at=datetime.now(timezone.utc))
    users[user.id] = user
    next_id += 1
    notification = Notification(
        user_id=user.id, email=user.email, message=f"Welcome, {user.name}!"
    )
    async with httpx.AsyncClient(timeout=5) as client:
        try:
            response = await client.post(
                notify_url, json=notification.model_dump(mode="json")
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            logging.warning("Notification for user %s failed: %s", user.id, error)
    return user


@app.get("/users/", response_model=list[User])
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=0),
    min_age: int | None = Query(None, ge=0),
):
    selected = [
        u
        for u in users.values()
        if min_age is None or (u.age is not None and u.age > min_age)
    ]
    return selected[skip : skip + limit]


@app.get("/users/{user_id}", response_model=User)
async def get_user(user_id: int):
    return lookup(user_id)


@app.put("/users/{user_id}", response_model=User, dependencies=[Depends(authorized)])
async def update(user_id: int, data: UserCreate):
    user = lookup(user_id)
    check_email(data.email, user_id)
    users[user_id] = user.model_copy(update=data.model_dump())
    return users[user_id]


@app.delete("/users/{user_id}", dependencies=[Depends(authorized)])
async def delete(user_id: int):
    lookup(user_id)
    del users[user_id]
    return {"message": f"User {user_id} deleted successfully"}


@app.get("/users/{user_id}/posts")
async def posts(user_id: int):
    lookup(user_id)
    async with httpx.AsyncClient(timeout=8) as client:
        try:
            response = await client.get(posts_url, params={"userId": user_id})
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise HTTPException(
                502, f"Posts API returned {error.response.status_code}"
            ) from error
        except httpx.RequestError as error:
            raise HTTPException(503, "Posts API unavailable") from error
    return response.json()
