"""mDNS packet parsing, including packets crafted to attack the parser."""

import struct

import pytest

from unplug_test.discovery import (DnsParseError, TYPE_A, TYPE_PTR, TYPE_SRV, build_mdns_query,
                                   encode_name, names_from_records, parse_records, read_name)


def record(name: bytes, rtype: int, rdata: bytes) -> bytes:
    return name + struct.pack("!HHIH", rtype, 1, 120, len(rdata)) + rdata


def response(*records: bytes) -> bytes:
    return struct.pack("!HHHHHH", 0, 0x8400, 0, len(records), 0, 0) + b"".join(records)


def cast_response() -> bytes:
    instance = encode_name("Living Room TV._googlecast._tcp.local")
    host = encode_name("tv-1234.local")
    srv = struct.pack("!HHH", 0, 0, 8009) + host
    return response(
        record(encode_name("_googlecast._tcp.local"), TYPE_PTR, instance),
        record(instance, TYPE_SRV, srv),
        record(host, TYPE_A, bytes([192, 168, 1, 50])),
    )


def test_query_is_well_formed():
    packet = build_mdns_query(["_hap._tcp.local"])
    assert struct.unpack("!HHHHHH", packet[:12]) == (0, 0, 1, 0, 0, 0)
    name, offset = read_name(packet, 12)
    assert name == "_hap._tcp.local"
    assert struct.unpack("!HH", packet[offset:offset + 4]) == (TYPE_PTR, 0x8001)


def test_parses_instance_name_and_address():
    records = parse_records(cast_response())
    assert ("tv-1234.local", TYPE_A, "192.168.1.50") in records
    assert names_from_records(records, "192.168.1.50") == {"192.168.1.50": "Living Room TV"}


def test_host_name_used_when_no_instance():
    host = encode_name("Kitchen-Plug.local")
    records = parse_records(response(record(host, TYPE_A, bytes([192, 168, 1, 60]))))
    assert names_from_records(records, "192.168.1.60") == {"192.168.1.60": "Kitchen-Plug"}


def test_compression_pointers_work():
    # name at offset 12: "a.local"; second record name = pointer to offset 12
    first = record(encode_name("a.local"), TYPE_A, bytes([10, 0, 0, 1]))
    second = record(b"\xc0\x0c", TYPE_A, bytes([10, 0, 0, 2]))
    records = parse_records(response(first, second))
    assert [r[0] for r in records] == ["a.local", "a.local"]


@pytest.mark.parametrize("packet", [
    b"",  # empty
    b"\x00" * 5,  # shorter than a header
    struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0) + b"\xc0\x0c",  # pointer to itself: a loop
    struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0) + b"\x3f" + b"a" * 10,  # label past the end
    struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0) + b"\x00" + struct.pack("!HHIH", 1, 1, 1, 500),
    struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0) + b"\x50abc",  # illegal label length
    struct.pack("!HHHHHH", 0, 0, 0, 65535, 0, 0),  # claims 65535 records, has none
])
def test_hostile_packets_raise_clean_errors(packet):
    with pytest.raises(DnsParseError):
        parse_records(packet)


def test_pointer_ping_pong_is_stopped():
    # Two pointers pointing at each other forever.
    header = struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0)
    packet = header + b"\xc0\x0e" + b"\xc0\x0c"
    with pytest.raises(DnsParseError, match="loop"):
        parse_records(packet)


def test_very_long_names_are_refused():
    labels = b"".join(b"\x3f" + b"a" * 63 for _ in range(5)) + b"\x00"
    packet = struct.pack("!HHHHHH", 0, 0, 0, 1, 0, 0) + labels
    with pytest.raises(DnsParseError, match="too long"):
        parse_records(packet)


def test_hostile_name_bytes_are_decoded_safely():
    label = b"<b>evil\xff\xfe"  # HTML-like text plus invalid UTF-8 bytes
    host = bytes([len(label)]) + label + b"\x05local\x00"
    records = parse_records(response(record(host, TYPE_A, bytes([10, 0, 0, 3]))))
    name = names_from_records(records, "10.0.0.3")["10.0.0.3"]
    assert "<b>" in name  # kept as plain text here; escaped later when shown in HTML
