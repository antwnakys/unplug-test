import socket

import pytest

from conftest import NetworkAccessInTests


def test_guard_blocks_connections():
    with pytest.raises(NetworkAccessInTests):
        socket.create_connection(("192.0.2.1", 80), timeout=0.1)
