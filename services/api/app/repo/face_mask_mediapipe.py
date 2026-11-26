"""Lower-face blend mask from MediaPipe Face Landmarker (Apache-2.0).

Replaces MuseTalk's face parser, whose weights declare no license. The mask is
the convex hull of the jaw line plus the area just under the nose, feathered
with a Gaussian blur, so only the mouth region of the generated face is
blended over the original frame. `face_landmarker.task` is pinned by SHA-256.
"""

from app.config.models import get_model
from app.repo.model_cache import url_asset

# Face-mesh indices: lower face oval (ear to ear under the chin) and the
# landmarks just below the nose, so the hull covers upper lip to chin.
LOWER_FACE_LANDMARKS = (
    234, 93, 132, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379,
    365, 397, 288, 361, 323, 454, 2, 98, 327, 205, 425,
)


def feathered_hull_mask(points, height: int, width: int, feather_px: int):
    """float32 mask in 0..1: filled convex hull, Gaussian-feathered."""
    import cv2
    import numpy as np

    mask = np.zeros((height, width), dtype=np.uint8)
    if len(points) >= 3:
        hull = cv2.convexHull(np.asarray(points, dtype=np.int32))
        cv2.fillConvexPoly(mask, hull, 255)
    k = max(3, int(feather_px) | 1)
    return cv2.GaussianBlur(mask, (k, k), 0).astype(np.float32) / 255.0


def fallback_mask(height: int, width: int):
    """Lower-half ellipse, used when no face is found in the crop."""
    import cv2
    import numpy as np

    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.ellipse(mask, (width // 2, int(height * 0.72)), (int(width * 0.36), int(height * 0.26)),
                0, 0, 360, 255, -1)
    k = max(3, (min(height, width) // 10) | 1)
    return cv2.GaussianBlur(mask, (k, k), 0).astype(np.float32) / 255.0


def blend(original, generated, mask):
    import numpy as np

    m = mask[..., None]
    out = generated.astype(np.float32) * m + original.astype(np.float32) * (1.0 - m)
    return np.clip(out, 0, 255).astype(np.uint8)


class FaceMasker:
    def __init__(self):
        self.spec = get_model("mediapipe-face-landmarker")
        self._landmarker = None

    def load(self) -> None:
        if self._landmarker is not None:
            return
        task = url_asset(self.spec)
        from mediapipe.tasks.python import BaseOptions, vision

        options = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(task)),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
        )
        self._landmarker = vision.FaceLandmarker.create_from_options(options)

    def lower_face_mask(self, crop_bgr):
        import cv2
        import mediapipe as mp

        self.load()
        h, w = crop_bgr.shape[:2]
        rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        result = self._landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        if not result.face_landmarks:
            return fallback_mask(h, w)
        lms = result.face_landmarks[0]
        points = [(lms[i].x * w, lms[i].y * h) for i in LOWER_FACE_LANDMARKS if i < len(lms)]
        return feathered_hull_mask(points, h, w, feather_px=max(5, min(h, w) // 12))

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None
