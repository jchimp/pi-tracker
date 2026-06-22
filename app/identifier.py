import base64
import requests
import cv2
from config import IDENTIFY_PROMPT
from settings import get_settings


def identify(image_bgr):
    """Send a BGR image to Ollama vision model and return the description."""
    _, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    b64 = base64.b64encode(buf.tobytes()).decode("utf-8")

    cfg = get_settings()
    payload = {
        "model": cfg["ollama_model"],
        "prompt": IDENTIFY_PROMPT,
        "images": [b64],
        "stream": False,
    }

    try:
        resp = requests.post(
            f"{cfg['ollama_url']}/api/generate",
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "No response from model.")
    except requests.exceptions.ConnectionError:
        return "[Error] Cannot reach Ollama server."
    except requests.exceptions.Timeout:
        return "[Error] Ollama request timed out (30s)."
    except Exception as e:
        return f"[Error] {e}"
