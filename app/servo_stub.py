"""
Servo stub — subscribes to MQTT tracking data and computes
what pan/tilt angles *would* be sent to servos.

Run standalone:  python servo_stub.py
Or import and call start() from another module.
"""

import json
import paho.mqtt.client as mqtt
from config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC

# Proportional gain (tune later with real hardware)
KP = 0.05

# Servo angle state (degrees, 0-180, center = 90)
pan_angle = 90.0
tilt_angle = 90.0


def _clamp(value, lo=0.0, hi=180.0):
    return max(lo, min(hi, value))


def _on_message(client, userdata, msg):
    global pan_angle, tilt_angle
    try:
        data = json.loads(msg.payload.decode())
        offset_x = data["offset"]["x"]
        offset_y = data["offset"]["y"]

        # Proportional control
        pan_angle = _clamp(pan_angle - KP * offset_x)
        tilt_angle = _clamp(tilt_angle + KP * offset_y)

        label = data.get("label", "")
        print(
            f"[SERVO STUB] offset=({offset_x:+4d}, {offset_y:+4d})  "
            f"pan={pan_angle:6.2f}°  tilt={tilt_angle:6.2f}°  "
            f"label={label}"
        )
    except (json.JSONDecodeError, KeyError) as e:
        print(f"[SERVO STUB] Bad message: {e}")


def start():
    client = mqtt.Client(client_id="pi-tracker-servo-stub")
    client.on_message = _on_message
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.subscribe(MQTT_TOPIC)
    print(f"[SERVO STUB] Listening on {MQTT_TOPIC} ...")
    client.loop_forever()


if __name__ == "__main__":
    start()
