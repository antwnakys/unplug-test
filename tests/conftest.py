"""Shared test setup.

The `no_network` fixture runs automatically for EVERY test (autouse=True).
It replaces the functions Python uses to open network connections with one
that fails loudly. So if any code under test tries to touch a real network,
the test fails instead of quietly scanning someone's home.
"""

import socket

import pytest


class NetworkAccessInTests(RuntimeError):
    pass


def _refuse(*args, **kwargs):
    raise NetworkAccessInTests("Tests must never touch a real network.")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", _refuse)
    monkeypatch.setattr(socket.socket, "sendto", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
