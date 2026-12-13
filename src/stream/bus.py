"""Transport between the virtual insole and the detector.

`open_bus` starts an embedded amqtt broker and connects paho-mqtt clients to
it; if the broker or the connection fails it falls back to an in-process
queue with the same interface, so the demo always runs.
"""

import asyncio
import logging
import queue
import threading
from typing import Callable

import paho.mqtt.client as mqtt

TOPIC = "parkinsonstep/insole/imu"
_TIMEOUT_S = 5.0

log = logging.getLogger(__name__)

PacketHandler = Callable[[bytes], None]


class QueueBus:
    """In-process fallback: a queue drained by one delivery thread."""

    kind = "queue"

    def __init__(self):
        self._queue: queue.Queue[bytes | None] = queue.Queue()
        self._thread: threading.Thread | None = None

    def subscribe(self, handler: PacketHandler) -> None:
        def deliver():
            while (payload := self._queue.get()) is not None:
                handler(payload)

        self._thread = threading.Thread(target=deliver, name="queue-bus", daemon=True)
        self._thread.start()

    def publish(self, payload: bytes, *, reliable: bool = False) -> None:
        self._queue.put(payload)  # nothing is lost in-process

    def close(self) -> None:
        """Deliver what is already queued, then stop."""
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join(_TIMEOUT_S)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class _EmbeddedBroker:
    """amqtt broker running on its own event loop thread."""

    def __init__(self, host: str, port: int):
        from amqtt.broker import Broker  # imported lazily: only needed when MQTT is used

        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="amqtt-broker", daemon=True)
        self._thread.start()
        config = {
            "listeners": {"default": {"type": "tcp", "bind": f"{host}:{port}"}},
            "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}},
        }

        async def start():
            broker = Broker(config)  # built on its own loop, which amqtt expects
            await broker.start()
            return broker

        try:
            self._broker = asyncio.run_coroutine_threadsafe(start(), self._loop).result(_TIMEOUT_S)
        except BaseException:
            self._stop_loop()
            raise

    def close(self) -> None:
        try:
            asyncio.run_coroutine_threadsafe(self._broker.shutdown(), self._loop).result(_TIMEOUT_S)
        except Exception:  # shutting down anyway; nothing useful to do with the error
            log.debug("amqtt shutdown failed", exc_info=True)
        self._stop_loop()

    def _stop_loop(self) -> None:
        async def cancel_leftovers():
            leftovers = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            for task in leftovers:
                task.cancel()
            await asyncio.gather(*leftovers, return_exceptions=True)

        try:
            asyncio.run_coroutine_threadsafe(cancel_leftovers(), self._loop).result(_TIMEOUT_S)
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(_TIMEOUT_S)
            self._loop.close()


def _connected_client(host: str, port: int, name: str) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name)
    connected = threading.Event()
    client.on_connect = lambda c, u, flags, reason, props: reason.is_failure or connected.set()
    client.connect(host, port)
    client.loop_start()
    if not connected.wait(_TIMEOUT_S):
        client.disconnect()
        client.loop_stop()
        raise ConnectionError(f"MQTT broker at {host}:{port} did not accept {name}")
    return client


class MqttBus:
    """Publisher and subscriber clients on one topic.

    IMU packets go at QoS 0 (a late packet is no use; the detector restarts its
    window at a gap); `reliable` messages such as the end-of-stream marker at QoS 1.
    """

    kind = "mqtt"

    def __init__(self, host: str, port: int, *, embedded_broker: bool):
        self._broker = _EmbeddedBroker(host, port) if embedded_broker else None
        self._clients: list[mqtt.Client] = []
        try:
            self._publisher = self._add_client(host, port, "insole")
            self._subscriber = self._add_client(host, port, "detector")
        except BaseException:
            self.close()
            raise

    def _add_client(self, host: str, port: int, name: str) -> mqtt.Client:
        client = _connected_client(host, port, name)
        self._clients.append(client)
        return client

    def subscribe(self, handler: PacketHandler) -> None:
        subscribed = threading.Event()
        self._subscriber.on_subscribe = lambda *args: subscribed.set()
        self._subscriber.on_message = lambda client, userdata, message: handler(message.payload)
        self._subscriber.subscribe(TOPIC, qos=1)
        if not subscribed.wait(_TIMEOUT_S):
            raise ConnectionError("MQTT subscription was not acknowledged")

    def publish(self, payload: bytes, *, reliable: bool = False) -> None:
        self._publisher.publish(TOPIC, payload, qos=1 if reliable else 0)

    def close(self) -> None:
        for client in self._clients:
            client.disconnect()
            client.loop_stop()
        self._clients.clear()
        if self._broker is not None:
            self._broker.close()
            self._broker = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def open_bus(*, host: str = "127.0.0.1", port: int = 1883, embedded_broker: bool = True,
             force_queue: bool = False) -> MqttBus | QueueBus:
    """MQTT if a broker can be started (or reached, with `embedded_broker=False`), else an in-process queue."""
    if force_queue:
        return QueueBus()
    try:
        return MqttBus(host, port, embedded_broker=embedded_broker)
    except Exception as error:
        log.warning("MQTT unavailable (%s: %s); falling back to an in-process queue",
                    type(error).__name__, error)
        return QueueBus()
