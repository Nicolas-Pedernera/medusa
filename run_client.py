#!/usr/bin/env python3
"""Arranca el cliente de escritorio SecureMsg."""
from __future__ import annotations

import sys


def main() -> None:
    from securemsg.client.ui import AppController

    controller = AppController()
    sys.exit(controller.start())


if __name__ == "__main__":
    main()
