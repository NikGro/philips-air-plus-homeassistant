"""One AWS shadow connection, with no automatic reuse of signed WSS URLs."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import logging
import re
import secrets
import ssl

import paho.mqtt.client as mqtt

from .airmatters import AirCloudError, CloudConnection
from .airmatters_model import WATER_TARGET_HUMIDITY
from .redact import clean_mapping

_LOGGER = logging.getLogger(__name__)


def create_ssl_context() -> ssl.SSLContext:
    """Default client context. Loads the CA store (blocking): call it from an executor."""
    return ssl.create_default_context()


class AirCloudMQTT:
    def __init__(self, connection: CloudConnection, on_state: Callable[[dict], None],
                 on_disconnect: Callable[[], None], *, ssl_context: ssl.SSLContext | None = None,
                 client_factory=mqtt.Client, extra_modes: tuple = (),
                 log_payloads: bool = False):
        self._extra_modes = tuple(extra_modes)  # model-specific mode values, see airmatters_model
        self._connection = connection
        self._log_payloads = log_payloads
        self._on_state = on_state
        self._on_disconnect = on_disconnect
        self._loop = asyncio.get_running_loop()
        self._closed = False
        self.connected = False
        self._reported: dict = {}
        self._version = -1
        self._pending: dict[str, tuple[str, asyncio.Future]] = {}
        self._ready = self._loop.create_future()
        self._client = client_factory(mqtt.CallbackAPIVersion.VERSION2,
            client_id=connection.client_id, transport="websockets", reconnect_on_failure=False)
        self._client.connect_timeout = 12
        if ssl_context is not None:
            self._client.tls_set_context(ssl_context)
        else:  # loads the CA store on the calling thread
            self._client.tls_set()
        self._client.ws_set_options(path=connection.path)
        self._client.on_connect = self._connected_callback
        self._client.on_subscribe = self._subscribed_callback
        self._client.on_disconnect = self._disconnected_callback
        self._client.on_message = self._message_callback
        self._prefix = f"$aws/things/{connection.device_id}/shadow"
        self._subscribe_id: int | None = None

    def _dispatch(self, callback, *args):
        if not self._closed and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(callback, *args)
            except RuntimeError:
                # HA may finish stopping between is_closed and scheduling.
                pass

    def _connected_callback(self, client, _userdata, _flags, reason, _properties):
        if reason.is_failure:
            self._dispatch(self._fail, "MQTT authentication rejected")
            return
        topics = [(self._prefix + suffix, 1) for suffix in
                  ("/get/accepted", "/get/rejected", "/update/documents",
                   "/update/accepted", "/update/rejected")]
        rc, self._subscribe_id = client.subscribe(topics)
        if rc != mqtt.MQTT_ERR_SUCCESS:
            self._dispatch(self._fail, "Shadow subscription failed")

    def _subscribed_callback(self, _client, _userdata, mid, reasons, _properties):
        if mid != self._subscribe_id:
            return
        if any(reason.is_failure for reason in reasons):
            self._dispatch(self._fail, "Shadow subscription rejected")
        else:
            self._dispatch(self._set_ready)

    def _set_ready(self):
        if self._closed:
            return
        self.connected = True
        if not self._ready.done():
            self._ready.set_result(None)

    def _disconnected_callback(self, _client, _userdata, _flags, _reason, _properties):
        self._dispatch(self._handle_disconnect)

    def _handle_disconnect(self):
        self.connected = False
        self._fail("Cloud MQTT connection lost")
        if not self._closed:
            self._on_disconnect()

    def _fail(self, message: str):
        if not self._ready.done():
            self._ready.set_exception(AirCloudError(message))
        for _, future in self._pending.values():
            if not future.done():
                future.set_exception(AirCloudError(message))

    def _message_callback(self, _client, _userdata, message):
        if len(message.payload) > 262144:
            return
        try:
            payload = json.loads(message.payload)
        except (ValueError, UnicodeError):
            return
        if isinstance(payload, dict):
            self._dispatch(self._handle_message, message.topic, payload)

    def _handle_message(self, topic: str, payload: dict):
        if self._closed:
            return
        prefix = self._prefix
        if topic not in {prefix + suffix for suffix in
                        ("/get/accepted", "/get/rejected", "/update/documents",
                         "/update/accepted", "/update/rejected")}:
            return
        if self._log_payloads and _LOGGER.isEnabledFor(logging.DEBUG):
            # Topic suffix only, so the device ID in the topic is not logged.
            _LOGGER.debug("Air+ shadow message on %s: %s", topic[len(prefix):],
                          json.dumps(clean_mapping(payload), sort_keys=True, default=str)[:20000])
        token = payload.get("clientToken")
        pending = self._pending.get(token) if isinstance(token, str) else None
        if pending and topic == prefix + "/" + pending[0] + "/rejected":
            if not pending[1].done():
                pending[1].set_exception(AirCloudError("Shadow request rejected"))
            return
        if topic.endswith("/rejected"):
            return
        document = payload.get("current") if topic.endswith("/documents") else payload
        if not isinstance(document, dict):
            return
        state = document.get("state")
        self._log_changes(topic, state)
        reported = state.get("reported") if isinstance(state, dict) else None
        version = document.get("version")
        if isinstance(reported, dict) and isinstance(version, int) and not isinstance(version, bool) and version >= self._version:
            full = topic in (prefix + "/get/accepted", prefix + "/update/documents")
            if full:
                self._reported = {key: value for key, value in reported.items() if value is not None}
            else:
                self._reported = {**self._reported, **reported}
                self._reported = {key: value for key, value in self._reported.items() if value is not None}
            self._version = version
            self._on_state(dict(self._reported))
        # A desired-only acceptance acknowledges the command, not physical state.
        if pending and topic == prefix + "/" + pending[0] + "/accepted":
            if pending[0] == "get" and not isinstance(reported, dict):
                if not pending[1].done():
                    pending[1].set_exception(AirCloudError("Shadow reported state missing"))
            elif not pending[1].done():
                pending[1].set_result(dict(self._reported))

    def _log_changes(self, topic, state):
        """Debug only: register changes and desired values, so a user can capture what the app changes."""
        if not _LOGGER.isEnabledFor(logging.DEBUG) or not isinstance(state, dict):
            return
        def regs(d):
            return {k: v for k, v in d.items() if isinstance(k, str) and re.fullmatch(r"D0[0-9A-Z]{3,4}", k)} if isinstance(d, dict) else {}
        reported, desired = regs(state.get("reported")), regs(state.get("desired"))
        changed = {k: v for k, v in reported.items() if self._reported.get(k) != v}
        if changed or desired:
            _LOGGER.debug("Air+ shadow %s: reported changes=%s desired=%s", topic.rsplit("/", 1)[-1],
                          clean_mapping(changed), clean_mapping(desired))

    async def connect(self):
        try:
            await asyncio.to_thread(self._client.connect, self._connection.host, 443, 60)
            self._client.loop_start()
            await asyncio.wait_for(asyncio.shield(self._ready), 20)
        except asyncio.CancelledError:
            await self.close()
            raise
        except Exception:
            await self.close()
            raise AirCloudError("Cloud MQTT connection failed") from None

    async def _request(self, action: str, state=None) -> dict:
        if not self.connected or self._closed:
            raise AirCloudError("Cloud MQTT is disconnected")
        token = secrets.token_hex(12)
        future = self._loop.create_future()
        self._pending[token] = (action, future)
        payload = {"clientToken": token}
        if state is not None:
            payload["state"] = {"desired": state}
        try:
            result = self._client.publish(self._prefix + "/" + action,
                json.dumps(payload, separators=(",", ":")), qos=1, retain=False)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                raise AirCloudError("Shadow publish failed")
            return await asyncio.wait_for(future, 20)
        except TimeoutError:
            raise AirCloudError("Shadow request timed out") from None
        finally:
            self._pending.pop(token, None)
            if not future.done():
                future.cancel()

    async def read(self) -> dict:
        return await self._request("get")

    async def update(self, desired: dict, writable: dict | None = None) -> dict:
        if writable is not None:
            # Profile-specific allow list: exact key, value and type (bool is not int).
            if not desired or any(
                    key not in writable or not any(type(value) is type(ok) and value == ok
                                                   for ok in writable[key])
                    for key, value in desired.items()):
                raise AirCloudError("Unverified purifier command")
            return await self._request("update", desired)
        # Restrict writable fields: power and mode (verified); D03128/D03130/D03135 only for the
        # AC3420/AC3421 controls (issue #24, tested on a real device), shapes checked below. Target humidity only 40-70 in
        # steps of 10 (issue #24: 30 and 80 end in the device's full-power mode; the app shows multiples of 10).
        if not desired or set(desired) - {"D03102", "D0310C", "D03128", "D03130", "D03135", "D03137", "D03104", "D03105"}:
            raise AirCloudError("Unverified purifier command")
        if "D03128" in desired and (type(desired["D03128"]) is not int or desired["D03128"] not in WATER_TARGET_HUMIDITY):
            raise AirCloudError("Invalid target humidity")
        if "D03130" in desired and (type(desired["D03130"]) is not int or desired["D03130"] not in (0, 100)):
            raise AirCloudError("Invalid beep command")
        if ("D03104" in desired) != ("D03105" in desired) or (
                "D03104" in desired and (desired["D03104"] != desired["D03105"] or type(desired["D03104"]) is not int
                                         or desired["D03104"] not in (0, 101, 115, 123))):
            raise AirCloudError("Invalid light brightness command")
        # Mood light colour (issue #24, beta 7 log): the app always writes it together with mood light mode 2.
        if "D03137" in desired and (desired.get("D03135") != 2 or type(desired["D03137"]) is not int
                                    or desired["D03137"] not in (1, 2, 3, 4)):
            raise AirCloudError("Invalid mood light colour command")
        if "D03135" in desired and (type(desired["D03135"]) is not int or desired["D03135"] not in (0, 1, 2)):
            raise AirCloudError("Invalid light mode command")
        if "D03102" in desired and (type(desired["D03102"]) is not int or desired["D03102"] not in (0, 1)):
            raise AirCloudError("Invalid power command")
        if "D0310C" in desired and (type(desired["D0310C"]) is not int or desired["D0310C"] not in (0, 1, 2, 3, 4, 5, 17, 18, 19, *self._extra_modes)):
            raise AirCloudError("Invalid mode command")
        return await self._request("update", desired)

    async def close(self):
        if self._closed:
            return
        self._closed = True
        self.connected = False
        if not self._ready.done():
            self._ready.cancel()
        for _, future in self._pending.values():
            if not future.done():
                future.cancel()
        await asyncio.to_thread(self._client.disconnect)
        await asyncio.to_thread(self._client.loop_stop)
