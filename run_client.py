#!/usr/bin/env python3
"""Arranca el cliente de escritorio Medusa."""
from __future__ import annotations

import sys


def _console_guard() -> None:
    """En builds sin consola (Windows/macOS) stdout y stderr pueden ser None."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    import os

    devnull = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = devnull
    if sys.stderr is None:
        sys.stderr = devnull


def main() -> None:
    _console_guard()
    from medusa.client.ui import AppController

    controller = AppController()
    sys.exit(controller.start())


if __name__ == "__main__":
    main()
