"""Audio validation, MIME normalization, codec mapping, and duration detection."""

from pathlib import Path
import shutil
import subprocess
import wave
from typing import Optional, Tuple

from mutagen import File as MutagenFile


# Normalized MIME -> (default extension, Sarvam batch input_audio_codec, sync multipart mime)
SUPPORTED_AUDIO_FORMATS = {
    "audio/aac": (".aac", "aac", "audio/aac"),
    "audio/x-aac": (".aac", "x-aac", "audio/aac"),
    "audio/wav": (".wav", "wav", "audio/wav"),
    "audio/x-wav": (".wav", "x-wav", "audio/wav"),
    "audio/wave": (".wav", "wave", "audio/wav"),
    "audio/mpeg": (".mp3", "mp3", "audio/mpeg"),
    "audio/mp3": (".mp3", "mp3", "audio/mpeg"),
    "audio/webm": (".webm", "webm", "audio/webm"),
    "video/webm": (".webm", "webm", "audio/webm"),  # Some browsers label MediaRecorder webm as video/webm
    "audio/ogg": (".ogg", "ogg", "audio/ogg"),
    "audio/opus": (".opus", "opus", "audio/opus"),
    "audio/mp4": (".m4a", "mp4", "audio/mp4"),
    "audio/x-m4a": (".m4a", "x-m4a", "audio/mp4"),
    "audio/m4a": (".m4a", "x-m4a", "audio/mp4"),
    "audio/flac": (".flac", "flac", "audio/flac"),
    "audio/amr": (".amr", "amr", "audio/amr"),
}

EXTENSION_TO_MIME = {
    ".aac": "audio/aac",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".mp4": "audio/mp4",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".amr": "audio/amr",
}


class AudioValidationError(ValueError):
    """Raised when uploaded audio fails format, size, or integrity validation."""


def normalize_mime_type(content_type: Optional[str], filename: Optional[str] = None) -> str:
    """Strip codec parameters (e.g. 'audio/webm;codecs=opus' -> 'audio/webm') and validate."""
    raw = (content_type or "").split(";")[0].strip().lower()
    if raw in SUPPORTED_AUDIO_FORMATS:
        return "audio/webm" if raw == "video/webm" else raw

    if filename:
        ext = Path(filename).suffix.lower()
        if ext in EXTENSION_TO_MIME:
            return EXTENSION_TO_MIME[ext]

    raise AudioValidationError(
        f"Unsupported audio format '{content_type or 'unknown'}'. "
        "Supported formats: AAC, WAV, MP3, WebM, OGG/Opus, MP4/M4A, FLAC."
    )


def get_audio_format_info(mime_type: str) -> Tuple[str, str, str]:
    """Return (extension, sarvam_batch_codec, sync_multipart_mime)."""
    norm = normalize_mime_type(mime_type)
    return SUPPORTED_AUDIO_FORMATS[norm]


def validate_audio_bytes(data: bytes, max_bytes: int) -> None:
    """Validate audio payload size and basic non-empty content."""
    if not data or len(data) < 64:
        raise AudioValidationError("Audio recording is empty or too short to transcribe.")
    if len(data) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise AudioValidationError(f"Audio file exceeds the maximum allowed size of {max_mb} MB.")


def detect_audio_duration_seconds(file_path: Path) -> Optional[float]:
    """
    Detect audio duration in seconds using stdlib wave, mutagen, or ffprobe if available.
    Returns None if the container does not expose duration metadata (e.g., streaming MediaRecorder WebM).
    """
    # 1. Try WAV directly
    if file_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(file_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return round(frames / float(rate), 2)
        except Exception:
            pass

    # 2. Try Mutagen (handles AAC/ADTS, MP3, MP4/M4A, OGG, FLAC, Opus)
    try:
        audio = MutagenFile(str(file_path))
        if audio is not None and getattr(audio, "info", None) and getattr(audio.info, "length", None):
            length = float(audio.info.length)
            if length > 0:
                return round(length, 2)
    except Exception:
        pass

    # 3. Try ffprobe if installed on the host
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(file_path),
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                val = float(proc.stdout.strip())
                if val > 0:
                    return round(val, 2)
        except Exception:
            pass

    return None


def safe_audio_filename(meeting_id: str, original_filename: Optional[str], mime_type: str) -> str:
    ext, _, _ = get_audio_format_info(mime_type)
    return f"meeting_{meeting_id}{ext}"
