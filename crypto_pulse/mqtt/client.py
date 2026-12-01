"""MQTT client for remotely controlling the Hummingbot engine.

Uses the Hummingbot MQTT bridge RPC protocol:

  Command topic:  hbot/{instance_id}/{start|stop|status}
  Response topic: hbot/{instance_id}/{start|stop|status}_response

Envelope:
  {"header": {"reply_to": "<response topic>"}, "data": {...}}

Responses:
  {"header": {...}, "data": {"status": 200|400, "msg": "..."}}
"""

import asyncio
import json
import logging
import os
import threading
import time
from typing import Any, Dict, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)

_MQTT_CLIENT: Optional["MQTTHummingbotClient"] = None

CMD_TOPICS = ("start", "stop", "status")


class MQTTHummingbotClient:
    """Publishes commands to the Hummingbot MQTT bridge for remote control."""

    def __init__(self, broker: str = "mosquitto", port: int = 1883, namespace: str = "hbot",
                 instance_id: Optional[str] = None):
        self.broker = broker
        self.port = port
        self.namespace = namespace
        self.instance_id = instance_id or self._load_instance_id()
        self._client: Optional[mqtt.Client] = None
        self._connected = False
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._locks: Dict[str, "asyncio.Lock"] = {}

    # ------------------------------------------------------------------ #
    # Connection
    # ------------------------------------------------------------------ #
    def connect(self) -> bool:
        """Connect to the MQTT broker. Returns True if successful."""
        if mqtt is None:
            logger.warning("paho-mqtt is not installed — skipping MQTT connection")
            return False
        try:
            self._client = mqtt.Client(client_id="crypto-pulse-api", protocol=mqtt.MQTTv311)

            # Authenticate when the broker requires it. Without credentials the
            # broker rejects the connection, which is the intended fail-closed
            # behaviour (see mosquitto/config/mosquitto.conf).
            if settings.mqtt_username:
                self._client.username_pw_set(settings.mqtt_username, settings.mqtt_password or None)
                self._sync_hummingbot_conf()

            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_message = self._on_message
            self._client.connect_async(self.broker, self.port, keepalive=60)
            self._client.loop_start()
            logger.info(f"MQTT client connecting to {self.broker}:{self.port} (instance={self.instance_id})")
            return True
        except Exception as e:
            logger.error(f"MQTT client failed to connect: {e}")
            return False

    def _on_connect(self, _client, _userdata, _flags, rc):
        self._connected = rc == 0
        if self._connected:
            # Subscribe to all command response topics for the instance.
            for topic in CMD_TOPICS:
                self._client.subscribe(f"{self._prefix()}/{topic}_response", qos=1)
            logger.info(f"MQTT client connected (rc={rc})")
        else:
            self._connected = False
            logger.warning(f"MQTT client connection failed (rc={rc})")

    def _on_disconnect(self, _client, _userdata, rc):
        """Mark the client disconnected and fail any in-flight waiters so they
        don't hang until their timeout."""
        was_connected = self._connected
        self._connected = False
        if was_connected or rc != 0:
            logger.warning(f"MQTT client disconnected (rc={rc})")
        # Fail pending commands so callers get a fast, explicit error instead of a timeout.
        for topic, waiter in list(self._pending.items()):
            waiter["data"] = {"data": {"status": 400, "msg": "MQTT client disconnected"}}
            waiter["event"].set()

    def _on_message(self, _client, _userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
        except (ValueError, UnicodeDecodeError):
            return
        # Notify any waiter for this response topic.
        waiter = self._pending.get(msg.topic)
        if waiter is not None:
            waiter["data"] = payload
            waiter["event"].set()

    def _prefix(self) -> str:
        return f"{self.namespace}/{self.instance_id}"

    def _sync_hummingbot_conf(self) -> None:
        """Write the broker credentials into Hummingbot's conf_client.yml.

        Hummingbot's MQTT bridge reads static YAML (it does not interpolate env
        vars), so the API pushes the same username/password it connects with.
        Best-effort: a read-only or missing file must not break the API.
        """
        path = os.path.join(
            os.getcwd(), "hummingbot_files", "hummingbot_conf", "conf_client.yml"
        )
        if not os.path.exists(path):
            return
        try:
            import yaml

            with open(path, "r", encoding="utf-8") as f:
                conf = yaml.safe_load(f) or {}
            bridge = conf.setdefault("mqtt_bridge", {})
            bridge["mqtt_username"] = settings.mqtt_username
            bridge["mqtt_password"] = settings.mqtt_password
            tmp = f"{path}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                yaml.safe_dump(conf, f, sort_keys=False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except Exception as e:  # noqa: BLE001
            logger.warning("Could not sync MQTT credentials into conf_client.yml: %s", e)

    # ------------------------------------------------------------------ #
    # Command RPC
    # ------------------------------------------------------------------ #
    async def send_command(self, action: str, strategy_name: str = "SmallBudgetTriangularArb",
                           conf: Optional[str] = None, timeout: float = 60.0,
                           retries: int = 3) -> Dict[str, Any]:
        """Send a start/stop/status command and await the bridge response.

        Returns a dict: {"status": int, "msg": str, "data": ..., "ok": bool}

        Transient failures (not connected yet, mid-reconnect) are retried a few
        times with a short backoff before giving up, so callers get a useful
        error instead of an immediate rejection. Set ``retries=0`` for a
        single fast probe (e.g. health checks that should never block).
        """
        if action not in CMD_TOPICS:
            return {"status": 400, "msg": f"Invalid action '{action}'", "data": None, "ok": False}

        # Serialize commands per action topic so concurrent callers don't
        # overwrite each other's pending response waiters.
        lock = self._locks.setdefault(action, asyncio.Lock())
        async with lock:
            attempts = 0
            while True:
                result = await self._send_command_locked(action, strategy_name, conf, timeout)
                # Retry only when we were unable to publish at all (not when the
                # bridge responded with an explicit error — those are authoritative).
                retryable = (not self._connected or result.get("status") == 0)
                if not retryable or attempts >= retries:
                    return result
                attempts += 1
                logger.info(f"MQTT {action} command retry {attempts}/{retries} after transient failure")
                await asyncio.sleep(1.0 * attempts)


    async def _send_command_locked(self, action: str, strategy_name: str,
                                   conf: Optional[str], timeout: float) -> Dict[str, Any]:
        prefix = self._prefix()
        cmd_topic = f"{prefix}/{action}"
        reply_topic = f"{prefix}/{action}_response"

        data: Dict[str, Any] = {"async_backend": False}
        if action == "start":
            data["conf"] = conf
            data["script"] = f"{strategy_name}.py"
            data["is_quickstart"] = True
        elif action == "stop":
            data["skip_order_cancellation"] = False

        payload = {
            "header": {"reply_to": reply_topic, "timestamp": int(time.time() * 1000)},
            "data": data,
        }

        waiter = {"event": threading.Event(), "data": None}
        self._pending[reply_topic] = waiter
        try:
            self._client.publish(cmd_topic, json.dumps(payload), qos=1)
            await asyncio.get_event_loop().run_in_executor(None, waiter["event"].wait, timeout)
            response = waiter["data"]
            if response is None:
                logger.warning(f"MQTT {action} command timed out after {timeout}s")
                return {"status": 0, "msg": f"Command timed out after {timeout}s", "data": None, "ok": False}
            data_resp = response.get("data", {})
            status = data_resp.get("status", 400)
            msg = data_resp.get("msg", "")
            logger.info(f"MQTT {action} response: status={status} msg={msg[:200]}")
            return {"status": status, "msg": msg, "data": data_resp, "ok": status == 200}
        except Exception as e:
            logger.error(f"MQTT {action} command failed: {e}")
            return {"status": 400, "msg": str(e), "data": None, "ok": False}
        finally:
            self._pending.pop(reply_topic, None)

    def publish_command(self, action: str, strategy_name: str = "SmallBudgetTriangularArb") -> bool:
        """Fire-and-forget start/stop command (kept for compatibility)."""
        if not self._client:
            logger.warning("MQTT client not connected — cannot publish command")
            return False
        prefix = self._prefix()
        topic = f"{prefix}/{action}"
        payload = json.dumps({
            "header": {"reply_to": f"{prefix}/{action}_response", "timestamp": int(time.time() * 1000)},
            "data": {"conf": None, "script": f"{strategy_name}.py", "is_quickstart": True},
        })
        try:
            result = self._client.publish(topic, payload, qos=1)
            logger.info(f"MQTT published '{action}' for {strategy_name} (rc={result.rc})")
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as e:
            logger.error(f"MQTT publish failed: {e}")
            return False

    # ------------------------------------------------------------------ #
    # External events
    # ------------------------------------------------------------------ #
    def publish_external_event(self, event_type: str, data: dict) -> bool:
        """Publish an external event that Hummingbot strategies can subscribe to."""
        if not self._client:
            return False
        topic = f"{self.namespace}/external_events"
        payload = json.dumps({"event": event_type, "data": data})
        try:
            self._client.publish(topic, payload, qos=1)
            return True
        except Exception as e:
            logger.error(f"MQTT external event publish failed: {e}")
            return False

    def disconnect(self):
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()
            self._connected = False
            logger.info("MQTT client disconnected")

    # ------------------------------------------------------------------ #
    # Instance ID resolution
    # ------------------------------------------------------------------ #
    @staticmethod
    def _load_instance_id() -> str:
        """Read the Hummingbot instance_id from the mounted conf_client.yml."""
        candidates = [
            os.path.join(os.getcwd(), "hummingbot_files", "hummingbot_conf", "conf_client.yml"),
            "/home/hummingbot/conf/conf_client.yml",
        ]
        for path in candidates:
            try:
                with open(path) as f:
                    import yaml
                    cfg = yaml.safe_load(f) or {}
                iid = cfg.get("instance_id")
                if iid:
                    logger.info(f"Loaded Hummingbot instance_id from {path}: {iid}")
                    return iid
            except Exception as e:
                logger.debug(f"Could not read instance_id from {path}: {e}")
        logger.warning("Could not resolve Hummingbot instance_id — commands will use fallback")
        return "default"


def get_mqtt_client() -> MQTTHummingbotClient:
    """Return the singleton MQTT client instance."""
    global _MQTT_CLIENT
    if _MQTT_CLIENT is None:
        _MQTT_CLIENT = MQTTHummingbotClient(
            broker=settings.mqtt_broker,
            port=settings.mqtt_port,
        )
    return _MQTT_CLIENT
