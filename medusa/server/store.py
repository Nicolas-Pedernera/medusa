"""Persistencia del servidor (SQLite).

El servidor guarda:
  * cuentas identificadas por un ID numérico y hashes de contraseña (scrypt),
  * claves PÚBLICAS (identidad, SPK, OTPKs) para repartir bundles,
  * mensajes cifrados en cola para destinatarios desconectados.

Nunca almacena claves privadas ni texto plano, y no expone un directorio de usuarios.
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

# IDs de 10 dígitos (el primero nunca es 0), elegidos al azar por el servidor.
USER_ID_MIN = 1_000_000_000
USER_ID_RANGE = 9_000_000_000


class StoreError(Exception):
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
        self._migrate()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id       TEXT PRIMARY KEY,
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
                    user_id TEXT NOT NULL,
                    id      INTEGER NOT NULL,
                    pub     BLOB NOT NULL,
                    PRIMARY KEY (user_id, id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS tokens (
                    token      TEXT PRIMARY KEY,
                    user_id    TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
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

                -- Pares que ya intercambiaron mensajes. Se usa solo para enviar
                -- presencia a contactos y no filtrar el estado de todos los IDs.
                CREATE TABLE IF NOT EXISTS peers (
                    user_id    TEXT NOT NULL,
                    peer_id    TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    PRIMARY KEY (user_id, peer_id)
                );

                -- Copia cifrada de la bóveda del cliente (el servidor no puede
                -- abrirla: la clave sale de la contraseña del usuario).
                CREATE TABLE IF NOT EXISTS vaults (
                    user_id    TEXT PRIMARY KEY,
                    version    INTEGER NOT NULL,
                    blob       TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )

    def _migrate(self) -> None:
        """Migra bases de la versión anterior basada en nombres de usuario."""
        with self._lock:
            with self._conn:
                for table in ("users", "otpks", "tokens"):
                    columns = {
                        row["name"]
                        for row in self._conn.execute(
                            f"PRAGMA table_info({table})"
                        )
                    }
                    if "username" in columns and "user_id" not in columns:
                        self._conn.execute(
                            f"ALTER TABLE {table} RENAME COLUMN username TO user_id"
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

    def _new_user_id(self) -> str:
        while True:
            candidate = str(USER_ID_MIN + secrets.randbelow(USER_ID_RANGE))
            row = self._conn.execute(
                "SELECT 1 FROM users WHERE user_id = ?", (candidate,)
            ).fetchone()
            if not row:
                return candidate

    def create_user(self, password: str, bundle: dict[str, Any]) -> str:
        """Crea la cuenta con un ID numérico único y devuelve el ID."""
        salt, digest = self.hash_password(password)
        with self._lock:
            for _ in range(8):
                user_id = self._new_user_id()
                try:
                    with self._conn:
                        self._conn.execute(
                            """INSERT INTO users
                               (user_id, pw_salt, pw_hash, identity_dh, identity_sign,
                                spk_id, spk_pub, spk_sig, created_at)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (
                                user_id,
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
                                "INSERT OR REPLACE INTO otpks (user_id, id, pub) VALUES (?, ?, ?)",
                                (user_id, otpk["id"], otpk["pub"]),
                            )
                    return user_id
                except sqlite3.IntegrityError:
                    continue
        raise StoreError("no se pudo asignar un ID único")

    def verify_login(self, user_id: str, password: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT pw_salt, pw_hash FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
        if not row:
            # Mismo costo para no filtrar qué IDs existen.
            self.check_password(password, b"\x00" * 16, b"\x00" * 32)
            return False
        return self.check_password(password, row["pw_salt"], row["pw_hash"])

    def user_exists(self, user_id: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
        return row is not None

    # --- tokens -------------------------------------------------------------

    def create_token(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO tokens (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, user_id, time.time()),
            )
        return token

    def user_for_token(self, token: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id FROM tokens WHERE token = ?", (token,)
            ).fetchone()
        return row["user_id"] if row else None

    # --- bundles / preclaves ------------------------------------------------

    def add_otpks(self, user_id: str, otpks: list[dict[str, Any]]) -> int:
        with self._lock, self._conn:
            for otpk in otpks:
                self._conn.execute(
                    "INSERT OR REPLACE INTO otpks (user_id, id, pub) VALUES (?, ?, ?)",
                    (user_id, otpk["id"], otpk["pub"]),
                )
        return self.count_otpks(user_id)

    def count_otpks(self, user_id: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM otpks WHERE user_id = ?", (user_id,)
            ).fetchone()
        return int(row["n"])

    def take_bundle(self, user_id: str) -> dict[str, Any] | None:
        """Devuelve el bundle público y consume una OTPK de forma atómica."""
        with self._lock, self._conn:
            row = self._conn.execute(
                """SELECT user_id, identity_dh, identity_sign,
                          spk_id, spk_pub, spk_sig
                   FROM users WHERE user_id = ?""",
                (user_id,),
            ).fetchone()
            if not row:
                return None
            otpk = self._conn.execute(
                "SELECT id, pub FROM otpks WHERE user_id = ? ORDER BY id LIMIT 1",
                (user_id,),
            ).fetchone()
            if otpk:
                self._conn.execute(
                    "DELETE FROM otpks WHERE user_id = ? AND id = ?",
                    (user_id, otpk["id"]),
                )
            remaining = self._conn.execute(
                "SELECT COUNT(*) AS n FROM otpks WHERE user_id = ?", (user_id,)
            ).fetchone()["n"]

        return {
            "user_id": row["user_id"],
            "identity_dh": row["identity_dh"],
            "identity_sign": row["identity_sign"],
            "spk_id": row["spk_id"],
            "spk_pub": row["spk_pub"],
            "spk_sig": row["spk_sig"],
            "otpk": {"id": otpk["id"], "pub": otpk["pub"]} if otpk else None,
            "otpk_remaining": int(remaining),
        }

    # --- bóveda sincronizada ------------------------------------------------

    def get_vault(self, user_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT version, blob, updated_at FROM vaults WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "version": int(row["version"]),
            "blob": row["blob"],
            "updated_at": float(row["updated_at"]),
        }

    def put_vault(self, user_id: str, expected: int, blob: str) -> int | None:
        """Guarda la bóveda si la versión esperada coincide. Devuelve la nueva."""
        ts = time.time()
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT version FROM vaults WHERE user_id = ?", (user_id,)
            ).fetchone()
            current = int(row["version"]) if row else 0
            if expected != current:
                return None
            version = current + 1
            self._conn.execute(
                """INSERT INTO vaults (user_id, version, blob, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET
                     version = excluded.version,
                     blob = excluded.blob,
                     updated_at = excluded.updated_at""",
                (user_id, version, blob, ts),
            )
        return version

    # --- mensajes -----------------------------------------------------------

    def store_message(
        self, sender: str, recipient: str, envelope: dict[str, Any]
    ) -> tuple[int, float]:
        ts = time.time()
        payload = json.dumps(envelope, separators=(",", ":"))
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO messages (sender, recipient, envelope, ts) VALUES (?, ?, ?, ?)",
                (sender, recipient, payload, ts),
            )
            msg_id = int(cur.lastrowid)
            self._conn.executemany(
                "INSERT OR IGNORE INTO peers (user_id, peer_id, created_at) VALUES (?, ?, ?)",
                ((sender, recipient, ts), (recipient, sender, ts)),
            )
        return msg_id, ts

    def peers_of(self, user_id: str) -> set[str]:
        """IDs con los que el usuario ya intercambió al menos un mensaje."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT peer_id FROM peers WHERE user_id = ?", (user_id,)
            ).fetchall()
        return {row["peer_id"] for row in rows}

    def pending_messages(self, user_id: str, limit: int = 500) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """SELECT id, sender, envelope, ts FROM messages
                   WHERE recipient = ? AND delivered = 0
                   ORDER BY id LIMIT ?""",
                (user_id, limit),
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
        """Elimina los sobres ya entregados: el servidor no archiva mensajes."""
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._conn:
            self._conn.execute(
                f"DELETE FROM messages WHERE id IN ({placeholders})", ids
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
