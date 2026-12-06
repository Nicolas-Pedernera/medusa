"""Persistencia del servidor (SQLite).

El servidor guarda:
  * cuentas y hashes de contraseña (scrypt),
  * claves PÚBLICAS (identidad, SPK, OTPKs) para repartir bundles,
  * mensajes cifrados en cola para destinatarios desconectados.

Nunca almacena claves privadas ni texto plano.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1


class UserExists(Exception):
    pass


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username      TEXT PRIMARY KEY,
                    pw_salt       BLOB NOT NULL,
                    pw_hash       BLOB NOT NULL,
                    identity_dh   BLOB NOT NULL,
                    identity_sign BLOB NOT NULL,
                    spk_id        INTEGER NOT NULL,
                    spk_pub       BLOB NOT NULL,
                    spk_sig       BLOB NOT NULL,
                    created_at    REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS otpks (
                    username TEXT NOT NULL,
                    id       INTEGER NOT NULL,
                    pub      BLOB NOT NULL,
                    PRIMARY KEY (username, id),
                    FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS tokens (
                    token      TEXT PRIMARY KEY,
                    username   TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender    TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    envelope  TEXT NOT NULL,
                    ts        REAL NOT NULL,
                    delivered INTEGER NOT NULL DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_messages_pending
                    ON messages(recipient, delivered);
                """
            )

    # --- cuentas ------------------------------------------------------------

    @staticmethod
    def hash_password(password: str) -> tuple[bytes, bytes]:
        salt = secrets.token_bytes(16)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=SCRYPT_N,
            r=SCRYPT_R,
            p=SCRYPT_P,
            dklen=32,
        )
        return salt, digest

    @staticmethod
    def check_password(password: str, salt: bytes, expected: bytes) -> bool:
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=SCRYPT_N,
            r=SCRYPT_R,
            p=SCRYPT_P,
            dklen=32,
        )
        return hmac.compare_digest(digest, expected)

    def create_user(self, username: str, password: str, bundle: dict[str, Any]) -> None:
        salt, digest = self.hash_password(password)
        with self._lock, self._conn:
            exists = self._conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone()
            if exists:
                raise UserExists(username)
            self._conn.execute(
                """INSERT INTO users
                   (username, pw_salt, pw_hash, identity_dh, identity_sign,
                    spk_id, spk_pub, spk_sig, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    username,
                    salt,
                    digest,
                    bundle["identity_dh"],
                    bundle["identity_sign"],
                    bundle["spk_id"],
                    bundle["spk_pub"],
                    bundle["spk_sig"],
                    time.time(),
                ),
            )
            for otpk in bundle.get("otpks", []):
                self._conn.execute(
                    "INSERT OR REPLACE INTO otpks (username, id, pub) VALUES (?, ?, ?)",
                    (username, otpk["id"], otpk["pub"]),
                )

    def verify_login(self, username: str, password: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT pw_salt, pw_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
        if not row:
            # Mismo costo para no filtrar qué usuarios existen.
            self.check_password(password, b"\x00" * 16, b"\x00" * 32)
            return False
        return self.check_password(password, row["pw_salt"], row["pw_hash"])

    def user_exists(self, username: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            ).fetchone()
        return row is not None

    def list_users(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT username FROM users ORDER BY username"
            ).fetchall()
        return [r["username"] for r in rows]

    # --- tokens -------------------------------------------------------------

    def create_token(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO tokens (token, username, created_at) VALUES (?, ?, ?)",
                (token, username, time.time()),
            )
        return token

    def username_for_token(self, token: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT username FROM tokens WHERE token = ?", (token,)
            ).fetchone()
        return row["username"] if row else None

    # --- bundles / preclaves ------------------------------------------------

    def add_otpks(self, username: str, otpks: list[dict[str, Any]]) -> int:
        with self._lock, self._conn:
            for otpk in otpks:
                self._conn.execute(
                    "INSERT OR REPLACE INTO otpks (username, id, pub) VALUES (?, ?, ?)",
                    (username, otpk["id"], otpk["pub"]),
                )
        return self.count_otpks(username)

    def count_otpks(self, username: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM otpks WHERE username = ?", (username,)
            ).fetchone()
        return int(row["n"])

    def take_bundle(self, username: str) -> dict[str, Any] | None:
        """Devuelve el bundle público y consume una OTPK de forma atómica."""
        with self._lock, self._conn:
            row = self._conn.execute(
                """SELECT username, identity_dh, identity_sign,
                          spk_id, spk_pub, spk_sig
                   FROM users WHERE username = ?""",
                (username,),
            ).fetchone()
            if not row:
                return None
            otpk = self._conn.execute(
                "SELECT id, pub FROM otpks WHERE username = ? ORDER BY id LIMIT 1",
                (username,),
            ).fetchone()
            if otpk:
                self._conn.execute(
                    "DELETE FROM otpks WHERE username = ? AND id = ?",
                    (username, otpk["id"]),
                )
            remaining = self._conn.execute(
                "SELECT COUNT(*) AS n FROM otpks WHERE username = ?", (username,)
            ).fetchone()["n"]

        return {
            "username": row["username"],
            "identity_dh": row["identity_dh"],
            "identity_sign": row["identity_sign"],
            "spk_id": row["spk_id"],
            "spk_pub": row["spk_pub"],
            "spk_sig": row["spk_sig"],
            "otpk": {"id": otpk["id"], "pub": otpk["pub"]} if otpk else None,
            "otpk_remaining": int(remaining),
        }

    # --- mensajes -----------------------------------------------------------

    def store_message(self, sender: str, recipient: str, envelope: dict[str, Any]) -> tuple[int, float]:
        ts = time.time()
        payload = json.dumps(envelope, separators=(",", ":"))
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO messages (sender, recipient, envelope, ts) VALUES (?, ?, ?, ?)",
                (sender, recipient, payload, ts),
            )
            msg_id = int(cur.lastrowid)
        return msg_id, ts

    def pending_messages(self, username: str, limit: int = 500) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """SELECT id, sender, envelope, ts FROM messages
                   WHERE recipient = ? AND delivered = 0
                   ORDER BY id LIMIT ?""",
                (username, limit),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "sender": r["sender"],
                "envelope": json.loads(r["envelope"]),
                "ts": r["ts"],
            }
            for r in rows
        ]

    def mark_delivered(self, ids: list[int]) -> None:
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE messages SET delivered = 1 WHERE id IN ({placeholders})", ids
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
