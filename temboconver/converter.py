from __future__ import annotations

from pathlib import Path
from threading import Event, Thread
from typing import Callable

from .models import CompressionProfile, ConversionSummary, VideoFile, VideoStatus
from .video_tools import FFmpegError, convert_video

ProgressCallback = Callable[[str, object], None]


class BatchConverter:
    def __init__(
        self,
        videos: list[VideoFile],
        output_folder: Path,
        profile: CompressionProfile,
        callback: ProgressCallback,
    ) -> None:
        self.videos = videos
        self.output_folder = output_folder
        self.profile = profile
        self.callback = callback
        self._stop_event = Event()
        self._thread: Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.is_running:
            return
        self._thread = Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _run(self) -> None:
        summary = ConversionSummary(
            total_before_bytes=sum(video.size_bytes for video in self.videos)
        )

        total = len(self.videos)
        for index, video in enumerate(self.videos, start=1):
            if self._stop_event.is_set():
                break

            video.status = VideoStatus.PROCESSING
            destination = self.output_folder / f"{index}.mp4"
            video.output_path = destination
            self.callback("video_status", video)
            self.callback("message", f"Processing {video.name}")

            def file_progress(value: float, current_index: int = index) -> None:
                overall = ((current_index - 1) + value) / total if total else 0
                self.callback("progress", overall)

            try:
                convert_video(
                    video.source_path,
                    destination,
                    self.profile,
                    video.duration_seconds,
                    file_progress,
                )
                video.output_size_bytes = destination.stat().st_size
                video.status = VideoStatus.DONE
                video.error = ""
                summary.successful += 1
                summary.total_after_bytes += video.output_size_bytes
            except FFmpegError as exc:
                _remove_partial_output(destination)
                video.status = VideoStatus.FAILED
                video.error = str(exc)
                summary.failed += 1
            except OSError as exc:
                _remove_partial_output(destination)
                video.status = VideoStatus.FAILED
                video.error = str(exc)
                summary.failed += 1

            self.callback("video_status", video)

        self.callback("progress", 1.0 if total else 0.0)
        self.callback("summary", summary)
        self.callback("message", "Conversion finished.")


def _remove_partial_output(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
