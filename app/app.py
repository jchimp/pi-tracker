import threading
from flask import Flask, render_template, Response, request, jsonify
from camera import CameraTracker
from identifier import identify
from mqtt_publisher import MQTTPublisher
from config import FLASK_HOST, FLASK_PORT, FRAME_WIDTH, FRAME_HEIGHT
from settings import get_settings, update_settings

app = Flask(__name__)

# Shared components
mqtt_pub = MQTTPublisher()
mqtt_pub.start()
cam = CameraTracker(mqtt_publisher=mqtt_pub)
cam.start()

# Simple flag to prevent concurrent identify calls
identifying = False
identify_lock = threading.Lock()


# ── Routes ─────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template(
        "index.html",
        frame_width=FRAME_WIDTH,
        frame_height=FRAME_HEIGHT,
    )


def _mjpeg_generator():
    while True:
        jpeg = cam.get_frame_jpeg()
        if jpeg is None:
            continue
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        )


@app.route("/video_feed")
def video_feed():
    return Response(
        _mjpeg_generator(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/track", methods=["POST"])
def track():
    data = request.get_json(force=True)
    try:
        x = int(data["x"])
        y = int(data["y"])
        w = int(data["w"])
        h = int(data["h"])
        if w < 5 or h < 5:
            return jsonify({"error": "Selection too small."}), 400
        cam.init_tracker(x, y, w, h)
        return jsonify({"ok": True})
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/clear", methods=["POST"])
def clear():
    cam.clear_tracker()
    return jsonify({"ok": True})


@app.route("/identify", methods=["POST"])
def identify_object():
    global identifying
    with identify_lock:
        if identifying:
            return jsonify({"error": "Identification already in progress."}), 429
        identifying = True

    try:
        crop = cam.get_tracked_crop()
        if crop is None:
            return jsonify({"error": "Nothing being tracked."}), 400
        result = identify(crop)
        cam.set_label(result)
        return jsonify({"label": result})
    finally:
        with identify_lock:
            identifying = False


@app.route("/state", methods=["GET"])
def state():
    return jsonify(cam.get_state())


@app.route("/settings", methods=["GET"])
def get_settings_route():
    return jsonify(get_settings())


@app.route("/settings", methods=["POST"])
def update_settings_route():
    data = request.get_json(force=True)
    try:
        updated = update_settings(
            data.get("ollama_url", ""),
            data.get("ollama_model", ""),
        )
        return jsonify({"ok": True, **updated})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


# ── Entry point ────────────────────────────────────────────────────
if __name__ == "__main__":
    try:
        app.run(
            host=FLASK_HOST,
            port=FLASK_PORT,
            threaded=True,
            debug=False,
        )
    finally:
        cam.stop()
        mqtt_pub.stop()
