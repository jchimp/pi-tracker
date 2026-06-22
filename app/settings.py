"""Runtime-editable settings with JSON persistence.

The Ollama host URL and model can be changed from the web UI without a
container restart. Values start from the env-var defaults in ``config`` and
are overlaid with anything previously saved to ``SETTINGS_FILE``. Updates are
written back to disk so they survive restarts.
"""

import json
import threading
from pathlib import Path

from config import OLLAMA_URL, OLLAMA_MODEL, SETTINGS_FILE

# Keys that are user-editable via the UI.
_EDITABLE_KEYS = ("ollama_url", "ollama_model")

_lock = threading.Lock()
_settings = {
    "ollama_url": OLLAMA_URL,
    "ollama_model": OLLAMA_MODEL,
}


def _load() -> None:
    """Overlay saved settings from disk onto the env-var defaults."""
    path = Path(SETTINGS_FILE)
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    with _lock:
        for key in _EDITABLE_KEYS:
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                _settings[key] = value.strip()


def _persist(snapshot: dict) -> None:
    """Atomically write the given settings snapshot to disk."""
    path = Path(SETTINGS_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    tmp.replace(path)


def get_settings() -> dict:
    """Return a copy of the current settings.

    Returns:
        A dict with ``ollama_url`` and ``ollama_model`` keys.
    """
    with _lock:
        return dict(_settings)


def update_settings(ollama_url: str, ollama_model: str) -> dict:
    """Validate, apply, and persist new settings.

    Args:
        ollama_url: Base URL of the Ollama server (e.g. ``http://host:11434``).
        ollama_model: Vision model name to send to ``/api/generate``.

    Returns:
        The updated settings dict.

    Raises:
        ValueError: If the URL or model name is missing or malformed.
    """
    url = (ollama_url or "").strip().rstrip("/")
    model = (ollama_model or "").strip()

    if not url.startswith(("http://", "https://")):
        raise ValueError("Ollama URL must start with http:// or https://")
    if not model:
        raise ValueError("Model name cannot be empty.")

    with _lock:
        _settings["ollama_url"] = url
        _settings["ollama_model"] = model
        snapshot = dict(_settings)

    _persist(snapshot)
    return snapshot


_load()
