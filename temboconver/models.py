from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class VideoStatus(str, Enum):
    WAITING = "Waiting"
    PROCESSING = "Processing"
    DONE = "Done"
    FAILED = "Failed"


@dataclass
class VideoFile:
    source_path: Path
    size_bytes: int
    duration_seconds: float | None = None
    width: int | None = None
    height: int | None = None
    status: VideoStatus = VideoStatus.WAITING
    output_path: Path | None = None
    output_size_bytes: int = 0
    error: str = ""

    @property
    def name(self) -> str:
        return self.source_path.name

    @property
    def resolution(self) -> str:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return "Unknown"

    @property
    def duration_label(self) -> str:
        if self.duration_seconds is None:
            return "Unknown"
        total = max(0, int(self.duration_seconds))
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"


@dataclass(frozen=True)
class CompressionProfile:
    label: str
    crf: int
    preset: str
    codec: str = "libx264"
    audio_bitrate: str = "128k"


COMPRESSION_PROFILES: dict[str, CompressionProfile] = {
    "High Quality": CompressionProfile(
        label="High Quality",
        crf=20,
        preset="medium",
        audio_bitrate="160k",
    ),
    "Balanced": CompressionProfile(
        label="Balanced",
        crf=24,
        preset="medium",
        audio_bitrate="128k",
    ),
    "Small Size": CompressionProfile(
        label="Small Size",
        crf=29,
        preset="slow",
        audio_bitrate="96k",
    ),
}


@dataclass
class ConversionSummary:
    successful: int = 0
    failed: int = 0
    total_before_bytes: int = 0
    total_after_bytes: int = 0

    @property
    def saved_bytes(self) -> int:
        return max(0, self.total_before_bytes - self.total_after_bytes)

    @property
    def saved_percent(self) -> float:
        if self.total_before_bytes <= 0:
            return 0.0
        return (self.saved_bytes / self.total_before_bytes) * 100
