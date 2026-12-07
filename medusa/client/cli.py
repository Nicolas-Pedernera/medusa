"""Punto de entrada del cliente instalable."""
from __future__ import annotations

import sys


def main() -> None:
    from .ui import AppController

    controller = AppController()
    sys.exit(controller.start())


if __name__ == "__main__":
    main()
