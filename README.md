# SecureMsg

Mensajería de escritorio con **cifrado extremo a extremo (E2EE)** real, inspirada en los
protocolos de Signal. El servidor solo reenvía mensajes cifrados: nunca ve el texto plano
ni las claves privadas.

> Proyecto privado en desarrollo. Uso legítimo: privacidad y comunicación segura.

## Arquitectura

```
┌──────────────────┐        ciphertext        ┌──────────────────┐
│  Cliente A       │ ───────────────────────► │    Servidor      │
│  (PySide6)       │                          │  (FastAPI + WS)   │
│  X3DH + Ratchet  │ ◄─────────────────────── │  relay + bundles  │
└──────────────────┘                          └──────────────────┘
                                                        ▲
                                                        │ ciphertext
                                                        ▼
                                              ┌──────────────────┐
                                              │  Cliente B       │
                                              │  (PySide6)       │
                                              └──────────────────┘
```

- **Cifrado**: X3DH (Extended Triple Diffie-Hellman) + Double Ratchet.
- **Primitivas**: X25519 (DH), Ed25519 (firmas), HKDF-SHA256, HMAC-SHA256, AES-256-GCM.
- **Servidor**: reparte bundles de claves públicas y enruta ciphertext (cola offline incluida).
- **Vault local**: claves privadas y sesiones cifradas con la contraseña (scrypt + AES-GCM).

## Estado

En desarrollo.

## Cómo ejecutar (próximamente)

```bash
python3 -m pip install -r requirements.txt
python3 run_server.py     # servidor en http://127.0.0.1:8000
python3 run_client.py     # cliente de escritorio
```
