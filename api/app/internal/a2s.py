"""
Steam's server query (A2S_INFO), which most games on Steam answer, to read
player counts. https://developer.valvesoftware.com/wiki/Server_queries
"""
import socket
import struct

_INFO = b"\xff\xff\xff\xffTSource Engine Query\x00"


def _text(data: bytes, offset: int) -> tuple[str, int]:
    end = data.index(b"\x00", offset)
    return data[offset:end].decode("utf-8", "replace"), end + 1


def query(host: str, port: int, timeout: float = 1.5) -> dict:
    """Returns {'online': int, 'max': int, 'version': str, 'name': str, 'map': str}. Raises on failure."""
    # Look the name up first: a connected socket only accepts answers from that address.
    family, _, _, _, address = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)[0]
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.connect(address)
        sock.send(_INFO)
        data = sock.recv(4096)
        if data[:5] == b"\xff\xff\xff\xffA":  # asks to repeat the question with this challenge
            sock.send(_INFO + data[5:9])
            data = sock.recv(4096)

    if data[:5] == b"\xff\xff\xff\xffm":  # GoldSrc servers' older format
        _, offset = _text(data, 5)
        name, offset = _text(data, offset)
        level, offset = _text(data, offset)
        _, offset = _text(data, offset)
        _, offset = _text(data, offset)
        return {"online": data[offset], "max": data[offset + 1], "version": None, "name": name, "map": level}
    if data[:5] != b"\xff\xff\xff\xffI":
        raise ValueError("Unexpected answer")
    name, offset = _text(data, 6)
    level, offset = _text(data, offset)
    _, offset = _text(data, offset)
    _, offset = _text(data, offset)
    # app id (2), players, max players, bots, server type, system, password, VAC
    _, online, most, *_ = struct.unpack_from("<HBBBBBBB", data, offset)
    version, _ = _text(data, offset + 9)
    return {"online": online, "max": most, "version": version, "name": name, "map": level}
