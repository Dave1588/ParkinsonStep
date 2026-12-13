"""The bus between the virtual insole and the detector.

MQTT with an embedded pure-Python broker when possible; an in-process queue
when the broker cannot start. Either way the subscriber gets every packet,
in order, on its own thread.
"""

import socket
import threading

import pytest

from src.stream.bus import open_bus


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def collect(bus, n):
    received, done = [], threading.Event()

    def on_packet(payload: bytes):
        received.append(payload)
        if len(received) == n:
            done.set()

    bus.subscribe(on_packet)
    return received, done


def send_and_receive(bus, n=200):
    received, done = collect(bus, n)
    sent = [f"packet {i}".encode() for i in range(n)]
    for payload in sent:
        bus.publish(payload)
    assert done.wait(10), f"only {len(received)} of {n} packets arrived over {bus.kind}"
    return sent, received


def test_packets_travel_in_order_over_mqtt():
    with open_bus(port=free_port()) as bus:
        assert bus.kind == "mqtt"
        sent, received = send_and_receive(bus)
    assert received == sent


def test_falls_back_to_an_in_process_queue_when_the_broker_port_is_taken():
    with socket.socket() as squatter:
        squatter.bind(("127.0.0.1", 0))
        squatter.listen()
        with open_bus(port=squatter.getsockname()[1]) as bus:
            assert bus.kind == "queue"
            sent, received = send_and_receive(bus)
    assert received == sent


def test_falls_back_when_an_external_broker_is_unreachable():
    with open_bus(port=free_port(), embedded_broker=False) as bus:
        assert bus.kind == "queue"
        sent, received = send_and_receive(bus, n=5)
    assert received == sent


@pytest.mark.parametrize("embedded_broker", [True, False])
def test_queue_can_be_forced(embedded_broker):
    with open_bus(port=free_port(), embedded_broker=embedded_broker, force_queue=True) as bus:
        assert bus.kind == "queue"
