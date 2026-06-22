# Pi-Tracker

**Real-time object tracking + vision LLM identification on a Raspberry Pi.**

Track a bird, toy car, or any object on a USB webcam feed — then ask a remote
vision LLM (via Ollama) to tell you exactly what it is. Tracking data is
published over MQTT, ready for servo motor integration.

---

## Architecture

```
USB Webcam
    │
    ▼
┌──────────────────────────┐       ┌──────────────────────────┐
│   Raspberry Pi (Docker)  │       │  Workstation (Ollama)    │
│                          │  WiFi │                          │
│  OpenCV CSRT Tracker ────┼──────►│  llama3.2-vision:11b     │
│  Flask Web UI            │◄──────┼  REST API :11434         │
│  Mosquitto MQTT Broker   │       └──────────────────────────┘
│                          │
│  ┌─ MQTT: tracker/pos ─┐│
│  │  servo_stub.py       ││
│  └──────────────────────┘│
└──────────────────────────┘
    │
    ▼
  Browser (any device on LAN)
```

## Prerequisites

| What | Details |
|---|---|
| **Raspberry Pi** | Pi 4 (2 GB+) or Pi 5 recommended |
| **OS** | Raspberry Pi OS (64-bit) or any Linux with Docker |
| **Docker & Compose** | `sudo apt install docker.io docker-compose-plugin` |
| **USB Webcam** | Any UVC-compatible USB camera |
| **Ollama** | Running on a separate machine on the same network |
| **Vision model** | `ollama pull llama3.2-vision:11b` on the Ollama host |

## Quick Start

### 1. Set up Ollama (on your workstation)

```bash
# Install Ollama: https://ollama.com/download
ollama pull llama3.2-vision:11b
ollama serve   # listens on 0.0.0.0:11434 by default
```

### 2. Deploy pi-tracker (on the Raspberry Pi)

```bash
git clone <your-repo-url> pi-tracker
cd pi-tracker

# Edit the Ollama URL to match your workstation IP
nano docker-compose.yml
# Change OLLAMA_URL=http://192.168.1.100:11434 to your actual IP

# Build and run
docker compose up --build -d
```

### 3. Open the UI

Open a browser on **any device on your network** and navigate to:

```
http://<pi-ip-address>:5000
```

## Usage

1. **Draw a box** — Click and drag on the video to select an object.
   The CSRT tracker will lock on and follow it.
2. **Identify** — Click the **Identify** button. The tracked region is
   cropped and sent to Ollama. The label appears on the overlay and sidebar.
3. **Clear** — Click **Clear Tracker** to stop tracking and reset.

## Configuration

All settings are controlled via environment variables in `docker-compose.yml`:

| Variable | Default | Description |
|---|---|---|
| `CAMERA_INDEX` | `0` | OpenCV camera device index |
| `FRAME_WIDTH` | `640` | Capture width in pixels |
| `FRAME_HEIGHT` | `480` | Capture height in pixels |
| `FPS_TARGET` | `20` | Target frames per second |
| `OLLAMA_URL` | `http://192.168.1.100:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.2-vision:11b` | Vision model name |
| `IDENTIFY_PROMPT` | *(see config.py)* | Prompt sent with the image |
| `MQTT_BROKER` | `mosquitto` | MQTT broker hostname |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `MQTT_TOPIC` | `tracker/position` | Topic for tracking data |
| `LOG_FILE` | `/data/tracking.ndjson` | Path to NDJSON log file |
| `FLASK_HOST` | `0.0.0.0` | Flask bind address |
| `FLASK_PORT` | `5000` | Flask port |

### Vision model alternatives

Any Ollama vision model works — just `ollama pull` it on the host and set
`OLLAMA_MODEL` to match. All speak the same `/api/generate` API with `images`,
so no code changes are needed.

| Model | Pull command | Approx. size | Notes |
|---|---|---|---|
| **Qwen2.5-VL 7B** | `ollama pull qwen2.5vl` | ~6 GB | Strong all-rounder, current Ollama engine. Good default replacement. |
| **LLaVA 1.6 7B** | `ollama pull llava` | ~4.7 GB | Mature, lightweight, well-tested. Safe fallback. |
| **MiniCPM-V 2.6** | `ollama pull minicpm-v` | ~5.5 GB | Efficient, good OCR/detail for its size. |
| **Moondream 2** | `ollama pull moondream` | ~1.7 GB | Tiny/fast — runs on modest hardware, lower accuracy. |
| **Llama 3.2 Vision 11B** | `ollama pull llama3.2-vision:11b` | ~7.9 GB | Original default. Uses Ollama's `mllama` architecture (see note below). |
| **Gemma 3 (vision)** | `ollama pull gemma3` | ~3.3 GB+ | Multimodal variants; check tag for vision support. |

> **Note — `mllama` / Llama 3.2 Vision:** This model uses Ollama's own `mllama`
> architecture (forked from llama.cpp), so it only runs under Ollama, not
> LM Studio/llama.cpp. Some Ollama builds have shipped a regression that fails
> to load existing `mllama` blobs with
> `error loading model: unknown model architecture: 'mllama'`. If you hit that,
> re-pull the model first; if it persists it's an Ollama version issue — see
> [ollama/ollama#16490](https://github.com/ollama/ollama/issues/16490). A
> non-`mllama` model (Qwen2.5-VL, LLaVA) sidesteps it entirely.

## MQTT Payload Schema

Published to `tracker/position` on every tracked frame:

```json
{
  "timestamp": 1717776000.123,
  "frame": 1042,
  "bbox": {"x": 280, "y": 190, "w": 80, "h": 60},
  "offset": {"x": -40, "y": -30},
  "label": "Small brown sparrow"
}
```

- `offset.x` / `offset.y` — pixel distance from frame center
  (negative = left/up, positive = right/down)

## Servo Stub

The servo stub listens to MQTT and simulates pan/tilt servo control:

```bash
# Run inside the app container
docker compose exec app python servo_stub.py

# Output:
# [SERVO STUB] offset=( -40,  -30)  pan= 92.00°  tilt= 88.50°  label=Small brown sparrow
```

It uses a simple proportional gain (`KP = 0.05`). When you wire real servos,
replace the `print()` calls with GPIO/PWM commands.

## File Structure

```
pi-tracker/
├── docker-compose.yml          # Container orchestration (ALL config here)
├── app/
│   ├── Dockerfile              # Python 3.11 + OpenCV
│   ├── requirements.txt        # Python dependencies
│   ├── config.py               # Reads env vars with fallback defaults
│   ├── camera.py               # Capture + CSRT tracker
│   ├── identifier.py           # Ollama REST client
│   ├── mqtt_publisher.py       # MQTT + NDJSON logger
│   ├── servo_stub.py           # Simulated servo controller
│   ├── app.py                  # Flask routes + MJPEG stream
│   ├── static/
│   │   └── style.css           # Minimal dark theme styles
│   └── templates/
│       └── index.html          # Bootstrap 5 UI
├── mosquitto/
│   └── mosquitto.conf          # Mosquitto broker config
└── README.md
```

## Troubleshooting

| Problem | Solution |
|---|---|
| **Camera not found** | Check `/dev/video0` exists. Try `CAMERA_INDEX=1`. Run `ls /dev/video*` on the Pi. |
| **Ollama unreachable** | Verify `OLLAMA_URL` IP. Ensure Ollama is bound to `0.0.0.0` (set `OLLAMA_HOST=0.0.0.0` on the workstation). Check firewall on port 11434. |
| **Tracker loses object** | CSRT works best with textured objects and moderate speed. Re-draw a tighter box. Try increasing `FPS_TARGET`. |
| **MQTT not publishing** | Run `docker compose logs mosquitto` to check the broker. Use `mosquitto_sub -t tracker/position` to verify messages. |
| **Slow identification** | Normal — LLM inference takes 2-10s over WiFi. This is by design (fire-and-forget, doesn't block tracking). |

## Future Enhancements

- [ ] **Auto-identify on interval** — toggle in UI to ID every N seconds
- [ ] **Multi-object tracking** — detect all, click to lock
- [ ] **YOLOv8-nano on-device** — replace manual selection with auto-detection
- [ ] **Servo hardware integration** — GPIO PWM for pan/tilt servos
- [ ] **PTZ camera support** — ONVIF control instead of servos
- [ ] **Recording** — save annotated video clips
- [ ] **WebSocket stream** — replace MJPEG for lower latency

---

*Built for Raspberry Pi 4/5 · Powered by OpenCV + Ollama*
