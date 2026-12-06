"""API del servidor SecureMsg (FastAPI + WebSocket)."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, Field

from .store import Store, UserExists

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
MAX_ENVELOPE_BYTES = 128 * 1024

DB_PATH = Path(os.environ.get("SECUREMSG_DB", "server.db"))
store = Store(DB_PATH)

app = FastAPI(
    title="SecureMsg Server",
    version="0.1.0",
    description="Relay de mensajes cifrados extremo a extremo. No ve texto plano.",
)


# --- modelos ---------------------------------------------------------------

class OtpkIn(BaseModel):
    id: int = Field(ge=1, le=2_147_483_647)
    pub: str


class BundleIn(BaseModel):
    identity_dh: str
    identity_sign: str
    spk_id: int = Field(ge=1, le=2_147_483_647)
    spk_pub: str
    spk_sig: str
    otpks: list[OtpkIn] = Field(default_factory=list)


class RegisterRequest(BaseModel):
    username: str
    password: str
    bundle: BundleIn


class LoginRequest(BaseModel):
    username: str
    password: str


class PrekeysRequest(BaseModel):
    otpks: list[OtpkIn]


class SendRequest(BaseModel):
    to: str
    envelope: dict[str, Any]


# --- utilidades ------------------------------------------------------------

import base64
import binascii


def _b64(value: str, expected: int | None, field: str) -> bytes:
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(400, f"{field} no es base64 válido") from exc
    if expected is not None and len(raw) != expected:
        raise HTTPException(400, f"{field} debe tener {expected} bytes")
    return raw


def _validate_username(username: str) -> None:
    if not USERNAME_RE.match(username):
        raise HTTPException(
            400,
            "usuario inválido: 3-32 caracteres alfanuméricos, punto, guion o guion bajo",
        )


def _decode_bundle(bundle: BundleIn) -> dict[str, Any]:
    return {
        "identity_dh": _b64(bundle.identity_dh, 32, "identity_dh"),
        "identity_sign": _b64(bundle.identity_sign, 32, "identity_sign"),
        "spk_id": bundle.spk_id,
        "spk_pub": _b64(bundle.spk_pub, 32, "spk_pub"),
        "spk_sig": _b64(bundle.spk_sig, 64, "spk_sig"),
        "otpks": [
            {"id": otpk.id, "pub": _b64(otpk.pub, 32, "otpk.pub")}
            for otpk in bundle.otpks
        ],
    }


def _encode_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    def enc(value: bytes) -> str:
        return base64.b64encode(value).decode("ascii")

    result: dict[str, Any] = {
        "username": bundle["username"],
        "identity_dh": enc(bundle["identity_dh"]),
        "identity_sign": enc(bundle["identity_sign"]),
        "spk_id": bundle["spk_id"],
        "spk_pub": enc(bundle["spk_pub"]),
        "spk_sig": enc(bundle["spk_sig"]),
        "otpk": None,
        "otpk_remaining": bundle["otpk_remaining"],
    }
    if bundle["otpk"]:
        result["otpk"] = {"id": bundle["otpk"]["id"], "pub": enc(bundle["otpk"]["pub"])}
    return result


def current_user(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "falta el token de autenticación")
    token = authorization.removeprefix("Bearer ").strip()
    username = store.username_for_token(token)
    if not username:
        raise HTTPException(401, "token inválido")
    return username


# --- gestor de conexiones WebSocket ----------------------------------------

class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, username: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(username, set()).add(websocket)

    def disconnect(self, username: str, websocket: WebSocket) -> None:
        sockets = self._connections.get(username)
        if sockets:
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(username, None)

    def is_online(self, username: str) -> bool:
        return bool(self._connections.get(username))

    def online_users(self) -> set[str]:
        return set(self._connections)

    async def send_to(self, username: str, message: dict[str, Any]) -> bool:
        sockets = list(self._connections.get(username, ()))
        if not sockets:
            return False
        delivered = False
        for ws in sockets:
            try:
                await ws.send_json(message)
                delivered = True
            except Exception:
                self.disconnect(username, ws)
        return delivered

    async def broadcast(self, message: dict[str, Any], exclude: str | None = None) -> None:
        for username in list(self._connections):
            if username != exclude:
                await self.send_to(username, message)


manager = ConnectionManager()


# --- endpoints HTTP ---------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/register", status_code=201)
def register(req: RegisterRequest) -> dict[str, str]:
    _validate_username(req.username)
    if len(req.password) < 8:
        raise HTTPException(400, "la contraseña debe tener al menos 8 caracteres")
    bundle = _decode_bundle(req.bundle)
    try:
        store.create_user(req.username, req.password, bundle)
    except UserExists as exc:
        raise HTTPException(409, "el usuario ya existe") from exc
    token = store.create_token(req.username)
    return {"username": req.username, "token": token}


@app.post("/api/login")
def login(req: LoginRequest) -> dict[str, str]:
    if not store.verify_login(req.username, req.password):
        raise HTTPException(401, "usuario o contraseña incorrectos")
    token = store.create_token(req.username)
    return {"username": req.username, "token": token}


@app.get("/api/users")
def list_users(user: Annotated[str, Depends(current_user)]) -> dict[str, Any]:
    online = manager.online_users()
    return {
        "users": [
            {"username": name, "online": name in online}
            for name in store.list_users()
            if name != user
        ]
    }


@app.get("/api/bundle/{username}")
def get_bundle(
    username: str, user: Annotated[str, Depends(current_user)]
) -> dict[str, Any]:
    if username == user:
        raise HTTPException(400, "no podés pedir tu propio bundle")
    bundle = store.take_bundle(username)
    if not bundle:
        raise HTTPException(404, "usuario inexistente")
    return _encode_bundle(bundle)


@app.post("/api/prekeys")
def upload_prekeys(
    req: PrekeysRequest, user: Annotated[str, Depends(current_user)]
) -> dict[str, int]:
    otpks = [
        {"id": otpk.id, "pub": _b64(otpk.pub, 32, "otpk.pub")} for otpk in req.otpks
    ]
    count = store.add_otpks(user, otpks)
    return {"otpk_count": count}


@app.get("/api/my-prekeys")
def my_prekeys(user: Annotated[str, Depends(current_user)]) -> dict[str, int]:
    return {"otpk_count": store.count_otpks(user)}


@app.post("/api/send")
async def send(
    req: SendRequest, user: Annotated[str, Depends(current_user)]
) -> dict[str, Any]:
    if req.to == user:
        raise HTTPException(400, "no podés enviarte mensajes a vos mismo")
    if not store.user_exists(req.to):
        raise HTTPException(404, "destinatario inexistente")
    if req.envelope.get("sender") != user or req.envelope.get("recipient") != req.to:
        raise HTTPException(400, "el sobre no coincide con remitente/destinatario")
    if len(json.dumps(req.envelope)) > MAX_ENVELOPE_BYTES:
        raise HTTPException(413, "sobre demasiado grande")

    msg_id, ts = store.store_message(user, req.to, req.envelope)
    payload = {
        "type": "message",
        "id": msg_id,
        "from": user,
        "envelope": req.envelope,
        "ts": ts,
    }
    if await manager.send_to(req.to, payload):
        store.mark_delivered([msg_id])
    return {"id": msg_id, "ts": ts}


# --- WebSocket --------------------------------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(default="")) -> None:
    username = store.username_for_token(token)
    if not username:
        await websocket.close(code=4401)
        return

    await manager.connect(username, websocket)
    try:
        await websocket.send_json(
            {
                "type": "welcome",
                "username": username,
                "otpk_count": store.count_otpks(username),
            }
        )

        pending = store.pending_messages(username)
        if pending:
            for item in pending:
                await websocket.send_json(
                    {
                        "type": "message",
                        "id": item["id"],
                        "from": item["sender"],
                        "envelope": item["envelope"],
                        "ts": item["ts"],
                    }
                )
            store.mark_delivered([item["id"] for item in pending])

        await manager.broadcast(
            {"type": "presence", "user": username, "online": True}, exclude=username
        )

        while True:
            raw = await websocket.receive_text()
            if raw == "ping":
                await websocket.send_text("pong")
            else:
                await websocket.send_json({"type": "ack"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(username, websocket)
        if not manager.is_online(username):
            await manager.broadcast(
                {"type": "presence", "user": username, "online": False}
            )
