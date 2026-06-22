import os

# Camera
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))
FRAME_WIDTH = int(os.getenv("FRAME_WIDTH", "640"))
FRAME_HEIGHT = int(os.getenv("FRAME_HEIGHT", "480"))
FPS_TARGET = int(os.getenv("FPS_TARGET", "20"))

# Ollama (remote vision LLM)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.100:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2-vision:11b")
IDENTIFY_PROMPT = os.getenv(
    "IDENTIFY_PROMPT",
    "Identify this object in one short sentence. "
    "Be specific about color, type, and species if applicable."
)

# MQTT
MQTT_BROKER = os.getenv("MQTT_BROKER", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "tracker/position")

# Logging
LOG_FILE = os.getenv("LOG_FILE", "/data/tracking.ndjson")

# Runtime-editable settings persisted here (survives restarts)
SETTINGS_FILE = os.getenv("SETTINGS_FILE", "/data/settings.json")

# Flask
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
