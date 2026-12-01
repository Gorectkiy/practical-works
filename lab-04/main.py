import os
import logging
import secrets
import hashlib
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

if not Path(".env").is_file():
    raise RuntimeError("Требуется .env")
load_dotenv(".env")
key = os.environ["SECRET_KEY"]
if len(key) < 32:
    raise RuntimeError("Требуется ключ длиной от 32 символов")
app = FastAPI()
users = {}
revoked = set()
oauth = OAuth2PasswordBearer(tokenUrl="/token")


class Login(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=8)


class Registration(Login):
    role: Literal["user", "admin"] = "user"


class Refresh(BaseModel):
    refresh_token: str


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


@app.post("/register", status_code=201)
async def register(data: Registration):
    if data.role == "admin" and data.username != os.getenv("ADMIN_USERNAME"):
        raise HTTPException(403)
    if data.role == "admin" and not secrets.compare_digest(data.password, os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "")):
        raise HTTPException(403)
    if data.username in users:
        raise HTTPException(409)
    salt = secrets.token_bytes(16)
    users[data.username] = dict(salt=salt, hashed=digest(data.password,salt), role=data.role, epoch=0)
    return {"username": data.username}


def issue(name, kind, minutes):
    claims = dict(sub=name, typ=kind, jti=secrets.token_hex(16), ver=users[name]["epoch"],
                  exp=datetime.now(timezone.utc)+timedelta(minutes=minutes))
    return jwt.encode(claims,key,algorithm="HS256")


def pair(name):
    return dict(access_token=issue(name,"access",int(os.getenv("ACCESS_MINUTES","15"))),
                refresh_token=issue(name,"refresh",10080),token_type="bearer")


def decode(token, kind):
    try:
        p = jwt.decode(token,key,algorithms=["HS256"],options={"require":["exp","sub","typ","jti","ver"]})
        if p["typ"] == kind and p["sub"] in users:
            if kind == "access" or (p["jti"] not in revoked and p["ver"] == users[p["sub"]]["epoch"]):
                return p
    except jwt.InvalidTokenError:
        pass
    raise HTTPException(401)


def login(name,password):
    u = users.get(name)
    valid = bool(u and secrets.compare_digest(u["hashed"],digest(password,u["salt"])))
    logging.getLogger("uvicorn.error").info("login username=%r success=%s",name,valid)
    if not valid:
        raise HTTPException(401)
    return pair(name)


@app.post("/token")
async def token(data: OAuth2PasswordRequestForm = Depends()):
    return login(data.username,data.password)


@app.post("/token/custom")
async def custom(data: Login):
    return login(data.username,data.password)


@app.post("/refresh")
async def refresh(data: Refresh):
    p = decode(data.refresh_token,"refresh")
    revoked.add(p["jti"])
    return pair(p["sub"])


@app.post("/logout")
async def logout(data: Refresh):
    revoked.add(decode(data.refresh_token,"refresh")["jti"])
    return {"status":"ok"}


def current(token: str = Depends(oauth)):
    return decode(token,"access")["sub"]


@app.post("/token/revoke-all")
async def revoke(name=Depends(current)):
    users[name]["epoch"] += 1
    return {"status":"ok"}


@app.get("/protected")
async def protected(name=Depends(current)):
    return {"username":name,"role":users[name]["role"]}


@app.get("/protected/admin")
async def admin(name=Depends(current)):
    if users[name]["role"] != "admin":
        raise HTTPException(403)
    return {"username":name}


@app.get("/")
@app.get("/public-info")
async def public():
    return {"service":"JWT","docs":"/docs"}
