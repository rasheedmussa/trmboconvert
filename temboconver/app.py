from __future__ import annotations

import queue
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from .converter import BatchConverter
from .formatting import format_bytes
from .models import COMPRESSION_PROFILES, ConversionSummary, VideoFile, VideoStatus
from .video_tools import FFmpegError, check_ffmpeg_ready, discover_videos


class TemboConverApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("TemboConver")
        self.geometry("1120x720")
        self.minsize(980, 640)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.input_folder: Path | None = None
        self.output_folder: Path | None = None
        self.videos: list[VideoFile] = []
        self.converter: BatchConverter | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()

        self.mode_var = ctk.StringVar(value="Balanced")
        self.input_var = ctk.StringVar(value="No input folder selected")
        self.output_var = ctk.StringVar(value="No output folder selected")
        self.status_var = ctk.StringVar(value="Ready")
        self.summary_var = ctk.StringVar(value=self._empty_summary_text())

        self._build_ui()
        self.after(120, self._poll_events)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="#0f766e", corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text="TemboConver",
            text_color="white",
            font=ctk.CTkFont(size=30, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="w", padx=28, pady=(20, 2))

        subtitle = ctk.CTkLabel(
            header,
            text="Batch video compression for Windows",
            text_color="#d1faf5",
            font=ctk.CTkFont(size=14),
        )
        subtitle.grid(row=1, column=0, sticky="w", padx=30, pady=(0, 20))

        body = ctk.CTkFrame(self, fg_color="#f5f7fb", corner_radius=0)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        controls = ctk.CTkFrame(body, fg_color="transparent")
        controls.grid(row=0, column=0, sticky="ew", padx=24, pady=(22, 12))
        controls.grid_columnconfigure(1, weight=1)
        controls.grid_columnconfigure(3, weight=1)

        input_button = ctk.CTkButton(
            controls,
            text="Select Input Folder",
            command=self._select_input_folder,
            height=40,
            fg_color="#0f766e",
            hover_color="#115e59",
        )
        input_button.grid(row=0, column=0, sticky="w", padx=(0, 10))

        input_label = ctk.CTkLabel(
            controls,
            textvariable=self.input_var,
            anchor="w",
            text_color="#334155",
        )
        input_label.grid(row=0, column=1, sticky="ew", padx=(0, 18))

        output_button = ctk.CTkButton(
            controls,
            text="Select Output Folder",
            command=self._select_output_folder,
            height=40,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
        )
        output_button.grid(row=0, column=2, sticky="w", padx=(0, 10))

        output_label = ctk.CTkLabel(
            controls,
            textvariable=self.output_var,
            anchor="w",
            text_color="#334155",
        )
        output_label.grid(row=0, column=3, sticky="ew")

        main = ctk.CTkFrame(body, fg_color="transparent")
        main.grid(row=1, column=0, sticky="nsew", padx=24, pady=8)
        main.grid_columnconfigure(0, weight=4)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(0, weight=3)
        main.grid_rowconfigure(1, weight=1)

        table_wrap = ctk.CTkFrame(main, fg_color="white", corner_radius=8)
        table_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        table_wrap.grid_rowconfigure(1, weight=1)
        table_wrap.grid_columnconfigure(0, weight=1)

        table_title = ctk.CTkLabel(
            table_wrap,
            text="Video List",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#111827",
        )
        table_title.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        self.tree = ttk.Treeview(
            table_wrap,
            columns=("size", "resolution", "duration", "status"),
            show="tree headings",
            selectmode="browse",
        )
        self.tree.heading("#0", text="File Name")
        self.tree.heading("size", text="Size")
        self.tree.heading("resolution", text="Resolution")
        self.tree.heading("duration", text="Duration")
        self.tree.heading("status", text="Status")
        self.tree.column("#0", width=360, minwidth=260)
        self.tree.column("size", width=110, anchor="center")
        self.tree.column("resolution", width=110, anchor="center")
        self.tree.column("duration", width=100, anchor="center")
        self.tree.column("status", width=110, anchor="center")
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(16, 0), pady=(0, 16))

        scrollbar = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=1, column=1, sticky="ns", pady=(0, 16), padx=(0, 16))

        panel = ctk.CTkFrame(main, fg_color="white", corner_radius=8)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)

        mode_label = ctk.CTkLabel(
            panel,
            text="Compression Mode",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#111827",
        )
        mode_label.grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        self.mode_menu = ctk.CTkOptionMenu(
            panel,
            values=list(COMPRESSION_PROFILES.keys()),
            variable=self.mode_var,
            height=38,
        )
        self.mode_menu.grid(row=1, column=0, sticky="ew", padx=18)

        self.start_button = ctk.CTkButton(
            panel,
            text="Start Conversion",
            command=self._start_conversion,
            height=44,
            fg_color="#16a34a",
            hover_color="#15803d",
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        self.start_button.grid(row=2, column=0, sticky="ew", padx=18, pady=(18, 10))

        self.progress = ctk.CTkProgressBar(panel, height=14)
        self.progress.set(0)
        self.progress.grid(row=3, column=0, sticky="ew", padx=18, pady=(8, 4))

        status = ctk.CTkLabel(
            panel,
            textvariable=self.status_var,
            text_color="#475569",
            anchor="w",
        )
        status.grid(row=4, column=0, sticky="ew", padx=18, pady=(4, 18))

        summary_title = ctk.CTkLabel(
            panel,
            text="Summary",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#111827",
        )
        summary_title.grid(row=5, column=0, sticky="w", padx=18, pady=(10, 8))

        summary = ctk.CTkLabel(
            panel,
            textvariable=self.summary_var,
            justify="left",
            anchor="nw",
            text_color="#334155",
        )
        summary.grid(row=6, column=0, sticky="nsew", padx=18, pady=(0, 18))

        log_wrap = ctk.CTkFrame(main, fg_color="white", corner_radius=8)
        log_wrap.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(16, 0))
        log_wrap.grid_columnconfigure(0, weight=1)
        log_wrap.grid_rowconfigure(1, weight=1)

        log_title = ctk.CTkLabel(
            log_wrap,
            text="Log",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#111827",
        )
        log_title.grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))

        self.log_box = ctk.CTkTextbox(
            log_wrap,
            height=110,
            fg_color="#f8fafc",
            text_color="#1f2937",
            border_width=1,
            border_color="#e2e8f0",
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 14))
        self.log_box.insert("end", "Ready.\n")
        self.log_box.configure(state="disabled")

        self._style_tree()

    def _style_tree(self) -> None:
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Treeview",
            background="white",
            foreground="#1f2937",
            fieldbackground="white",
            rowheight=34,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#eef2f7",
            foreground="#0f172a",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Treeview", background=[("selected", "#ccfbf1")])

    def _select_input_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select folder containing videos")
        if not folder:
            return

        self.input_folder = Path(folder)
        self.input_var.set(str(self.input_folder))
        self.status_var.set("Scanning videos...")
        self.update_idletasks()

        try:
            self.videos = discover_videos(self.input_folder)
        except OSError as exc:
            messagebox.showerror("TemboConver", f"Could not read input folder:\n{exc}")
            self.status_var.set("Ready")
            return

        self._refresh_table()
        self.progress.set(0)
        self.summary_var.set(self._empty_summary_text())
        self.status_var.set(f"Found {len(self.videos)} video(s).")
        self._append_log(f"Found {len(self.videos)} video(s) in {self.input_folder}.")

    def _select_output_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select output folder")
        if not folder:
            return
        self.output_folder = Path(folder)
        self.output_var.set(str(self.output_folder))

    def _start_conversion(self) -> None:
        if self.converter and self.converter.is_running:
            messagebox.showinfo("TemboConver", "Conversion is already running.")
            return
        if not self.videos:
            messagebox.showwarning("TemboConver", "Please select an input folder with videos.")
            return
        if self.output_folder is None:
            messagebox.showwarning("TemboConver", "Please select an output folder.")
            return
        if self.input_folder and self.input_folder.resolve() == self.output_folder.resolve():
            messagebox.showwarning(
                "TemboConver",
                "Please choose a different output folder to protect original videos.",
            )
            return

        try:
            check_ffmpeg_ready()
        except FFmpegError as exc:
            message = str(exc)
            self.status_var.set("FFmpeg is not ready.")
            self._append_log(message)
            messagebox.showerror(
                "TemboConver - FFmpeg Missing",
                f"{message}\n\nInstall FFmpeg, add it to PATH, or place ffmpeg.exe and "
                "ffprobe.exe next to TemboConver.exe / main.py.",
            )
            return

        for video in self.videos:
            video.status = VideoStatus.WAITING
            video.output_path = None
            video.output_size_bytes = 0
            video.error = ""
        self._refresh_table()
        self.progress.set(0)
        self.summary_var.set(self._empty_summary_text())
        self.status_var.set("Starting conversion...")
        self._append_log(f"Starting conversion using {self.mode_var.get()} mode.")
        self.start_button.configure(state="disabled")

        profile = COMPRESSION_PROFILES[self.mode_var.get()]
        self.converter = BatchConverter(
            videos=self.videos,
            output_folder=self.output_folder,
            profile=profile,
            callback=lambda event, payload: self.events.put((event, payload)),
        )
        self.converter.start()

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                if event == "video_status" and isinstance(payload, VideoFile):
                    self._update_video_row(payload)
                elif event == "progress" and isinstance(payload, float):
                    self.progress.set(payload)
                elif event == "summary" and isinstance(payload, ConversionSummary):
                    self.summary_var.set(self._summary_text(payload))
                    self.start_button.configure(state="normal")
                elif event == "message":
                    self.status_var.set(str(payload))
                    self._append_log(str(payload))
        except queue.Empty:
            pass
        self.after(120, self._poll_events)

    def _refresh_table(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for index, video in enumerate(self.videos):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                text=video.name,
                values=(
                    format_bytes(video.size_bytes),
                    video.resolution,
                    video.duration_label,
                    video.status.value,
                ),
            )

    def _update_video_row(self, video: VideoFile) -> None:
        try:
            index = self.videos.index(video)
        except ValueError:
            return
        self.tree.item(
            str(index),
            values=(
                format_bytes(video.size_bytes),
                video.resolution,
                video.duration_label,
                video.status.value,
            ),
        )
        if video.status == VideoStatus.FAILED and video.error:
            self._append_log(f"Failed: {video.name} - {video.error}")
        elif video.status == VideoStatus.DONE:
            self._append_log(f"Done: {video.name} -> {video.output_path.name if video.output_path else 'output'}")

    def _empty_summary_text(self) -> str:
        return (
            "Successful: 0\n"
            "Failed: 0\n"
            "Total before: 0 B\n"
            "Total after: 0 B\n"
            "Reduced by: 0 B (0.00%)"
        )

    def _summary_text(self, summary: ConversionSummary) -> str:
        return (
            f"Successful: {summary.successful}\n"
            f"Failed: {summary.failed}\n"
            f"Total before: {format_bytes(summary.total_before_bytes)}\n"
            f"Total after: {format_bytes(summary.total_after_bytes)}\n"
            f"Reduced by: {format_bytes(summary.saved_bytes)} "
            f"({summary.saved_percent:.2f}%)"
        )

    def _append_log(self, text: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"{text}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")


def run() -> None:
    app = TemboConverApp()
    app.mainloop()
