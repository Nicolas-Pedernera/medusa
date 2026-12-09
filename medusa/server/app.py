"""API del servidor Medusa (FastAPI + WebSocket).

Plataforma privada: no hay directorio público de usuarios. Cada cuenta tiene un
ID numérico que el usuario comparte manualmente con sus contactos.
"""
from __future__ import annotations

import base64
import binascii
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
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .store import Store, StoreError

# Los IDs nuevos tienen 10 dígitos; se aceptan 9 para cuentas antiguas.
USER_ID_RE = re.compile(r"^\d{9,10}$")
MAX_ENVELOPE_BYTES = 24 * 1024 * 1024

DB_PATH = Path(os.environ.get("MEDUSA_DB", "server.db"))
store = Store(DB_PATH)

_docs_enabled = os.environ.get("MEDUSA_DOCS") == "1"
app = FastAPI(
    title="Medusa",
    version="0.2.2",
    description="Relay privado de mensajes cifrados extremo a extremo.",
    docs_url="/docs" if _docs_enabled else None,
    redoc_url=None,
    openapi_url="/openapi.json" if _docs_enabled else None,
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
    password: str
    bundle: BundleIn


class LoginRequest(BaseModel):
    user_id: str
    password: str


class PrekeysRequest(BaseModel):
    otpks: list[OtpkIn]


class SendRequest(BaseModel):
    to: str
    envelope: dict[str, Any]


class PresenceRequest(BaseModel):
    visible: bool


class VaultIn(BaseModel):
    version: int = Field(ge=0)
    blob: str = Field(min_length=2, max_length=16 * 1024 * 1024)


# --- utilidades ------------------------------------------------------------

def _b64(value: str, expected: int | None, field: str) -> bytes:
    try:
        raw = base64.b64decode(value.encode("ascii"), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(400, f"{field} no es base64 válido") from exc
    if expected is not None and len(raw) != expected:
        raise HTTPException(400, f"{field} debe tener {expected} bytes")
    return raw


def _validate_user_id(user_id: str) -> None:
    if not USER_ID_RE.match(user_id):
        raise HTTPException(400, "ID inválido: debe tener 10 dígitos")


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
        "user_id": bundle["user_id"],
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
    user_id = store.user_for_token(token)
    if not user_id:
        raise HTTPException(401, "token inválido")
    return user_id


# --- gestor de conexiones WebSocket ----------------------------------------

class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}
        # Usuarios conectados pero que eligieron no mostrarse "en línea".
        self.invisible: set[str] = set()

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if sockets:
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(user_id, None)

    def is_online(self, user_id: str) -> bool:
        return bool(self._connections.get(user_id))

    def is_visible(self, user_id: str) -> bool:
        return self.is_online(user_id) and user_id not in self.invisible

    async def send_to(self, user_id: str, message: dict[str, Any]) -> bool:
        sockets = list(self._connections.get(user_id, ()))
        if not sockets:
            return False
        delivered = False
        for ws in sockets:
            try:
                await ws.send_json(message)
                delivered = True
            except Exception:
                self.disconnect(user_id, ws)
        return delivered

manager = ConnectionManager()


async def _notify_presence(user_id: str, online: bool) -> None:
    """Avisa solo a los pares que ya intercambiaron mensajes con este ID."""
    for peer in store.peers_of(user_id):
        if manager.is_online(peer):
            await manager.send_to(
                peer, {"type": "presence", "user": user_id, "online": online}
            )


# --- endpoints HTTP ---------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/register", status_code=201)
def register(req: RegisterRequest) -> dict[str, str]:
    if len(req.password) < 8:
        raise HTTPException(400, "la contraseña debe tener al menos 8 caracteres")
    bundle = _decode_bundle(req.bundle)
    try:
        user_id = store.create_user(req.password, bundle)
    except StoreError as exc:
        raise HTTPException(503, str(exc)) from exc
    token = store.create_token(user_id)
    return {"user_id": user_id, "token": token}


@app.post("/api/login")
def login(req: LoginRequest) -> dict[str, str]:
    _validate_user_id(req.user_id)
    if not store.verify_login(req.user_id, req.password):
        raise HTTPException(401, "ID o contraseña incorrectos")
    token = store.create_token(req.user_id)
    return {"user_id": req.user_id, "token": token}


@app.get("/api/users/{user_id}")
def lookup_user(
    user_id: str, user: Annotated[str, Depends(current_user)]
) -> dict[str, Any]:
    """Permite verificar que un ID existe antes de agregarlo como contacto."""
    _validate_user_id(user_id)
    if not store.user_exists(user_id):
        raise HTTPException(404, "ID inexistente")
    return {"user_id": user_id, "exists": True}


@app.get("/api/bundle/{user_id}")
def get_bundle(
    user_id: str, user: Annotated[str, Depends(current_user)]
) -> dict[str, Any]:
    _validate_user_id(user_id)
    if user_id == user:
        raise HTTPException(400, "no podés pedir tu propio bundle")
    bundle = store.take_bundle(user_id)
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


@app.post("/api/presence")
async def set_presence(
    req: PresenceRequest, user: Annotated[str, Depends(current_user)]
) -> dict[str, bool]:
    """Permite aparecer "en línea" o pasar desapercibido (invisible)."""
    if req.visible:
        manager.invisible.discard(user)
    else:
        manager.invisible.add(user)
    await _notify_presence(user, req.visible and manager.is_online(user))
    return {"visible": req.visible}


@app.get("/api/my-prekeys")
def my_prekeys(user: Annotated[str, Depends(current_user)]) -> dict[str, int]:
    return {"otpk_count": store.count_otpks(user)}


@app.get("/api/vault")
def get_vault(user: Annotated[str, Depends(current_user)]) -> dict[str, Any]:
    """Copia cifrada de la bóveda del usuario (el servidor no puede abrirla)."""
    row = store.get_vault(user)
    if not row:
        raise HTTPException(404, "no hay bóveda sincronizada")
    return row


@app.put("/api/vault")
def put_vault(
    req: VaultIn, user: Annotated[str, Depends(current_user)]
) -> dict[str, int]:
    version = store.put_vault(user, req.version, req.blob)
    if version is None:
        raise HTTPException(409, "la bóveda cambió en otro dispositivo")
    return {"version": version}


@app.post("/api/send")
async def send(
    req: SendRequest, user: Annotated[str, Depends(current_user)]
) -> dict[str, Any]:
    _validate_user_id(req.to)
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
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(default=""),
    invisible: int = Query(default=0),
) -> None:
    user_id = store.user_for_token(token)
    if not user_id:
        await websocket.close(code=4401)
        return

    await manager.connect(user_id, websocket)
    if invisible:
        manager.invisible.add(user_id)
    try:
        await websocket.send_json(
            {
                "type": "welcome",
                "user_id": user_id,
                "otpk_count": store.count_otpks(user_id),
            }
        )

        pending = store.pending_messages(user_id)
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

        # Snapshot de presencia, solo para pares conocidos.
        for peer in store.peers_of(user_id):
            if manager.is_visible(peer):
                await websocket.send_json(
                    {"type": "presence", "user": peer, "online": True}
                )
        if manager.is_visible(user_id):
            await _notify_presence(user_id, True)

        while True:
            raw = await websocket.receive_text()
            if raw == "ping":
                await websocket.send_text("pong")
            else:
                await websocket.send_json({"type": "ack"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(user_id, websocket)
        if not manager.is_online(user_id):
            await _notify_presence(user_id, False)


# --- web pública -----------------------------------------------------------
# Landing estática en el mismo origen que la API (sin CORS, sin CDNs externos).
# Se monta al final para no tapar las rutas de la API y del WebSocket.
WEB_DIR = Path(__file__).with_name("web")
if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
