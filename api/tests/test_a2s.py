"""Steam server queries against a fake server speaking the real protocol."""
import socket
import struct
import threading

import pytest

from app.internal import a2s

INFO = (b"\xff\xff\xff\xffI\x11" + b"My Server\x00de_dust2\x00cstrike\x00Counter-Strike\x00" + struct.pack("<H", 240)
        + bytes([5, 24, 0]) + b"dl\x00\x01" + b"1.0.0.71\x00" + b"\x80\x87\x69")
OLD_INFO = b"\xff\xff\xff\xffm1.2.3.4:27015\x00Old Server\x00crossfire\x00valve\x00Half-Life\x00" + bytes([2, 16, 47]) + b"dl"


@pytest.fixture
def serve():
    sockets = []

    def serve(*answers):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        sockets.append(sock)
        asked = []

        def run():
            for answer in answers:
                question, sender = sock.recvfrom(1024)
                asked.append(question)
                sock.sendto(answer, sender)
        threading.Thread(target=run, daemon=True).start()
        return sock.getsockname()[1], asked
    yield serve
    for sock in sockets:
        sock.close()


def test_reads_the_players(serve):
    port, _ = serve(INFO)
    assert a2s.query("127.0.0.1", port) == {
        "online": 5, "max": 24, "version": "1.0.0.71", "name": "My Server", "map": "de_dust2"}


def test_repeats_the_question_with_the_challenge(serve):
    port, asked = serve(b"\xff\xff\xff\xffA\x01\x02\x03\x04", INFO)
    assert a2s.query("127.0.0.1", port)["online"] == 5
    assert asked[1] == asked[0] + b"\x01\x02\x03\x04"


def test_goldsrc(serve):
    port, _ = serve(OLD_INFO)
    assert a2s.query("127.0.0.1", port) == {"online": 2, "max": 16, "version": None, "name": "Old Server", "map": "crossfire"}


@pytest.mark.parametrize("answer", [b"hello", b"\xff\xff\xff\xffI\x11cut off", b""])
def test_nonsense(serve, answer):
    port, _ = serve(answer)
    with pytest.raises((ValueError, struct.error, IndexError)):
        a2s.query("127.0.0.1", port)


def test_no_answer():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        with pytest.raises(OSError):
            a2s.query("127.0.0.1", sock.getsockname()[1], timeout=0.2)
