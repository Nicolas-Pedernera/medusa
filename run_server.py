#!/usr/bin/env python3
"""Arranca el servidor SecureMsg."""
from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.environ.get("SECUREMSG_HOST", "127.0.0.1")
    port = int(os.environ.get("SECUREMSG_PORT", "8000"))
    uvicorn.run("securemsg.server.app:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
