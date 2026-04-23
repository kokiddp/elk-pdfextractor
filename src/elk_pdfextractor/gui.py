from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import BooleanVar, IntVar, Listbox, StringVar, Text, Tk, filedialog, messagebox
from tkinter import ttk

from .converter import ConversionOptions, ConversionSummary, SUPPORTED_FORMATS, convert_pdfs


FORMAT_LABELS = {format_def.label: key for key, format_def in SUPPORTED_FORMATS.items()}
FORMAT_KEYS = {key: format_def.label for key, format_def in SUPPORTED_FORMATS.items()}


class PdfExtractorApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("ELK PDF Extractor")
        self.root.geometry("860x620")
        self.root.minsize(760, 560)

        self.pdf_paths: list[Path] = []
        self.worker: threading.Thread | None = None
        self.cancel_event = threading.Event()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()

        self.format_var = StringVar(value=FORMAT_KEYS["jpeg"])
        self.page_mode_var = StringVar(value="all")
        self.output_dir_var = StringVar(value=str(_default_output_dir()))
        self.dpi_var = IntVar(value=200)
        self.quality_var = IntVar(value=90)
        self.overwrite_var = BooleanVar(value=False)
        self.status_var = StringVar(value="Select one or more PDF files.")

        self._build_ui()
        self._update_quality_state()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(self.root, padding=(14, 12, 14, 8))
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(4, weight=1)

        ttk.Button(toolbar, text="Add PDFs", command=self._add_pdfs).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(toolbar, text="Remove", command=self._remove_selected).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(toolbar, text="Clear", command=self._clear_pdfs).grid(row=0, column=2, padx=(0, 8))

        body = ttk.PanedWindow(self.root, orient="horizontal")
        body.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 10))

        files_frame = ttk.Frame(body)
        files_frame.columnconfigure(0, weight=1)
        files_frame.rowconfigure(1, weight=1)
        body.add(files_frame, weight=3)

        ttk.Label(files_frame, text="PDF files").grid(row=0, column=0, sticky="w", pady=(0, 6))
        list_frame = ttk.Frame(files_frame)
        list_frame.grid(row=1, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        self.file_list = Listbox(list_frame, selectmode="extended", activestyle="dotbox")
        self.file_list.grid(row=0, column=0, sticky="nsew")
        file_scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.file_list.yview)
        file_scroll.grid(row=0, column=1, sticky="ns")
        self.file_list.configure(yscrollcommand=file_scroll.set)

        options_frame = ttk.Frame(body, padding=(18, 0, 0, 0))
        options_frame.columnconfigure(1, weight=1)
        body.add(options_frame, weight=2)

        ttk.Label(options_frame, text="Output folder").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        output_entry = ttk.Entry(options_frame, textvariable=self.output_dir_var)
        output_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Button(options_frame, text="Browse", command=self._browse_output_dir).grid(row=1, column=2, padx=(8, 0), pady=(0, 8))

        ttk.Label(options_frame, text="Format").grid(row=2, column=0, sticky="w", pady=(8, 6))
        format_box = ttk.Combobox(
            options_frame,
            textvariable=self.format_var,
            values=[format_def.label for format_def in SUPPORTED_FORMATS.values()],
            state="readonly",
        )
        format_box.grid(row=2, column=1, columnspan=2, sticky="ew", pady=(8, 6))
        format_box.bind("<<ComboboxSelected>>", lambda _event: self._update_quality_state())

        ttk.Label(options_frame, text="Pages").grid(row=3, column=0, sticky="w", pady=(8, 2))
        page_choices = ttk.Frame(options_frame)
        page_choices.grid(row=3, column=1, columnspan=2, sticky="w", pady=(8, 2))
        ttk.Radiobutton(page_choices, text="All pages", variable=self.page_mode_var, value="all").grid(row=0, column=0, padx=(0, 14))
        ttk.Radiobutton(page_choices, text="First page only", variable=self.page_mode_var, value="first").grid(row=0, column=1)

        ttk.Label(options_frame, text="DPI").grid(row=4, column=0, sticky="w", pady=(12, 6))
        dpi_spin = ttk.Spinbox(options_frame, from_=72, to=600, increment=25, textvariable=self.dpi_var, width=8)
        dpi_spin.grid(row=4, column=1, sticky="w", pady=(12, 6))

        self.quality_label = ttk.Label(options_frame, text="Quality")
        self.quality_label.grid(row=5, column=0, sticky="w", pady=(8, 6))
        quality_frame = ttk.Frame(options_frame)
        quality_frame.grid(row=5, column=1, columnspan=2, sticky="ew", pady=(8, 6))
        quality_frame.columnconfigure(0, weight=1)
        self.quality_scale = ttk.Scale(
            quality_frame,
            from_=1,
            to=100,
            variable=self.quality_var,
            command=lambda _value: self.quality_value.configure(text=str(self.quality_var.get())),
        )
        self.quality_scale.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.quality_value = ttk.Label(quality_frame, text=str(self.quality_var.get()), width=3, anchor="e")
        self.quality_value.grid(row=0, column=1)

        ttk.Checkbutton(
            options_frame,
            text="Overwrite existing files",
            variable=self.overwrite_var,
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(10, 6))

        action_frame = ttk.Frame(options_frame)
        action_frame.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(16, 6))
        action_frame.columnconfigure(0, weight=1)
        self.convert_button = ttk.Button(action_frame, text="Convert", command=self._start_conversion)
        self.convert_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.cancel_button = ttk.Button(action_frame, text="Cancel", command=self._cancel_conversion, state="disabled")
        self.cancel_button.grid(row=0, column=1)

        self.open_output_button = ttk.Button(options_frame, text="Open Output Folder", command=self._open_output_dir)
        self.open_output_button.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(8, 0))

        bottom = ttk.Frame(self.root, padding=(14, 0, 14, 12))
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)

        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(bottom, textvariable=self.status_var).grid(row=1, column=0, sticky="w", pady=(0, 8))

        log_frame = ttk.Frame(bottom)
        log_frame.grid(row=2, column=0, sticky="ew")
        log_frame.columnconfigure(0, weight=1)
        self.log = Text(log_frame, height=6, wrap="word", state="disabled")
        self.log.grid(row=0, column=0, sticky="ew")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=log_scroll.set)

    def _add_pdfs(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Select PDF files",
            filetypes=(("PDF files", "*.pdf"), ("All files", "*.*")),
        )
        if not selected:
            return

        existing = {path.resolve() for path in self.pdf_paths}
        for selected_path in selected:
            path = Path(selected_path).resolve()
            if path not in existing:
                self.pdf_paths.append(path)
                existing.add(path)

        self._refresh_file_list()

    def _remove_selected(self) -> None:
        selected_indexes = set(self.file_list.curselection())
        if not selected_indexes:
            return
        self.pdf_paths = [path for index, path in enumerate(self.pdf_paths) if index not in selected_indexes]
        self._refresh_file_list()

    def _clear_pdfs(self) -> None:
        self.pdf_paths.clear()
        self._refresh_file_list()

    def _refresh_file_list(self) -> None:
        self.file_list.delete(0, "end")
        for path in self.pdf_paths:
            self.file_list.insert("end", str(path))
        count = len(self.pdf_paths)
        self.status_var.set(f"{count} PDF file{'s' if count != 1 else ''} selected.")

    def _browse_output_dir(self) -> None:
        selected = filedialog.askdirectory(
            title="Select output folder",
            initialdir=self.output_dir_var.get() or str(Path.home()),
        )
        if selected:
            self.output_dir_var.set(selected)

    def _start_conversion(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        if not self.pdf_paths:
            messagebox.showerror("No PDFs selected", "Select one or more PDF files first.")
            return

        output_dir = Path(self.output_dir_var.get()).expanduser()
        if not str(output_dir).strip():
            messagebox.showerror("No output folder", "Choose an output folder.")
            return

        try:
            dpi = int(self.dpi_var.get())
            quality = int(self.quality_var.get())
        except ValueError:
            messagebox.showerror("Invalid options", "DPI and quality must be numbers.")
            return

        format_key = FORMAT_LABELS[self.format_var.get()]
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
        self.convert_button.configure(state="disabled" if running else "normal")
        self.cancel_button.configure(state="normal" if running else "disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _append_log(self, message: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", f"{message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _update_quality_state(self) -> None:
        format_key = FORMAT_LABELS[self.format_var.get()]
        enabled = SUPPORTED_FORMATS[format_key].supports_quality
        state = "normal" if enabled else "disabled"
        self.quality_scale.configure(state=state)
        self.quality_label.configure(state=state)
        self.quality_value.configure(state=state)

    def _open_output_dir(self) -> None:
        output_dir = Path(self.output_dir_var.get()).expanduser()
        if not output_dir.exists():
            messagebox.showerror("Missing folder", "The output folder does not exist yet.")
            return

        if sys.platform == "win32":
            os.startfile(output_dir)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(output_dir)])
        else:
            subprocess.Popen(["xdg-open", str(output_dir)])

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


def main() -> None:
    root = Tk()
    try:
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass
    PdfExtractorApp(root)
    root.mainloop()

