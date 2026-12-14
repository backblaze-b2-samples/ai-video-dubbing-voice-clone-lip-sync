"""Pinned model registry: every weight and code checkout the pipeline loads.

Each entry is pinned to an immutable reference resolved at build time:
a 40-hex commit SHA for Hugging Face repos and GitHub code, or a SHA-256 for
the one file that is only published at a URL (MediaPipe's face landmarker).
Nothing here may say `main`. `tests/test_model_registry.py` asserts the pins,
the license allow-list and the source hosts, so a new model cannot slip in
unreviewed.

`repo` is the id the loading code passes to `from_pretrained` (MeloTTS still
uses legacy ids such as `bert-base-uncased`), `source` is where a human
verifies the license.
"""

from dataclasses import dataclass, field

from app.types.dubbing import MUSETALK_MODEL, TBDUB_MODEL

# Licenses every model must carry. The one exception is below.
ALLOWED_LICENSES = frozenset({"mit", "apache-2.0", "bsd-3-clause"})
# MeloTTS's Spanish text frontend (BETO) is CC-BY-4.0. CC-BY-4.0 permits
# commercial use, so it is accepted, but only for `text-frontend` entries.
TEXT_FRONTEND_EXTRA_LICENSES = frozenset({"cc-by-4.0"})

ROLES = ("model", "text-frontend", "code", "asset")
STAGES = ("transcribe", "translate", "voice", "lipsync")


@dataclass(frozen=True)
class ModelSpec:
    id: str
    stage: str
    role: str
    kind: str  # "hf" (Hugging Face repo), "git" (GitHub code), "url" (sha256-pinned file)
    repo: str
    source: str
    license: str
    revision: str = ""
    sha256: str = ""
    files: tuple[str, ...] = ()
    language: str | None = None
    notes: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)


def _hf(id_, stage, repo, revision, license_, *, role="model", files=(), language=None,
        source=None, notes=""):
    return ModelSpec(
        id=id_, stage=stage, role=role, kind="hf", repo=repo,
        source=f"https://huggingface.co/{source or repo}", license=license_,
        revision=revision, files=tuple(files), language=language, notes=notes,
    )


def _git(id_, stage, repo, revision, license_, notes=""):
    return ModelSpec(
        id=id_, stage=stage, role="code", kind="git", repo=repo,
        source=f"https://github.com/{repo}", license=license_, revision=revision, notes=notes,
    )


_MELO = {
    "en": ("English", "bb4fb7346d566d277ba8c8c7dbfdf6786139b8ef"),
    "es": ("Spanish", "dbb5496df39d11a66c1d5f5a9ca357c3c9fb95fb"),
    "fr": ("French", "1e9bf590262392d8bffb679b0a3b0c16b0f9fdaf"),
    "zh": ("Chinese", "af5d207a364ea4208c6f589c89f57f88414bdd16"),
    "ja": ("Japanese", "367f8795464b531b4e97c1515bddfc1243e60891"),
    "ko": ("Korean", "0207e5adfc90129a51b6b03d89be6d84360ed323"),
}

REGISTRY: tuple[ModelSpec, ...] = (
    _hf("whisper-large-v3-turbo", "transcribe", "openai/whisper-large-v3-turbo",
        "41f01f3fe87f28c78e2fbf8b568835947dd65ed9", "mit"),
    _hf("madlad400-3b-mt", "translate", "google/madlad400-3b-mt",
        "fa184c675da0b5c9e1c8694fccd4e12e2d422094", "apache-2.0"),
    _hf("m2m100-1.2b", "translate", "facebook/m2m100_1.2B",
        "7b36184180524c1a1bbfa37f120a608046250b98", "mit"),
    *(
        _hf(f"melotts-{lang}", "voice", f"myshell-ai/MeloTTS-{name}", sha, "mit",
            files=("config.json", "checkpoint.pth"), language=lang)
        for lang, (name, sha) in _MELO.items()
    ),
    _git("melotts-code", "voice", "myshell-ai/MeloTTS",
         "209145371cff8fc3bd60d7be902ea69cbdb7965a", "mit"),
    _hf("openvoice-v2", "voice", "myshell-ai/OpenVoiceV2",
        "f36e7edfe1684461a8343844af60babc2efbb727", "mit",
        files=("converter/config.json", "converter/checkpoint.pth",
               *(f"base_speakers/ses/{s}.pth" for s in ("en-us", "es", "fr", "zh", "jp", "kr")))),
    _git("openvoice-code", "voice", "myshell-ai/OpenVoice",
         "74a1d147b17a8c3092dd5430504bd83ef6c7eb23", "mit"),
    # MeloTTS text frontends: BERT models MeloTTS loads by itself. Its
    # cleaner imports every language module at load time, so all of these
    # tokenizers are fetched (from the pinned local cache) whatever the target.
    _hf("bert-en", "voice", "bert-base-uncased", "86b5e0934494bd15c9632b12f734a8a67f723594",
        "apache-2.0", role="text-frontend", language="en", source="google-bert/bert-base-uncased"),
    _hf("bert-es", "voice", "dccuchile/bert-base-spanish-wwm-uncased",
        "d1c9c4565c9d6731e57ed7f027b802697bad861e", "cc-by-4.0", role="text-frontend",
        language="es",
        notes="BETO. License from github.com/dccuchile/beto (CC BY 4.0, with a training-data "
              "disclaimer quoted in the README); the Hub card declares none."),
    _hf("bert-fr", "voice", "dbmdz/bert-base-french-europeana-cased",
        "b895c3cf291f7bf4c15639078a6bee0b3e272c5b", "mit", role="text-frontend", language="fr"),
    _hf("bert-zh", "voice", "hfl/chinese-roberta-wwm-ext-large",
        "a25cc9e05974bd9687e528edd516f2cfdb3f5db9", "apache-2.0", role="text-frontend",
        language="zh"),
    _hf("bert-multilingual", "voice", "bert-base-multilingual-uncased",
        "7cbf9a625e29989f6b9c6c2fa68234c304f7e38f", "apache-2.0", role="text-frontend",
        language="zh", source="google-bert/bert-base-multilingual-uncased"),
    _hf("bert-ja", "voice", "tohoku-nlp/bert-base-japanese-v3",
        "65243d6e5629b969c77309f217bd7b1a79d43c7e", "apache-2.0", role="text-frontend",
        language="ja"),
    _hf("bert-ko", "voice", "kykim/bert-kor-base", "1779cc0982ada0216dd6de0dd4e86fb78201926d",
        "apache-2.0", role="text-frontend", language="ko",
        notes="License from the upstream repository github.com/kiyoungkim1/LMkor "
              "(Apache-2.0); the Hub card declares none."),
    _git("tbdub-code", "lipsync", "TaoLiveAIGC/TBDub",
         "19e18e4ba8e2a19e6716cb38110ee2de1dae9bb3", "apache-2.0"),
    _hf(TBDUB_MODEL, "lipsync", "TaoLiveAIGC/TBDub",
        "b1ac43698859d35bca475301834be9d6133472e2", "apache-2.0",
        files=("tbdub_student.safetensors", "null_prompt_emb.pt", "config.json")),
    _hf("tbdub-wan-vae", "lipsync", "KlingTeam/X-Dub",
        "c84e9612b7c1160f06ea609882e12efd83cacbbe", "apache-2.0",
        files=("Wan2.2_VAE.safetensors",)),
    _hf("tbdub-hubert-large", "lipsync", "facebook/hubert-large-ll60k",
        "ff022d095678a2995f3c49bab18a96a9e553f782", "apache-2.0",
        files=("config.json", "preprocessor_config.json", "pytorch_model.bin")),
    _hf(MUSETALK_MODEL, "lipsync", "TMElyralab/MuseTalk",
        "c9ac4cdcedcae22c186fbbf67261961e246c4760", "mit",
        files=("musetalkV15/unet.pth", "musetalkV15/musetalk.json"),
        notes="Weights released for any purpose, including commercial use."),
    _git("musetalk-code", "lipsync", "TMElyralab/MuseTalk",
         "2536eaf06b85f775d8e04b7fd81bf6699155a58d", "mit",
         notes="Cloned to services/api/.vendor/MuseTalk; download_weights.sh is never run."),
    _hf("sd-vae-ft-mse", "lipsync", "stabilityai/sd-vae-ft-mse",
        "31f26fdeee1355a5c34592e401dd41e45d25a493", "mit",
        files=("config.json", "diffusion_pytorch_model.safetensors")),
    _hf("whisper-tiny", "lipsync", "openai/whisper-tiny",
        "169d4a4341b33bc18d8881c4b69c2e104e1cc0af", "apache-2.0",
        files=("config.json", "pytorch_model.bin", "preprocessor_config.json")),
    _hf("dwpose", "lipsync", "yzd-v/DWPose", "1a7144101628d69ee7a3768d1ee3a094070dc388",
        "apache-2.0", files=("dw-ll_ucoco_384.pth",)),
    _git("s3fd", "lipsync", "1adrianb/face-alignment",
         "c94dd024b1f5410ef160ff82a8423141e2bbb6b4", "bsd-3-clause",
         notes="face-alignment v1.4.1. Its S3FD weights are fetched from the author's host "
               "and checked against the sha256 prefix in the file name (619a316812)."),
    ModelSpec(
        id="mediapipe-face-landmarker", stage="lipsync", role="asset", kind="url",
        repo="mediapipe-models/face_landmarker",
        source="https://storage.googleapis.com/mediapipe-models/face_landmarker/"
               "face_landmarker/float16/1/face_landmarker.task",
        license="apache-2.0",
        sha256="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
        files=("face_landmarker.task",),
        notes="Replaces MuseTalk's face parser (no declared license) for the blend mask.",
    ),
)

S3FD_WEIGHTS_URL = "https://www.adrianbulat.com/downloads/python-fan/s3fd-619a316812.pth"
S3FD_SHA256_PREFIX = "619a316812"

# Target languages: what both translators and MeloTTS cover.
TARGET_LANGUAGES: tuple[str, ...] = ("en", "es", "fr", "zh", "ja", "ko")
LANGUAGE_LABELS = {
    "en": "English", "es": "Spanish", "fr": "French",
    "zh": "Chinese", "ja": "Japanese", "ko": "Korean",
}
MELO_LANGUAGE = {"en": "EN", "es": "ES", "fr": "FR", "zh": "ZH", "ja": "JP", "ko": "KR"}
MELO_SPEAKER = {"en": "EN-US", "es": "ES", "fr": "FR", "zh": "ZH", "ja": "JP", "ko": "KR"}
BASE_SPEAKER_SE = {"en": "en-us", "es": "es", "fr": "fr", "zh": "zh", "ja": "jp", "ko": "kr"}

TRANSLATORS: tuple[str, ...] = ("madlad400-3b-mt", "m2m100-1.2b")
ASR_MODEL = "whisper-large-v3-turbo"
VOICE_MODEL = "openvoice-v2"

_BY_ID = {spec.id: spec for spec in REGISTRY}


def get_model(model_id: str) -> ModelSpec:
    try:
        return _BY_ID[model_id]
    except KeyError:
        raise KeyError(f"unknown model id {model_id!r}") from None


def text_frontends() -> list[ModelSpec]:
    return [spec for spec in REGISTRY if spec.role == "text-frontend"]


def models_for_stage(stage: str) -> list[ModelSpec]:
    return [spec for spec in REGISTRY if spec.stage == stage]


def license_allowed(spec: ModelSpec) -> bool:
    if spec.license in ALLOWED_LICENSES:
        return True
    return spec.role == "text-frontend" and spec.license in TEXT_FRONTEND_EXTRA_LICENSES
