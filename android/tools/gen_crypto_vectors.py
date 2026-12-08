#!/usr/bin/env python3
"""Genera vectores de prueba para verificar la interoperabilidad Kotlin <-> Python.

Usa el cliente de escritorio (Python) para crear una conversación completa y
escribe las claves, sobres y estados de ratchet en
``app/src/test/resources/crypto_vectors.json``. El test de Kotlin descifra esos
sobres y produce una respuesta que ``verify_kotlin_envelope.py`` vuelve a
descifrar con Python.

Uso:
    python3 android/tools/gen_crypto_vectors.py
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
    PreKeyBundle,
    SignedPreKey,
)
from medusa.crypto.session import (  # noqa: E402
    _ad_bytes,
    decrypt_existing,
    decrypt_first,
    encrypt_first,
    encrypt_next,
)

OUT = Path(__file__).resolve().parents[1] / "app/src/test/resources/crypto_vectors.json"
ALICE = "1111111111"
BOB = "2222222222"


def main() -> None:
    alice = IdentityKeys.generate()
    bob = IdentityKeys.generate()
    bob_spk = SignedPreKey.generate(bob, 1)
    bob_otpk = OneTimePreKey.generate(7)

    bundle = PreKeyBundle(
        user_id=BOB,
        identity_dh_pub=bob.dh_pub,
        identity_sign_pub=bob.sign_pub,
        spk_id=bob_spk.id,
        spk_pub=bob_spk.pub,
        spk_sig=bob_spk.sig,
        otpk_id=bob_otpk.id,
        otpk_pub=bob_otpk.pub,
    )

    envelope1, alice_ratchet = encrypt_first(
        ALICE, BOB, alice, bundle, "primer mensaje", ttl=60
    )
    envelope2 = encrypt_next(ALICE, BOB, alice_ratchet, "segundo mensaje")
    envelope3 = encrypt_next(ALICE, BOB, alice_ratchet, "tercero")

    plaintext1, bob_ratchet, _ = decrypt_first(envelope1, bob, bob_spk, bob_otpk)
    plaintext2 = decrypt_existing(envelope2, bob_ratchet)
    plaintext3 = decrypt_existing(envelope3, bob_ratchet)
    assert (plaintext1, plaintext2, plaintext3) == (
        "primer mensaje",
        "segundo mensaje",
        "tercero",
    )

    envelopes = [envelope1, envelope2, envelope3]
    ads = [
        _ad_bytes(
            env["sender"],
            env["recipient"],
            env["header"],
            env.get("x3dh"),
            env.get("ttl"),
        )
        for env in envelopes
    ]

    vectors = {
        "alice_id": ALICE,
        "bob_id": BOB,
        "alice_identity": alice.to_dict(),
        "bob_identity": bob.to_dict(),
        "bob_signed_prekey": bob_spk.to_dict(),
        "bob_otpk": bob_otpk.to_dict(),
        "envelopes": envelopes,
        "plaintexts": [plaintext1, plaintext2, plaintext3],
        "ad_hex": [ad.hex() for ad in ads],
        "alice_ratchet_after": alice_ratchet.to_dict(),
        "bob_ratchet_after": bob_ratchet.to_dict(),
        "kotlin_message": "respuesta desde Kotlin",
        "kotlin_ttl": 30,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(vectors, indent=2), "utf-8")
    print(f"vectores escritos en {OUT}")


if __name__ == "__main__":
    main()
