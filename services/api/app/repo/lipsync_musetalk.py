"""MuseTalk 1.5 lip sync over the vendored checkout at `.vendor/MuseTalk`.

MuseTalk is not a pip package: `scripts/setup_models.py` clones it at the
pinned commit and downloads every weight with `hf_hub_download(revision=<sha>)`
into `.vendor/MuseTalk/models/` (its `download_weights.sh` is never run). The
inference flow follows MuseTalk's `scripts/inference.py` (v15), with one
change: blending uses the MediaPipe lower-face mask instead of MuseTalk's face
parser, whose weights declare no license and are never downloaded.

Runs on CUDA (fp16) or Apple MPS (fp32; about 5 minutes for a 10 s clip on an
M-series laptop). MuseTalk's own preprocessing (DWPose, S3FD) picks CUDA or
CPU by itself. With neither CUDA nor MPS the service muxes the dubbed audio
instead, unless `LIPSYNC_ALLOW_CPU=1`.
"""

import logging
from collections.abc import Callable
from pathlib import Path

from app.config.models import get_model
from app.repo import device as device_mod
from app.repo import media_ffmpeg as media
from app.repo.face_mask_mediapipe import FaceMasker, blend
from app.repo.model_cache import (
    MUSETALK_DIR,
    check_hf_endpoint,
    import_or_explain,
    musetalk_on_path,
    working_dir,
)
from app.types.dubbing import MUSETALK_MODEL

logger = logging.getLogger(__name__)

LIPSYNC_FPS = 25.0  # MuseTalk is trained on 25 fps video
EXTRA_MARGIN = 10  # v15 extends the face box downward by this many pixels
BATCH_SIZE = 8

StageReport = Callable[[float, str | None], None]


def _counted(report: StageReport, phases: list[tuple[float, float, str]]):
    """A drop-in for MuseTalk's module-level `tqdm` that also reports progress.

    `get_landmark_and_bbox` runs two tqdm loops (read the frames, then detect
    landmarks); each call takes the next `(start, end, label)` phase, so the
    reported fraction only moves forward."""
    calls = iter(phases)

    def wrap(iterable, *_args, **_kwargs):
        start, end, label = next(calls, phases[-1])
        items = list(iterable)
        for k, item in enumerate(items):
            yield item
            report(start + (end - start) * (k + 1) / len(items),
                   f"{label} {k + 1}/{len(items)}")
    return wrap


def lipsync_available(device: str, allow_cpu: bool) -> bool:
    return device in ("cuda", "mps") or allow_cpu


class MuseTalkLipSync:
    model_id = MUSETALK_MODEL

    def __init__(self, device: str):
        self.device = device
        self.spec = get_model(self.model_id)
        self.loads = 0
        self._m: dict | None = None
        self._masker = FaceMasker()

    @property
    def loaded(self) -> bool:
        return self._m is not None

    def load(self) -> None:
        if self._m is not None:
            return
        check_hf_endpoint()
        torch = import_or_explain("torch")
        transformers = import_or_explain("transformers")
        root = musetalk_on_path()

        with working_dir(root):  # preprocessing loads DWPose + S3FD from relative paths
            from musetalk.models.unet import PositionalEncoding, UNet
            from musetalk.models.vae import VAE
            from musetalk.utils import preprocessing
            from musetalk.utils.audio_processor import AudioProcessor
            from musetalk.utils.utils import datagen

        models = MUSETALK_DIR / "models"
        dev = torch.device(self.device)
        fp16 = self.device == "cuda"
        vae = VAE(model_path=str(models / "sd-vae"), use_float16=False)
        unet = UNet(unet_config=str(models / "musetalkV15" / "musetalk.json"),
                    model_path=str(models / "musetalkV15" / "unet.pth"), device=dev)
        pe = PositionalEncoding(d_model=384)
        if fp16:
            pe = pe.half()
            vae.vae = vae.vae.half()
            unet.model = unet.model.half()
        pe = pe.to(dev)
        vae.vae = vae.vae.to(dev)
        unet.model = unet.model.to(dev)
        whisper = transformers.WhisperModel.from_pretrained(str(models / "whisper"))
        whisper = whisper.to(device=dev, dtype=unet.model.dtype).eval()
        whisper.requires_grad_(False)
        self._m = {
            "torch": torch, "vae": vae, "unet": unet, "pe": pe, "whisper": whisper,
            "audio": AudioProcessor(feature_extractor_path=str(models / "whisper")),
            "pre": preprocessing, "datagen": datagen, "dev": dev,
            "timesteps": torch.tensor([0], device=dev),
        }
        self._masker.load()
        self.loads += 1
        logger.info("Loaded MuseTalk 1.5 on %s", self.device)

    def _latents(self, coords, frames, placeholder):
        import cv2

        vae = self._m["vae"]
        latents, last = [], None
        for bbox, frame in zip(coords, frames, strict=True):
            if bbox == placeholder:
                latents.append(last)
                continue
            x1, y1, x2, y2 = bbox
            y2 = min(y2 + EXTRA_MARGIN, frame.shape[0])
            crop = cv2.resize(frame[y1:y2, x1:x2], (256, 256), interpolation=cv2.INTER_LANCZOS4)
            last = vae.get_latents_for_unet(crop)
            latents.append(last)
        first = next((lat for lat in latents if lat is not None), None)
        if first is None:
            raise RuntimeError("no face found in the source video; lip sync needs a visible face")
        return [lat if lat is not None else first for lat in latents]

    def render(self, video_path: Path, audio_path: Path, frames_out: Path, work_dir: Path,
               on_progress: StageReport | None = None) -> float:
        """Write lip-synced frames as `frames_out/%08d.png`; return their fps.

        `on_progress(fraction, detail)` gets the share of this render done:
        face landmarks 0.05..0.45, then generated frames 0.5..1.0."""
        report = on_progress or (lambda _f, _d: None)
        import cv2

        self.load()
        m, torch = self._m, self._m["torch"]
        # MuseTalk's preprocessing runs inside its checkout (working_dir), so a
        # relative work dir (the default DUBBING_WORK_DIR) must be made absolute.
        audio_path, frames_out, work_dir = (p.resolve() for p in (audio_path, frames_out, work_dir))
        frames_in = work_dir / "frames-in"
        media.extract_frames(video_path, frames_in, fps=LIPSYNC_FPS)
        img_list = sorted(str(p) for p in frames_in.glob("*.png"))
        frames_out.mkdir(parents=True, exist_ok=True)
        dtype = m["unet"].model.dtype
        with torch.no_grad():
            feats, librosa_len = m["audio"].get_audio_feature(str(audio_path))
            chunks = m["audio"].get_whisper_chunk(
                feats, m["dev"], dtype, m["whisper"], librosa_len, fps=int(LIPSYNC_FPS),
                audio_padding_length_left=2, audio_padding_length_right=2,
            )
            report(0.05, None)
            pre, original_tqdm = m["pre"], m["pre"].tqdm
            pre.tqdm = _counted(report, [(0.05, 0.1, "reading frame"),
                                          (0.1, 0.45, "face landmarks, frame")])
            try:
                with working_dir(MUSETALK_DIR):
                    coords, frames = pre.get_landmark_and_bbox(img_list, 0)
            finally:
                pre.tqdm = original_tqdm
            placeholder = m["pre"].coord_placeholder
            latents = self._latents(coords, frames, placeholder)
            frames_c, coords_c = frames + frames[::-1], coords + coords[::-1]
            latents_c = latents + latents[::-1]
            gen = m["datagen"](whisper_chunks=chunks, vae_encode_latents=latents_c,
                               batch_size=BATCH_SIZE, delay_frame=0, device=m["dev"])
            report(0.5, None)
            index, total = 0, len(chunks)
            for whisper_batch, latent_batch in gen:
                audio_feat = m["pe"](whisper_batch)
                pred = m["unet"].model(latent_batch.to(dtype=dtype), m["timesteps"],
                                       encoder_hidden_states=audio_feat).sample
                for res in m["vae"].decode_latents(pred):
                    out = self._compose(frames_c, coords_c, placeholder, index, res)
                    cv2.imwrite(str(frames_out / f"{index:08d}.png"), out)
                    index += 1
                report(0.5 + 0.5 * min(index, total) / max(total, 1),
                       f"frame {min(index, total)}/{total}")
        if index == 0:
            raise RuntimeError("MuseTalk produced no frames")
        return LIPSYNC_FPS

    def _compose(self, frames, coords, placeholder, i, res):
        import cv2
        import numpy as np

        bbox = coords[i % len(coords)]
        frame = frames[i % len(frames)].copy()
        if bbox == placeholder:
            return frame
        x1, y1, x2, y2 = bbox
        y2 = min(y2 + EXTRA_MARGIN, frame.shape[0])
        if x2 <= x1 or y2 <= y1:
            return frame
        generated = cv2.resize(np.asarray(res).astype(np.uint8), (x2 - x1, y2 - y1))
        crop = frame[y1:y2, x1:x2]
        frame[y1:y2, x1:x2] = blend(crop, generated, self._masker.lower_face_mask(crop))
        return frame

    def unload(self) -> None:
        self._m = None
        self._masker.close()
        device_mod.release_memory()
