"""MedCare account registration and opaque, server-side login sessions."""

from hashlib import scrypt, sha256
from functools import lru_cache
from hmac import compare_digest
import os
import secrets
import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import Field, SecretStr, field_validator

from medical_chatbot.schemas.base import NonEmpty, Schema

COOKIE = "medcare_session"
SESSION_SECONDS = 8 * 60 * 60
LOGIN_WINDOW = 15 * 60
MAX_FAILURES = 5
Role = Literal["PATIENT", "DOCTOR", "ADMIN"]


class Login(Schema):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().casefold() if isinstance(value, str) else value


class Register(Login):
    name: NonEmpty = Field(max_length=100)
    password: SecretStr = Field(min_length=10, max_length=128)


class CreateAccount(Register):
    role: Literal["PATIENT", "DOCTOR"] = "DOCTOR"


class Account(Schema):
    id: str
    name: str
    email: str
    role: Role


class AuthSession(Schema):
    user: Account | None
    requires_profile_completion: bool = False


class AccountList(Schema):
    items: list[Account]
    total: int
    counts: dict[Role, int]


def create_account(store, body: Register, role: Role = "PATIENT") -> Account:
    """Provision an account inside the caller's transaction; never store plaintext."""
    if store.get("auth_users", (body.email,)) is not None:
        raise HTTPException(409, "Email đã được đăng ký. Hãy đăng nhập.")
    salt = secrets.token_hex(16)
    account = Account(id=f"user_{uuid4().hex}", name=body.name, email=body.email, role=role)
    store.put("auth_users", (body.email,), {
        **account.model_dump(), "salt": salt,
        "password_hash": _hash_password(body.password.get_secret_value(), salt),
    })
    return account


def _hash_password(password: str, salt: str) -> str:
    # scrypt N=2^15, r=8, p=3; bounded input and random salt per account.
    return scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt),
                  n=32768, r=8, p=3, maxmem=64 * 1024 * 1024, dklen=32).hex()


@lru_cache(maxsize=1)
def _dummy_credentials():
    salt = secrets.token_hex(16)
    return salt, _hash_password(secrets.token_urlsafe(24), salt)


def find_account(store, request: Request):
    token = request.cookies.get(COOKIE, "")
    if not token or len(token) > 256:
        return None
    session = store.get("auth_sessions", (sha256(token.encode()).hexdigest(),))
    if not session or session["revoked"] or session["expires_at"] <= time.time():
        return None
    return store.get("auth_users", (session["email"],))


def require_role(store, request: Request, role: Role) -> Account:
    """Recheck the stored session and role inside the caller's transaction."""
    account = find_account(store, request)
    if not account:
        raise HTTPException(401, "Cần đăng nhập để tiếp tục.")
    if account["role"] != role:
        raise HTTPException(403, "Tài khoản không có quyền truy cập khu vực này.")
    return Account(**{key: account[key] for key in Account.model_fields})


def build_auth_router(store) -> APIRouter:
    router = APIRouter(prefix="/auth", tags=["Accounts"])

    def account_session(account) -> AuthSession:
        if not account:
            return AuthSession(user=None)
        user = Account(**{key: account[key] for key in Account.model_fields})
        if user.role != "PATIENT":
            return AuthSession(user=user)
        profile = store.get("patient_profiles", (user.id,)) or {}
        required = ("name", "birth_date", "phone", "sex")
        complete = all(str(profile.get(field) or "").strip() for field in required)
        return AuthSession(user=user, requires_profile_completion=not complete)

    def set_session(response: Response, account) -> AuthSession:
        token = secrets.token_urlsafe(32)
        store.put("auth_sessions", (sha256(token.encode()).hexdigest(),), {
            "email": account["email"], "expires_at": time.time() + SESSION_SECONDS,
            "revoked": False,
        })
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=os.getenv("MEDCARE_COOKIE_SECURE", "false").lower() == "true",
                            samesite="strict", path="/")
        response.headers["Cache-Control"] = "no-store"
        return account_session(account)

    @router.post("/register", response_model=AuthSession, response_model_exclude_defaults=True, status_code=201)
    def register(body: Register, response: Response):
        with store.transaction():
            account = create_account(store, body)
            return set_session(response, account.model_dump())

    @router.post("/login", response_model=AuthSession, response_model_exclude_defaults=True)
    def login(body: Login, request: Request, response: Response):
        address = request.client.host if request.client else "local"
        limit_key = (sha256(f"{address}|{body.email}".encode()).hexdigest(),)
        with store.transaction():
            attempts = store.get("auth_login_limits", limit_key)
            now = time.time()
            if attempts and attempts["until"] > now and attempts["failures"] >= MAX_FAILURES:
                raise HTTPException(429, "Đã thử quá nhiều lần. Hãy thử lại sau 15 phút.")
            account = store.get("auth_users", (body.email,))
            dummy_salt, dummy_hash = _dummy_credentials()
            expected = account["password_hash"] if account else dummy_hash
            actual = _hash_password(body.password.get_secret_value(), account["salt"] if account else dummy_salt)
            valid = compare_digest(actual, expected) and account is not None
            if valid:
                store.put("auth_login_limits", limit_key, {"failures": 0, "until": now})
                return set_session(response, account)
            if not attempts or attempts["until"] <= now:
                attempts = {"failures": 0, "until": now + LOGIN_WINDOW}
            store.put("auth_login_limits", limit_key, {**attempts, "failures": attempts["failures"] + 1})
        # Raise after committing the failure count.
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")

    @router.get("/session", response_model=AuthSession, response_model_exclude_defaults=True)
    def session(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            account = find_account(store, request)
            return account_session(account)

    @router.post("/logout", status_code=204)
    def logout(request: Request, response: Response):
        token = request.cookies.get(COOKIE, "")
        if token and len(token) <= 256:
            with store.transaction():
                key = (sha256(token.encode()).hexdigest(),)
                session = store.get("auth_sessions", key)
                if session:
                    store.put("auth_sessions", key, {**session, "revoked": True})
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
        response.headers["Cache-Control"] = "no-store"

    @router.get("/doctor-access", response_model=Account)
    def doctor_access(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            return require_role(store, request, "DOCTOR")

    @router.get("/admin-access", response_model=Account)
    def admin_access(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            return require_role(store, request, "ADMIN")

    @router.get("/accounts", response_model=AccountList)
    def accounts(request: Request, response: Response,
                 offset: int = Query(default=0, ge=0),
                 limit: int = Query(default=20, ge=1, le=100),
                 role: Role | None = None):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            require_role(store, request, "ADMIN")
            records, total, counts = store.list_accounts(offset, limit, role)
            return AccountList(items=[Account(**record) for record in records], total=total, counts=counts)

    @router.post("/accounts", response_model=Account, status_code=201)
    def provision(body: CreateAccount, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            require_role(store, request, "ADMIN")
            return create_account(store, body, body.role)

    return router
