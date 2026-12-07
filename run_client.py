#!/usr/bin/env python3
"""Arranca el cliente de escritorio Medusa."""
from __future__ import annotations

import sys


def main() -> None:
    from medusa.client.ui import AppController

    controller = AppController()
    sys.exit(controller.start())


if __name__ == "__main__":
    main()
