"""MQTT client for remotely controlling the Hummingbot engine."""

import json
import logging
from typing import Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from crypto_pulse.config.settings import settings

logger = logging.getLogger(__name__)

_MQTT_CLIENT: Optional["MQTTHummingbotClient"] = None



class MQTTHummingbotClient:
    """Publishes commands to the Hummingbot MQTT bridge for remote control."""

    def __init__(self, broker: str = "mosquitto", port: int = 1883, namespace: str = "hbot"):
        self.broker = broker
        self.port = port
        self.namespace = namespace
        self._client: Optional[mqtt.Client] = None
        self._connected = False

    def connect(self) -> bool:
        """Connect to the MQTT broker. Returns True if successful."""
        if mqtt is None:
            logger.warning("paho-mqtt is not installed — skipping MQTT connection")
            return False
        try:
            self._client = mqtt.Client(client_id="crypto-pulse-api", protocol=mqtt.MQTTv311)

            self._client.on_connect = self._on_connect
            self._client.connect_async(self.broker, self.port, keepalive=60)
            self._client.loop_start()
            logger.info(f"MQTT client connecting to {self.broker}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"MQTT client failed to connect: {e}")
            return False

    def _on_connect(self, _client, _userdata, _flags, rc):
        self._connected = rc == 0
        if self._connected:
            logger.info(f"MQTT client connected (rc={rc})")
        else:
            logger.warning(f"MQTT client connection failed (rc={rc})")

    def publish_command(self, action: str, strategy_name: str = "SmallBudgetTriangularArb") -> bool:
        """Publish a start/stop command to Hummingbot via MQTT.

        Topics used by Hummingbot MQTT bridge:
          hbot/{namespace}/command — general client commands
          hbot/{namespace}/external_events — custom strategy events
        """
        if not self._client:
            logger.warning("MQTT client not connected — cannot publish command")
            return False

        topic = f"{self.namespace}/command"
        payload = json.dumps({
            "type": action,
            "strategy": strategy_name,
            "timestamp": __import__("time").time(),
        })
        try:
            result = self._client.publish(topic, payload, qos=1)
            logger.info(f"MQTT published '{action}' for {strategy_name} (rc={result.rc})")
            return result.rc == mqtt.MQTT_ERR_SUCCESS
        except Exception as e:
            logger.error(f"MQTT publish failed: {e}")
            return False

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


def get_mqtt_client() -> MQTTHummingbotClient:
    """Return the singleton MQTT client instance."""
    global _MQTT_CLIENT
    if _MQTT_CLIENT is None:
        _MQTT_CLIENT = MQTTHummingbotClient(
            broker=settings.mqtt_broker,
            port=settings.mqtt_port,
        )
    return _MQTT_CLIENT
