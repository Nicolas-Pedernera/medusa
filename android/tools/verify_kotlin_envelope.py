#!/usr/bin/env python3
"""Descifra con Python el sobre que generó el test de Kotlin.

Se ejecuta después de ``./gradlew :app:testDebugUnitTest``:
    python3 android/tools/verify_kotlin_envelope.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from medusa.crypto.identity import (  # noqa: E402
    IdentityKeys,
    OneTimePreKey,
    SignedPreKey,
)
from medusa.crypto.ratchet import DoubleRatchet  # noqa: E402
from medusa.crypto.session import decrypt_existing, decrypt_first  # noqa: E402

VECTORS = Path(__file__).resolve().parents[1] / "app/src/test/resources/crypto_vectors.json"
KOTLIN_ENVELOPE = Path(__file__).resolve().parents[1] / "app/build/crosscheck/kotlin_envelope.json"


def main() -> None:
    vectors = json.loads(VECTORS.read_text("utf-8"))
    produced = json.loads(KOTLIN_ENVELOPE.read_text("utf-8"))

    bob_identity = IdentityKeys.from_dict(vectors["bob_identity"])
    bob_spk = SignedPreKey.from_dict(vectors["bob_signed_prekey"])
    bob_otpk = OneTimePreKey.from_dict(vectors["bob_otpk"])

    first = vectors["envelopes"][0]
    _plaintext, bob_ratchet, _ = decrypt_first(first, bob_identity, bob_spk, bob_otpk)
    for envelope in vectors["envelopes"][1:]:
        decrypt_existing(envelope, bob_ratchet)

    text = decrypt_existing(produced, bob_ratchet)
    expected = vectors["kotlin_message"]
    assert text == expected, f"esperado {expected!r}, recibido {text!r}"
    print(f"OK: Python descifró el sobre de Kotlin: {text!r}")


if __name__ == "__main__":
    main()
