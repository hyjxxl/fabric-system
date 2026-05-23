from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import json, os, time, uuid
from database import SessionLocal
from models.fabric import Base

router = APIRouter(prefix="/api/auth", tags=["auth"])

# 简易内存验证码存储
code_store: dict[str, dict] = {}

# 简易用户表（内存），后续可迁移到 SQLite
USERS_FILE = os.path.join(os.path.dirname(__file__), "..", "users.json")

def _load_users() -> dict:
    try:
        with open(USERS_FILE) as f:
            return json.load(f)
    except:
        return {}

def _save_users(users: dict):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


class SendCodeRequest(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None

class LoginRequest(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    code: Optional[str] = None
    account: Optional[str] = None
    password: Optional[str] = None

class TokenResponse(BaseModel):
    token: str
    user: dict


@router.post("/send-code")
def send_code(body: SendCodeRequest):
    target = body.phone or body.email
    if not target:
        raise HTTPException(400, "请提供手机号或邮箱")
    code = str(uuid.uuid4().int)[:6]
    code_store[target] = {"code": code, "expires": time.time() + 300}
    print(f"[auth] 验证码发送到 {target}: {code}")
    return {"success": True, "code": code}  # 开发环境直接返回验证码


@router.post("/login")
def login(body: LoginRequest):
    users = _load_users()
    user = None

    if body.phone and body.code:
        stored = code_store.get(body.phone)
        if not stored or stored["expires"] < time.time() or stored["code"] != body.code:
            raise HTTPException(400, "验证码错误或已过期")
        code_store.pop(body.phone, None)
        user = users.get(body.phone) or users.get(f"phone:{body.phone}")
        if not user:
            uid = f"user-{uuid.uuid4().hex[:8]}"
            user = {"id": uid, "phone": body.phone, "nickname": f"面料用户{uid[-4:]}", "created_at": time.strftime("%Y-%m-%d")}
            users[body.phone] = user
            _save_users(users)

    elif body.email and body.code:
        stored = code_store.get(body.email)
        if not stored or stored["expires"] < time.time() or stored["code"] != body.code:
            raise HTTPException(400, "验证码错误或已过期")
        code_store.pop(body.email, None)
        user = users.get(body.email) or users.get(f"email:{body.email}")
        if not user:
            uid = f"user-{uuid.uuid4().hex[:8]}"
            user = {"id": uid, "email": body.email, "nickname": f"面料用户{uid[-4:]}", "created_at": time.strftime("%Y-%m-%d")}
            users[body.email] = user
            _save_users(users)

    elif body.account and body.password:
        user = users.get(body.account)
        if not user:
            raise HTTPException(400, "账号不存在")
        if user.get("password") != body.password:
            raise HTTPException(400, "密码错误")

    else:
        raise HTTPException(400, "请提供有效的登录信息")

    # 简易 token
    token = f"tk_{user['id']}_{int(time.time())}"
    user["token"] = token
    users[user["id"]] = user
    _save_users(users)

    return {"token": token, "user": {"id": user["id"], "nickname": user.get("nickname", ""), "phone": user.get("phone", "")}}


@router.get("/me")
def me(token: str = ""):
    if not token:
        raise HTTPException(401, "请先登录")
    users = _load_users()
    for u in users.values():
        if u.get("token") == token:
            return {"user": u}
    raise HTTPException(401, "登录已过期")
