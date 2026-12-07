#!/usr/bin/env python3
"""Arranca el servidor Medusa."""
from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.environ.get("MEDUSA_HOST", "127.0.0.1")
    port = int(os.environ.get("MEDUSA_PORT", "8000"))
    uvicorn.run(
        "medusa.server.app:app",
        host=host,
        port=port,
        log_level="info",
        server_header=False,
        proxy_headers=True,
        access_log=os.environ.get("MEDUSA_ACCESS_LOG") == "1",
    )


if __name__ == "__main__":
    main()
