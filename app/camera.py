import time
import threading
import cv2
import numpy as np
from config import (
    CAMERA_INDEX, FRAME_WIDTH, FRAME_HEIGHT, FPS_TARGET
)


def _create_csrt_tracker():
    """Compatibility helper — OpenCV moved CSRT across versions."""
    try:
        return cv2.TrackerCSRT.create()
    except AttributeError:
        pass
    try:
        return cv2.TrackerCSRT_create()
    except AttributeError:
        pass
    try:
        return cv2.legacy.TrackerCSRT.create()
    except AttributeError:
        pass
    raise RuntimeError(
        "Cannot create CSRT tracker. "
        "Make sure opencv-contrib-python-headless is installed."
    )


class CameraTracker:
    def __init__(self, mqtt_publisher=None):
        self.lock = threading.Lock()
        self.cap = None
        self.tracker = None
        self.tracking = False
        self.tracking_lost = False
        self.bbox = None
        self.label = ""
        self.frame = None
        self.frame_num = 0
        self.running = False
        self.mqtt = mqtt_publisher

    # ── lifecycle ──────────────────────────────────────────────
    def start(self):
        self.cap = cv2.VideoCapture(CAMERA_INDEX)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        self.running = True
        threading.Thread(target=self._capture_loop, daemon=True).start()

    def stop(self):
        self.running = False
        if self.cap:
            self.cap.release()

    # ── tracker controls ───────────────────────────────────────
    def init_tracker(self, x, y, w, h):
        with self.lock:
            if self.frame is None:
                return
            self.tracker = _create_csrt_tracker()
            self.tracker.init(self.frame, (x, y, w, h))
            self.bbox = (x, y, w, h)
            self.tracking = True
            self.tracking_lost = False
            self.label = ""

    def clear_tracker(self):
        with self.lock:
            self.tracker = None
            self.tracking = False
            self.tracking_lost = False
            self.bbox = None
            self.label = ""

    def set_label(self, label):
        with self.lock:
            self.label = label

    # ── data accessors ─────────────────────────────────────────
    def get_tracked_crop(self):
        """Return the tracked region with 20 px padding, or None."""
        with self.lock:
            if self.frame is None or self.bbox is None:
                return None
            fh, fw = self.frame.shape[:2]
            x, y, w, h = [int(v) for v in self.bbox]
            pad = 20
            x1 = max(0, x - pad)
            y1 = max(0, y - pad)
            x2 = min(fw, x + w + pad)
            y2 = min(fh, y + h + pad)
            return self.frame[y1:y2, x1:x2].copy()

    def get_state(self):
        with self.lock:
            state = {
                "tracking": self.tracking,
                "tracking_lost": self.tracking_lost,
                "label": self.label,
                "frame_num": self.frame_num,
            }
            if self.bbox:
                x, y, w, h = [int(v) for v in self.bbox]
                cx = x + w // 2
                cy = y + h // 2
                state.update({
                    "bbox": {"x": x, "y": y, "w": w, "h": h},
                    "center": {"x": cx, "y": cy},
                    "offset": {
                        "x": cx - FRAME_WIDTH // 2,
                        "y": cy - FRAME_HEIGHT // 2,
                    },
                })
            return state

    def get_frame_jpeg(self):
        with self.lock:
            if self.frame is None:
                return None
            display = self._draw_overlay(self.frame.copy())
            _, buf = cv2.imencode(
                ".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, 80]
            )
            return buf.tobytes()

    # ── internals ──────────────────────────────────────────────
    def _capture_loop(self):
        interval = 1.0 / FPS_TARGET
        while self.running:
            t0 = time.time()
            ok, raw = self.cap.read()
            if not ok:
                time.sleep(0.01)
                continue

            with self.lock:
                self.frame = raw
                self.frame_num += 1

                if self.tracking and self.tracker is not None:
                    success, box = self.tracker.update(raw)
                    if success:
                        self.bbox = tuple(box)
                        self.tracking_lost = False
                        self._publish()
                    else:
                        self.tracking_lost = True

            elapsed = time.time() - t0
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _publish(self):
        """Publish current position to MQTT + log (called under lock)."""
        if self.mqtt is None or self.bbox is None:
            return
        x, y, w, h = [int(v) for v in self.bbox]
        cx = x + w // 2
        cy = y + h // 2
        self.mqtt.publish_position(
            x=x, y=y, w=w, h=h,
            offset_x=cx - FRAME_WIDTH // 2,
            offset_y=cy - FRAME_HEIGHT // 2,
            label=self.label,
            frame_num=self.frame_num,
        )

    def _draw_overlay(self, img):
        fh, fw = img.shape[:2]
        fcx, fcy = fw // 2, fh // 2

        if self.tracking and self.bbox is not None:
            x, y, w, h = [int(v) for v in self.bbox]
            cx, cy = x + w // 2, y + h // 2

            if self.tracking_lost:
                cv2.putText(
                    img, "TRACKING LOST", (fw // 2 - 120, fh // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2,
                )
            else:
                # Bounding box
                cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
                # Crosshair
                cv2.drawMarker(
                    img, (cx, cy), (0, 255, 0),
                    cv2.MARKER_CROSS, 20, 2,
                )
                # Line from frame center to object center
                cv2.line(img, (fcx, fcy), (cx, cy), (0, 255, 255), 1)
                # Label
                if self.label:
                    cv2.putText(
                        img, self.label, (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2,
                    )

        # Status bar
        status = "TRACKING" if (self.tracking and not self.tracking_lost) else (
            "LOST" if self.tracking_lost else "IDLE"
        )
        bar_color = (
            (0, 255, 0) if status == "TRACKING"
            else (0, 0, 255) if status == "LOST"
            else (128, 128, 128)
        )
        cv2.rectangle(img, (0, fh - 30), (fw, fh), (30, 30, 30), -1)
        cv2.putText(
            img, f"[{status}]  Frame: {self.frame_num}",
            (10, fh - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, bar_color, 1,
        )
        return img
