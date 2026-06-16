import json
import time
import os
import paho.mqtt.client as mqtt
from config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC, LOG_FILE


class MQTTPublisher:
    def __init__(self):
        self.client = mqtt.Client(client_id="pi-tracker-pub")
        self.client.on_connect = self._on_connect
        self.connected = False
        self.log_file = None

    def start(self):
        # Ensure log directory exists
        log_dir = os.path.dirname(LOG_FILE)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        self.log_file = open(LOG_FILE, "a")

        try:
            self.client.connect_async(MQTT_BROKER, MQTT_PORT, keepalive=60)
            self.client.loop_start()
        except Exception as e:
            print(f"[MQTT] Connection error: {e}")

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            print("[MQTT] Connected to broker.")
        else:
            print(f"[MQTT] Connection failed with code {rc}")

    def publish_position(self, x, y, w, h, offset_x, offset_y, label, frame_num):
        payload = {
            "timestamp": time.time(),
            "frame": frame_num,
            "bbox": {"x": x, "y": y, "w": w, "h": h},
            "offset": {"x": offset_x, "y": offset_y},
            "label": label,
        }
        msg = json.dumps(payload)

        # Publish to MQTT
        if self.connected:
            self.client.publish(MQTT_TOPIC, msg)

        # Append to NDJSON log
        if self.log_file:
            self.log_file.write(msg + "\n")
            self.log_file.flush()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()
        if self.log_file:
            self.log_file.close()
