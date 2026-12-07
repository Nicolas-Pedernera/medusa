"""Descubrimiento en la red local (sin internet)."""
from __future__ import annotations

import socket

from medusa.client import lan


def _free_udp_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
    finally:
        sock.close()


def test_encode_decode():
    assert lan.decode(lan.encode(8000)) == 8000


def test_decode_rechaza_paquetes_invalidos():
    assert lan.decode(b"no es json") is None
    assert lan.decode(b'{"app": "otra", "port": 8000}') is None
    assert lan.decode(b'{"app": "medusa-lan-v1", "port": 0}') is None
    assert lan.decode(b'{"app": "medusa-lan-v1", "port": "8000"}') is None


def test_discover_sin_anuncios_devuelve_vacio():
    assert lan.discover(timeout=0.2, port=_free_udp_port()) == ""


def test_discover_encuentra_el_anuncio():
    lan.announce(8000, interval=0.05, address="127.0.0.1")
    assert lan.discover(timeout=2.0) == "http://127.0.0.1:8000"
