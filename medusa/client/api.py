"""Cliente HTTP + WebSocket contra el servidor Medusa."""
from __future__ import annotations

import json
import threading
import time
from typing import Any, Callable
from urllib.parse import quote, urlparse

import httpx
from websockets.sync.client import connect


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def ws_base_url(base_url: str) -> str:
    parsed = urlparse(base_url.rstrip("/"))
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return f"{scheme}://{parsed.netloc}{parsed.path}"


class ApiClient:
    def __init__(self, base_url: str, timeout: float = 15.0):
        if not base_url.startswith(("http://", "https://")):
            base_url = "http://" + base_url
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(timeout=timeout)

    def close(self) -> None:
        self._http.close()

    def _request(
        self,
        method: str,
        path: str,
        token: str | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = self._http.request(
                method, self.base_url + path, headers=headers, json=json_body
            )
        except httpx.HTTPError as exc:
            raise ApiError(0, f"no se pudo conectar al servidor: {exc}") from exc

        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except Exception:
                detail = response.text or f"HTTP {response.status_code}"
            raise ApiError(response.status_code, str(detail))
        return response.json()

    # --- API ---------------------------------------------------------------

    def register(self, password: str, bundle: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/register",
            json_body={"password": password, "bundle": bundle},
        )

    def login(self, user_id: str, password: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/login",
            json_body={"user_id": user_id, "password": password},
        )

    def user_exists(self, token: str, user_id: str) -> bool:
        try:
            self._request("GET", f"/api/users/{quote(user_id)}", token)
        except ApiError as exc:
            if exc.status == 404:
                return False
            raise
        return True

    def fetch_bundle(self, token: str, user_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/bundle/{quote(user_id)}", token)

    def upload_prekeys(self, token: str, otpks: list[dict[str, Any]]) -> int:
        return self._request(
            "POST", "/api/prekeys", token, {"otpks": otpks}
        )["otpk_count"]

    def my_prekeys(self, token: str) -> int:
        return self._request("GET", "/api/my-prekeys", token)["otpk_count"]

    def fetch_vault(self, token: str) -> dict[str, Any] | None:
        try:
            return self._request("GET", "/api/vault", token)
        except ApiError as exc:
            if exc.status == 404:
                return None
            raise

    def upload_vault(self, token: str, version: int, blob: str) -> int:
        return self._request(
            "PUT", "/api/vault", token, {"version": int(version), "blob": blob}
        )["version"]

    def send(self, token: str, to: str, envelope: dict[str, Any]) -> dict[str, Any]:
        return self._request(
            "POST", "/api/send", token, {"to": to, "envelope": envelope}
        )

    def set_presence(self, token: str, visible: bool) -> None:
        self._request(
            "POST", "/api/presence", token, {"visible": bool(visible)}
        )


class WebSocketListener(threading.Thread):
    """Hilo de fondo que mantiene la conexión WebSocket y reconecta solo."""

    def __init__(
        self,
        base_url: str,
        token: str,
        on_message: Callable[[dict[str, Any]], None],
        on_status: Callable[[str], None],
        invisible: bool = False,
    ):
        super().__init__(daemon=True, name="medusa-ws")
        url = f"{ws_base_url(base_url)}/ws?token={quote(token)}"
        if invisible:
            url += "&invisible=1"
        self.url = url
        self._on_message = on_message
        self._on_status = on_status
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                with connect(
                    self.url,
                    open_timeout=10,
                    ping_interval=20,
                    max_size=None,  # adjuntos cifrados; el servidor valida el tamaño
                ) as ws:
                    self._on_status("connected")
                    while not self._stop.is_set():
                        try:
                            raw = ws.recv(timeout=1.0)
                        except TimeoutError:
                            continue
                        if isinstance(raw, bytes):
                            continue
                        if raw == "pong":
                            continue
                        try:
                            payload = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        self._on_message(payload)
            except Exception:
                if self._stop.is_set():
                    break
                self._on_status("reconnecting")
                self._stop.wait(2.0)
        self._on_status("disconnected")


def utc_now() -> float:
    return time.time()
