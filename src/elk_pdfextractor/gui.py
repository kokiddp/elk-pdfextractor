from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import BooleanVar, IntVar, StringVar, Text, Tk, filedialog, font, messagebox
from tkinter import ttk

from .converter import (
    ConversionOptions,
    ConversionSummary,
    SUPPORTED_FORMATS,
    convert_pdfs,
    get_pdf_page_count,
)


FORMAT_LABELS = {format_def.label: key for key, format_def in SUPPORTED_FORMATS.items()}
FORMAT_KEYS = {key: format_def.label for key, format_def in SUPPORTED_FORMATS.items()}


class PdfExtractorApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.colors = _configure_style(root)
        self.root.title("ELK PDF Extractor")
        self.root.geometry("1060x720")
        self.root.minsize(900, 620)

        self.pdf_paths: list[Path] = []
        self.page_counts: dict[Path, int] = {}
        self.worker: threading.Thread | None = None
        self.cancel_event = threading.Event()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.is_running = False

        self.format_var = StringVar(value=FORMAT_KEYS["jpeg"])
        self.page_mode_var = StringVar(value="all")
        self.output_dir_var = StringVar(value=str(_default_output_dir()))
        self.dpi_var = IntVar(value=200)
        self.quality_var = IntVar(value=90)
        self.quality_value_var = StringVar(value="90")
        self.overwrite_var = BooleanVar(value=False)
        self.status_var = StringVar(value="Ready.")
        self.header_stats_var = StringVar(value="0 files")
        self.file_count_var = StringVar(value="0")
        self.page_count_var = StringVar(value="0")
        self.export_count_var = StringVar(value="0")
        self.output_format_var = StringVar(value="JPEG")

        self._build_ui()
        self._bind_events()
        self._update_quality_state()
        self._update_estimates()
        self._update_action_state()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = ttk.Frame(self.root, style="Header.TFrame", padding=(22, 18, 22, 16))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        ttk.Label(header, text="ELK PDF Extractor", style="HeaderTitle.TLabel").grid(
            row=0,
            column=0,
            sticky="w",
        )
        ttk.Label(header, textvariable=self.header_stats_var, style="HeaderStats.TLabel").grid(
            row=0,
            column=1,
            sticky="e",
        )

        content = ttk.PanedWindow(self.root, orient="horizontal")
        content.grid(row=1, column=0, sticky="nsew", padx=18, pady=18)

        files_panel = ttk.Frame(content, style="Panel.TFrame", padding=16)
        files_panel.columnconfigure(0, weight=1)
        files_panel.rowconfigure(2, weight=1)
        content.add(files_panel, weight=3)

        files_header = ttk.Frame(files_panel, style="Panel.TFrame")
        files_header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        files_header.columnconfigure(0, weight=1)
        ttk.Label(files_header, text="Files", style="SectionTitle.TLabel").grid(row=0, column=0, sticky="w")

        file_actions = ttk.Frame(files_header, style="Panel.TFrame")
        file_actions.grid(row=0, column=1, sticky="e")
        self.add_button = ttk.Button(file_actions, text="Add PDFs", command=self._add_pdfs)
        self.add_button.grid(row=0, column=0, padx=(0, 8))
        self.remove_button = ttk.Button(file_actions, text="Remove", command=self._remove_selected)
        self.remove_button.grid(row=0, column=1, padx=(0, 8))
        self.clear_button = ttk.Button(file_actions, text="Clear", command=self._clear_pdfs)
        self.clear_button.grid(row=0, column=2)

        metrics = ttk.Frame(files_panel, style="Panel.TFrame")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        metrics.columnconfigure((0, 1, 2), weight=1, uniform="metric")
        self._add_metric(metrics, 0, "Files", self.file_count_var)
        self._add_metric(metrics, 1, "Pages", self.page_count_var)
        self._add_metric(metrics, 2, "Images", self.export_count_var)

        tree_frame = ttk.Frame(files_panel, style="Panel.TFrame")
        tree_frame.grid(row=2, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        self.file_tree = ttk.Treeview(
            tree_frame,
            columns=("name", "pages", "folder"),
            show="headings",
            selectmode="extended",
            style="File.Treeview",
        )
        self.file_tree.heading("name", text="File")
        self.file_tree.heading("pages", text="Pages")
        self.file_tree.heading("folder", text="Folder")
        self.file_tree.column("name", width=260, minwidth=160, anchor="w")
        self.file_tree.column("pages", width=78, minwidth=60, anchor="center", stretch=False)
        self.file_tree.column("folder", width=340, minwidth=180, anchor="w")
        self.file_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.file_tree.yview)
        tree_scroll.grid(row=0, column=1, sticky="ns")
        self.file_tree.configure(yscrollcommand=tree_scroll.set)
        self.file_tree.tag_configure("odd", background=self.colors["panel"])
        self.file_tree.tag_configure("even", background=self.colors["row_alt"])

        options_panel = ttk.Frame(content, style="Panel.TFrame", padding=16)
        options_panel.columnconfigure(0, weight=1)
        content.add(options_panel, weight=2)

        ttk.Label(options_panel, text="Output", style="SectionTitle.TLabel").grid(
            row=0,
            column=0,
            sticky="w",
            pady=(0, 10),
        )
        output_frame = ttk.Frame(options_panel, style="Panel.TFrame")
        output_frame.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        output_frame.columnconfigure(0, weight=1)
        ttk.Entry(output_frame, textvariable=self.output_dir_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(output_frame, text="Browse", command=self._browse_output_dir).grid(
            row=0,
            column=1,
            padx=(8, 0),
        )

        ttk.Label(options_panel, text="Pages", style="SectionTitle.TLabel").grid(
            row=2,
            column=0,
            sticky="w",
            pady=(0, 10),
        )
        page_frame = ttk.Frame(options_panel, style="Panel.TFrame")
        page_frame.grid(row=3, column=0, sticky="w", pady=(0, 16))
        ttk.Radiobutton(
            page_frame,
            text="All pages",
            variable=self.page_mode_var,
            value="all",
            command=self._update_estimates,
        ).grid(row=0, column=0, padx=(0, 16))
        ttk.Radiobutton(
            page_frame,
            text="First page",
            variable=self.page_mode_var,
            value="first",
            command=self._update_estimates,
        ).grid(row=0, column=1)

        ttk.Label(options_panel, text="Image", style="SectionTitle.TLabel").grid(
            row=4,
            column=0,
            sticky="w",
            pady=(0, 10),
        )
        image_frame = ttk.Frame(options_panel, style="Panel.TFrame")
        image_frame.grid(row=5, column=0, sticky="ew", pady=(0, 16))
        image_frame.columnconfigure(1, weight=1)

        ttk.Label(image_frame, text="Format").grid(row=0, column=0, sticky="w", pady=(0, 10))
        format_box = ttk.Combobox(
            image_frame,
            textvariable=self.format_var,
            values=[format_def.label for format_def in SUPPORTED_FORMATS.values()],
            state="readonly",
        )
        format_box.grid(row=0, column=1, sticky="ew", pady=(0, 10))
        format_box.bind("<<ComboboxSelected>>", lambda _event: self._on_format_changed())

        ttk.Label(image_frame, text="DPI").grid(row=1, column=0, sticky="w", pady=(0, 10))
        ttk.Spinbox(
            image_frame,
            from_=72,
            to=600,
            increment=25,
            textvariable=self.dpi_var,
            width=8,
        ).grid(row=1, column=1, sticky="w", pady=(0, 10))

        self.quality_label = ttk.Label(image_frame, text="Quality")
        self.quality_label.grid(row=2, column=0, sticky="w")
        quality_frame = ttk.Frame(image_frame, style="Panel.TFrame")
        quality_frame.grid(row=2, column=1, sticky="ew")
        quality_frame.columnconfigure(0, weight=1)
        self.quality_scale = ttk.Scale(
            quality_frame,
            from_=1,
            to=100,
            variable=self.quality_var,
            command=self._on_quality_change,
        )
        self.quality_scale.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.quality_value = ttk.Label(
            quality_frame,
            textvariable=self.quality_value_var,
            width=3,
            anchor="e",
        )
        self.quality_value.grid(row=0, column=1)

        ttk.Checkbutton(
            options_panel,
            text="Overwrite existing files",
            variable=self.overwrite_var,
        ).grid(row=6, column=0, sticky="w", pady=(0, 16))

        estimate = ttk.Frame(options_panel, style="Estimate.TFrame", padding=(12, 10))
        estimate.grid(row=7, column=0, sticky="ew", pady=(0, 16))
        estimate.columnconfigure(1, weight=1)
        ttk.Label(estimate, text="Format", style="EstimateLabel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(estimate, textvariable=self.output_format_var, style="EstimateValue.TLabel").grid(
            row=0,
            column=1,
            sticky="e",
        )
        ttk.Label(estimate, text="Images", style="EstimateLabel.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(estimate, textvariable=self.export_count_var, style="EstimateValue.TLabel").grid(
            row=1,
            column=1,
            sticky="e",
        )

        action_frame = ttk.Frame(options_panel, style="Panel.TFrame")
        action_frame.grid(row=8, column=0, sticky="ew")
        action_frame.columnconfigure(0, weight=1)
        self.convert_button = ttk.Button(
            action_frame,
            text="Convert",
            command=self._start_conversion,
            style="Accent.TButton",
        )
        self.convert_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.cancel_button = ttk.Button(action_frame, text="Cancel", command=self._cancel_conversion)
        self.cancel_button.grid(row=0, column=1)
        self.open_output_button = ttk.Button(
            action_frame,
            text="Open Output",
            command=self._open_output_dir,
        )
        self.open_output_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        bottom = ttk.Frame(self.root, style="Panel.TFrame", padding=(18, 0, 18, 18))
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)

        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(bottom, textvariable=self.status_var, style="Status.TLabel").grid(
            row=1,
            column=0,
            sticky="w",
            pady=(0, 8),
        )

        log_header = ttk.Frame(bottom, style="Panel.TFrame")
        log_header.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        log_header.columnconfigure(0, weight=1)
        ttk.Label(log_header, text="Results", style="SectionTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(log_header, text="Clear Log", command=self._clear_log).grid(row=0, column=1, sticky="e")

        log_frame = ttk.Frame(bottom, style="Panel.TFrame")
        log_frame.grid(row=3, column=0, sticky="ew")
        log_frame.columnconfigure(0, weight=1)
        self.log = Text(
            log_frame,
            height=6,
            wrap="word",
            state="disabled",
            bg=self.colors["log_bg"],
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            selectbackground=self.colors["selection"],
            relief="flat",
            padx=10,
            pady=8,
        )
        self.log.grid(row=0, column=0, sticky="ew")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=log_scroll.set)

    def _bind_events(self) -> None:
        self.file_tree.bind("<<TreeviewSelect>>", lambda _event: self._update_action_state())
        self.file_tree.bind("<Delete>", lambda _event: self._remove_selected())
        self.root.bind("<Control-o>", lambda _event: self._add_pdfs())
        self.root.bind("<Control-Return>", lambda _event: self._start_conversion())

    def _add_metric(self, parent: ttk.Frame, column: int, label: str, value: StringVar) -> None:
        metric = ttk.Frame(parent, style="Metric.TFrame", padding=(12, 10))
        metric.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
        ttk.Label(metric, text=label, style="MetricLabel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(metric, textvariable=value, style="MetricValue.TLabel").grid(row=1, column=0, sticky="w")

    def _add_pdfs(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PDF files",
            filetypes=(("PDF files", "*.pdf"), ("All files", "*.*")),
        )
        if not selected:
            return

        existing = {path.resolve() for path in self.pdf_paths}
        added = 0
        skipped: list[str] = []

        for selected_path in selected:
            path = Path(selected_path).expanduser().resolve()
            if path in existing:
                continue
            try:
                page_count = get_pdf_page_count(path)
                if page_count < 1:
                    raise ValueError("no pages found")
            except Exception as exc:  # noqa: BLE001 - user-selected files can be invalid PDFs.
                skipped.append(f"{path.name}: {exc}")
                continue

            self.pdf_paths.append(path)
            self.page_counts[path] = page_count
            existing.add(path)
            added += 1

        self._refresh_file_table()
        if added:
            self.status_var.set(f"Added {added} PDF file{'s' if added != 1 else ''}.")
        if skipped:
            message = "\n".join(skipped[:8])
            if len(skipped) > 8:
                message += f"\n...and {len(skipped) - 8} more."
            self._append_log("Skipped PDFs:")
            for item in skipped:
                self._append_log(f"- {item}")
            messagebox.showwarning("PDFs skipped", message)

    def _remove_selected(self) -> None:
        selected_ids = set(self.file_tree.selection())
        if not selected_ids or self.is_running:
            return

        self.pdf_paths = [path for path in self.pdf_paths if str(path) not in selected_ids]
        for item_id in selected_ids:
            self.page_counts.pop(Path(item_id), None)
        self._refresh_file_table()
        self.status_var.set("Removed selected PDF files.")

    def _clear_pdfs(self) -> None:
        if self.is_running:
            return
        self.pdf_paths.clear()
        self.page_counts.clear()
        self._refresh_file_table()
        self.status_var.set("File list cleared.")

    def _refresh_file_table(self) -> None:
        selected_ids = set(self.file_tree.selection())
        for item_id in self.file_tree.get_children():
            self.file_tree.delete(item_id)

        for index, path in enumerate(self.pdf_paths):
            tag = "even" if index % 2 else "odd"
            self.file_tree.insert(
                "",
                "end",
                iid=str(path),
                values=(path.name, self.page_counts.get(path, ""), str(path.parent)),
                tags=(tag,),
            )

        for item_id in selected_ids:
            if self.file_tree.exists(item_id):
                self.file_tree.selection_add(item_id)

        self._update_estimates()
        self._update_action_state()

    def _browse_output_dir(self) -> None:
        selected = filedialog.askdirectory(
            title="Select output folder",
            initialdir=self.output_dir_var.get() or str(Path.home()),
        )
        if selected:
            self.output_dir_var.set(selected)

    def _start_conversion(self) -> None:
        if self.is_running or not self.pdf_paths:
            return

        output_dir = Path(self.output_dir_var.get()).expanduser()
        if not str(output_dir).strip():
            messagebox.showerror("No output folder", "Choose an output folder.")
            return

        try:
            dpi = int(self.dpi_var.get())
            quality = int(self.quality_var.get())
        except Exception:
            messagebox.showerror("Invalid options", "DPI and quality must be numbers.")
            return

        format_key = self._current_format_key()
        options = ConversionOptions(
            output_dir=output_dir,
            output_format=format_key,
            first_page_only=self.page_mode_var.get() == "first",
            dpi=dpi,
            quality=quality,
            overwrite=self.overwrite_var.get(),
        )

        self.cancel_event.clear()
        self._set_running(True)
        self._clear_log()
        self.progress.configure(value=0, maximum=1)
        self.status_var.set("Starting conversion...")

        self.worker = threading.Thread(
            target=self._run_conversion,
            args=(list(self.pdf_paths), options),
            daemon=True,
        )
        self.worker.start()
        self.root.after(100, self._poll_events)

    def _run_conversion(self, pdf_paths: list[Path], options: ConversionOptions) -> None:
        def progress(message: str, completed: int, total: int) -> None:
            self.events.put(("progress", (message, completed, total)))

        try:
            summary = convert_pdfs(
                pdf_paths,
                options,
                progress=progress,
                should_cancel=self.cancel_event.is_set,
            )
        except Exception as exc:  # noqa: BLE001 - present unexpected failures in the GUI.
            self.events.put(("fatal", str(exc)))
        else:
            self.events.put(("done", summary))

    def _poll_events(self) -> None:
        while True:
            try:
                event_type, payload = self.events.get_nowait()
            except queue.Empty:
                break

            if event_type == "progress":
                message, completed, total = payload  # type: ignore[misc]
                self.progress.configure(maximum=max(int(total), 1), value=int(completed))
                self.status_var.set(str(message))
            elif event_type == "fatal":
                self._set_running(False)
                self.status_var.set("Conversion failed.")
                self._append_log(f"Error: {payload}")
                messagebox.showerror("Conversion failed", str(payload))
                return
            elif event_type == "done":
                self._set_running(False)
                self._show_summary(payload)  # type: ignore[arg-type]
                return

        if self.worker and self.worker.is_alive():
            self.root.after(100, self._poll_events)
        else:
            self._set_running(False)

    def _show_summary(self, summary: ConversionSummary) -> None:
        if summary.cancelled:
            self.status_var.set("Conversion cancelled.")
            self._append_log("Conversion cancelled.")
            return

        output_count = len(summary.outputs)
        error_count = len(summary.errors)
        self.progress.configure(value=self.progress.cget("maximum"))
        self.status_var.set(f"Finished: {output_count} image{'s' if output_count != 1 else ''} created.")

        for output in summary.outputs:
            self._append_log(str(output.output_path))

        if summary.errors:
            self._append_log("")
            self._append_log("Errors:")
            for error in summary.errors:
                self._append_log(f"- {error}")

        if error_count:
            messagebox.showwarning(
                "Conversion finished with errors",
                f"Created {output_count} image(s). {error_count} error(s) occurred.",
            )
        else:
            messagebox.showinfo("Conversion complete", f"Created {output_count} image(s).")

    def _cancel_conversion(self) -> None:
        self.cancel_event.set()
        self.status_var.set("Cancelling...")
        self.cancel_button.configure(state="disabled")

    def _set_running(self, running: bool) -> None:
        self.is_running = running
        self._update_action_state()

    def _update_action_state(self) -> None:
        if self.is_running:
            self.add_button.configure(state="disabled")
            self.remove_button.configure(state="disabled")
            self.clear_button.configure(state="disabled")
            self.convert_button.configure(state="disabled")
            self.cancel_button.configure(state="normal")
            return

        has_files = bool(self.pdf_paths)
        has_selection = bool(self.file_tree.selection())
        self.add_button.configure(state="normal")
        self.remove_button.configure(state="normal" if has_selection else "disabled")
        self.clear_button.configure(state="normal" if has_files else "disabled")
        self.convert_button.configure(state="normal" if has_files else "disabled")
        self.cancel_button.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _append_log(self, message: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", f"{message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _on_format_changed(self) -> None:
        self._update_quality_state()
        self._update_estimates()

    def _on_quality_change(self, value: str) -> None:
        self.quality_value_var.set(str(int(round(float(value)))))

    def _update_quality_state(self) -> None:
        enabled = SUPPORTED_FORMATS[self._current_format_key()].supports_quality
        state = "normal" if enabled else "disabled"
        self.quality_scale.configure(state=state)
        self.quality_label.configure(state=state)
        self.quality_value.configure(state=state)

    def _update_estimates(self) -> None:
        file_count = len(self.pdf_paths)
        page_count = sum(self.page_counts.get(path, 0) for path in self.pdf_paths)
        export_count = file_count if self.page_mode_var.get() == "first" else page_count
        format_key = self._current_format_key()

        self.file_count_var.set(str(file_count))
        self.page_count_var.set(str(page_count))
        self.export_count_var.set(str(export_count))
        self.output_format_var.set(SUPPORTED_FORMATS[format_key].pillow_format)
        self.header_stats_var.set(
            f"{file_count} file{'s' if file_count != 1 else ''} / "
            f"{export_count} image{'s' if export_count != 1 else ''}"
        )

    def _current_format_key(self) -> str:
        return FORMAT_LABELS.get(self.format_var.get(), "jpeg")

    def _open_output_dir(self) -> None:
        output_dir = Path(self.output_dir_var.get()).expanduser()
        if not output_dir.exists():
            messagebox.showerror("Missing folder", "The output folder does not exist yet.")
            return

        try:
            if sys.platform == "win32":
                os.startfile(output_dir)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(output_dir)])
            else:
                subprocess.Popen(["xdg-open", str(output_dir)])
        except OSError as exc:
            messagebox.showerror("Open folder failed", str(exc))

    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno("Conversion running", "Cancel the current conversion and close?"):
                return
            self.cancel_event.set()
        self.root.destroy()


def _default_output_dir() -> Path:
    pictures = Path.home() / "Pictures"
    if pictures.exists():
        return pictures / "ELK PDF Extractor"
    return Path.home() / "ELK PDF Extractor"


def _configure_style(root: Tk) -> dict[str, str]:
    colors = {
        "bg": "#eef2f7",
        "panel": "#ffffff",
        "row_alt": "#f7f9fc",
        "text": "#152033",
        "muted": "#667085",
        "accent": "#2563eb",
        "accent_active": "#1d4ed8",
        "border": "#d7deea",
        "header": "#152033",
        "header_text": "#ffffff",
        "header_muted": "#cbd5e1",
        "estimate": "#edf4ff",
        "log_bg": "#f8fafc",
        "selection": "#bfdbfe",
    }

    root.configure(bg=colors["bg"])
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    default_font = font.nametofont("TkDefaultFont")
    default_font.configure(size=10)
    heading_font = font.nametofont("TkHeadingFont")
    heading_font.configure(size=10, weight="bold")

    style.configure(".", background=colors["bg"], foreground=colors["text"], font=default_font)
    style.configure("Panel.TFrame", background=colors["panel"])
    style.configure("Header.TFrame", background=colors["header"])
    style.configure(
        "HeaderTitle.TLabel",
        background=colors["header"],
        foreground=colors["header_text"],
        font=(default_font.actual("family"), 18, "bold"),
    )
    style.configure(
        "HeaderStats.TLabel",
        background=colors["header"],
        foreground=colors["header_muted"],
        font=(default_font.actual("family"), 11),
    )
    style.configure(
        "SectionTitle.TLabel",
        background=colors["panel"],
        foreground=colors["text"],
        font=(default_font.actual("family"), 11, "bold"),
    )
    style.configure("Status.TLabel", background=colors["panel"], foreground=colors["muted"])
    style.configure("Metric.TFrame", background=colors["row_alt"], relief="flat")
    style.configure("MetricLabel.TLabel", background=colors["row_alt"], foreground=colors["muted"])
    style.configure(
        "MetricValue.TLabel",
        background=colors["row_alt"],
        foreground=colors["text"],
        font=(default_font.actual("family"), 16, "bold"),
    )
    style.configure("Estimate.TFrame", background=colors["estimate"], relief="flat")
    style.configure("EstimateLabel.TLabel", background=colors["estimate"], foreground=colors["muted"])
    style.configure(
        "EstimateValue.TLabel",
        background=colors["estimate"],
        foreground=colors["text"],
        font=(default_font.actual("family"), 11, "bold"),
    )
    style.configure(
        "Accent.TButton",
        background=colors["accent"],
        foreground="#ffffff",
        bordercolor=colors["accent"],
        focusthickness=1,
        focuscolor=colors["accent"],
        padding=(14, 8),
    )
    style.map(
        "Accent.TButton",
        background=[("active", colors["accent_active"]), ("disabled", colors["border"])],
        foreground=[("disabled", colors["muted"])],
    )
    style.configure(
        "File.Treeview",
        background=colors["panel"],
        fieldbackground=colors["panel"],
        foreground=colors["text"],
        rowheight=30,
        bordercolor=colors["border"],
    )
    style.configure(
        "File.Treeview.Heading",
        background=colors["row_alt"],
        foreground=colors["muted"],
        font=heading_font,
        relief="flat",
    )
    style.map("File.Treeview", background=[("selected", colors["selection"])])
    style.configure("TButton", padding=(10, 6))
    style.configure("TEntry", fieldbackground=colors["panel"])
    style.configure("TCombobox", fieldbackground=colors["panel"])
    style.configure("TProgressbar", troughcolor=colors["row_alt"], background=colors["accent"])
    return colors


def main() -> None:
    root = Tk()
    PdfExtractorApp(root)
    root.mainloop()
