"""Tests del núcleo criptográfico (sin red; se pueden correr con pytest)."""
from __future__ import annotations

import copy

from securemsg.crypto import (
    IdentityKeys,
    InvalidPreKeySignature,
    OneTimePreKey,
    PreKeyBundle,
    SignedPreKey,
    decrypt_existing,
    decrypt_first,
    encrypt_first,
    encrypt_next,
)
from securemsg.crypto.ratchet import DoubleRatchet
from securemsg.crypto.utils import fingerprint


def _bundle(user_id: str, identity: IdentityKeys, spk: SignedPreKey, otpk=None) -> PreKeyBundle:
    return PreKeyBundle(
        user_id=user_id,
        identity_dh_pub=identity.dh_pub,
        identity_sign_pub=identity.sign_pub,
        spk_id=spk.id,
        spk_pub=spk.pub,
        spk_sig=spk.sig,
        otpk_id=otpk.id if otpk else None,
        otpk_pub=otpk.pub if otpk else None,
    )


def _setup():
    alice = IdentityKeys.generate()
    bob = IdentityKeys.generate()
    bob_spk = SignedPreKey.generate(bob, 1)
    bob_otpk = OneTimePreKey.generate(1)
    bundle = _bundle("bob", bob, bob_spk, bob_otpk)
    return alice, bob, bob_spk, bob_otpk, bundle


def test_x3dh_and_first_message():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()

    envelope, alice_ratchet = encrypt_first("alice", "bob", alice, bundle, "hola bob")
    text, bob_ratchet, peer_identity = decrypt_first(
        envelope, bob, bob_spk, bob_otpk
    )

    assert text == "hola bob"
    assert peer_identity == (alice.dh_pub, alice.sign_pub)

    # Bob responde y Alice descifra (incluye salto de ratchet DH).
    reply = encrypt_next("bob", "alice", bob_ratchet, "hola alice")
    assert decrypt_existing(reply, alice_ratchet) == "hola alice"

    # Varios ida y vuelta.
    for i in range(5):
        msg = encrypt_next("alice", "bob", alice_ratchet, f"a{i}")
        assert decrypt_existing(msg, bob_ratchet) == f"a{i}"
        msg = encrypt_next("bob", "alice", bob_ratchet, f"b{i}")
        assert decrypt_existing(msg, alice_ratchet) == f"b{i}"


def test_out_of_order_delivery():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()
    first, alice_ratchet = encrypt_first("alice", "bob", alice, bundle, "inicio")
    _, bob_ratchet, _ = decrypt_first(first, bob, bob_spk, bob_otpk)

    # Alice envía 0..2; Bob recibe 2, 0, 1.
    msgs = [encrypt_next("alice", "bob", alice_ratchet, f"m{i}") for i in range(3)]
    assert decrypt_existing(msgs[2], bob_ratchet) == "m2"
    assert decrypt_existing(msgs[0], bob_ratchet) == "m0"
    assert decrypt_existing(msgs[1], bob_ratchet) == "m1"


def test_tampered_ciphertext_is_rejected():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()
    envelope, _ = encrypt_first("alice", "bob", alice, bundle, "secreto")
    tampered = copy.deepcopy(envelope)
    raw = bytearray(__import__("base64").b64decode(tampered["ciphertext"]))
    raw[0] ^= 0x01
    tampered["ciphertext"] = __import__("base64").b64encode(bytes(raw)).decode()

    try:
        decrypt_first(tampered, bob, bob_spk, bob_otpk)
    except Exception:
        return
    raise AssertionError("se aceptó un ciphertext manipulado")


def test_tampered_ttl_is_rejected():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()
    first, alice_ratchet = encrypt_first(
        "alice", "bob", alice, bundle, "inicio", ttl=30
    )
    _, bob_ratchet, _ = decrypt_first(first, bob, bob_spk, bob_otpk)

    envelope = encrypt_next("alice", "bob", alice_ratchet, "efímero", ttl=30)
    tampered = copy.deepcopy(envelope)
    tampered["ttl"] = 3600

    try:
        decrypt_existing(tampered, bob_ratchet)
    except Exception:
        return
    raise AssertionError("se aceptó un TTL manipulado")


def test_tampered_signed_prekey_is_rejected():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()
    bad = copy.deepcopy(bundle)
    bad.spk_pub = OneTimePreKey.generate(99).pub
    try:
        encrypt_first("alice", "bob", alice, bad, "x")
    except InvalidPreKeySignature:
        return
    raise AssertionError("se aceptó una SPK con firma inválida")


def test_ratchet_serialization_roundtrip():
    alice, bob, bob_spk, bob_otpk, bundle = _setup()
    envelope, alice_ratchet = encrypt_first("alice", "bob", alice, bundle, "hola")
    _, bob_ratchet, _ = decrypt_first(envelope, bob, bob_spk, bob_otpk)

    msg = encrypt_next("bob", "alice", bob_ratchet, "respuesta")
    blob = bob_ratchet.to_dict()
    restored = DoubleRatchet.from_dict(blob)

    assert decrypt_existing(msg, alice_ratchet) == "respuesta"
    nxt = encrypt_next("bob", "alice", restored, "desde copia")
    assert decrypt_existing(nxt, alice_ratchet) == "desde copia"


def test_fingerprint_is_stable():
    alice = IdentityKeys.generate()
    assert fingerprint(alice.dh_pub, alice.sign_pub) == fingerprint(
        alice.dh_pub, alice.sign_pub
    )
    other = IdentityKeys.generate()
    assert fingerprint(alice.dh_pub, alice.sign_pub) != fingerprint(
        other.dh_pub, other.sign_pub
    )


if __name__ == "__main__":
    tests = [value for key, value in sorted(globals().items()) if key.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests pasaron.")
