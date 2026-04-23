from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

from .models import CompressionProfile, VideoFile

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".wmv",
    ".flv",
    ".webm",
    ".m4v",
    ".mpeg",
    ".mpg",
    ".3gp",
}

TIME_PATTERN = re.compile(r"time=(\d{2}):(\d{2}):(\d{2}(?:\.\d+)?)")


class FFmpegError(RuntimeError):
    pass


def check_ffmpeg_ready() -> None:
    ffmpeg = _tool_path("ffmpeg")
    ffprobe = _tool_path("ffprobe")

    for tool in (ffmpeg, ffprobe):
        completed = subprocess.run(
            [tool, "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_windows_no_console_flag(),
        )
        if completed.returncode != 0:
            message = completed.stderr.strip() or completed.stdout.strip()
            raise FFmpegError(f"{Path(tool).name} is installed but could not run. {message}")


def discover_videos(folder: Path) -> list[VideoFile]:
    videos: list[VideoFile] = []
    for item in sorted(folder.iterdir(), key=lambda path: path.name.lower()):
        if item.is_file() and item.suffix.lower() in VIDEO_EXTENSIONS:
            stat = item.stat()
            video = VideoFile(source_path=item, size_bytes=stat.st_size)
            try:
                enrich_video_metadata(video)
            except FFmpegError as exc:
                video.error = str(exc)
            videos.append(video)
    return videos


def enrich_video_metadata(video: VideoFile) -> None:
    command = [
        _tool_path("ffprobe"),
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video.source_path),
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_windows_no_console_flag(),
    )
    if completed.returncode != 0:
        message = completed.stderr.strip() or "Could not read video metadata."
        raise FFmpegError(message)

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise FFmpegError("FFprobe returned invalid metadata.") from exc

    format_info = payload.get("format", {})
    duration = format_info.get("duration")
    if duration:
        try:
            video.duration_seconds = float(duration)
        except ValueError:
            video.duration_seconds = None

    stream = next(
        (item for item in payload.get("streams", []) if item.get("codec_type") == "video"),
        None,
    )
    if stream:
        video.width = _safe_int(stream.get("width"))
        video.height = _safe_int(stream.get("height"))


def convert_video(
    source: Path,
    destination: Path,
    profile: CompressionProfile,
    duration_seconds: float | None,
    progress_callback: Callable[[float], None],
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        _tool_path("ffmpeg"),
        "-hide_banner",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-map",
        "0:a?",
        "-c:v",
        profile.codec,
        "-preset",
        profile.preset,
        "-crf",
        str(profile.crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        profile.audio_bitrate,
        "-movflags",
        "+faststart",
        str(destination),
    ]

    process = subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_windows_no_console_flag(),
    )

    last_progress = 0.0
    error_lines: list[str] = []
    assert process.stderr is not None
    for line in process.stderr:
        stripped = line.strip()
        if stripped:
            error_lines.append(stripped)
            error_lines = error_lines[-12:]
        progress = _progress_from_line(line, duration_seconds)
        if progress is not None and progress >= last_progress:
            last_progress = progress
            progress_callback(progress)

    return_code = process.wait()
    if return_code != 0:
        details = " ".join(error_lines[-4:]) if error_lines else "No error details returned."
        raise FFmpegError(f"FFmpeg failed with exit code {return_code}. {details}")

    if not destination.exists() or destination.stat().st_size == 0:
        raise FFmpegError("FFmpeg finished but no output video was created.")

    progress_callback(1.0)


def _progress_from_line(line: str, duration_seconds: float | None) -> float | None:
    if not duration_seconds or duration_seconds <= 0:
        return None
    match = TIME_PATTERN.search(line)
    if not match:
        return None
    hours = int(match.group(1))
    minutes = int(match.group(2))
    seconds = float(match.group(3))
    current = hours * 3600 + minutes * 60 + seconds
    return min(1.0, max(0.0, current / duration_seconds))


def _safe_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _windows_no_console_flag() -> int:
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        return subprocess.CREATE_NO_WINDOW
    return 0


def _tool_path(name: str) -> str:
    executable = f"{name}.exe" if sys.platform.startswith("win") else name
    candidates = [
        _app_base_path() / executable,
        _app_base_path() / "bin" / executable,
    ]

    bundled_base = getattr(sys, "_MEIPASS", None)
    if bundled_base:
        candidates.extend(
            [
                Path(bundled_base) / executable,
                Path(bundled_base) / "bin" / executable,
            ]
        )

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    found = shutil.which(executable) or shutil.which(name)
    if found:
        return found

    raise FFmpegError(
        f"{executable} was not found. Install FFmpeg and add it to PATH, "
        "or place ffmpeg.exe and ffprobe.exe next to TemboConver.exe."
    )


def _app_base_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]
