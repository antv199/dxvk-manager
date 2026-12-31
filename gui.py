import queue
import sqlite3
import tarfile
import threading
import tkinter as tk
import zipfile
import zlib
from tkinter import filedialog, messagebox, ttk
from typing import Callable, cast
import webbrowser

import requests

from actions import actions

InstallRow = tuple[int, str, str, str, str, str]
ReleaseArchive = tuple[str, str]

# Settings
resolution = "500x600"

def browse_file(entry: tk.Entry) -> None:
    file_path = filedialog.askopenfilename()
    if file_path:
        entry.delete(0, tk.END)
        entry.insert(0, file_path)


class ReleaseArchiveSelectorGUI:
    def __init__(
        self,
        parent: tk.Toplevel,
        archives: list[ReleaseArchive],
    ):
        self.archives = archives
        self.selected_archive: ReleaseArchive | None = None
        self.window = tk.Toplevel(parent)
        self.window.title("Choose DXVK Download")
        self.window.geometry("450x300")

        frame = tk.Frame(self.window, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)
        tk.Label(frame, text="Choose a release download:").pack(anchor="w")

        self.archive_table = ttk.Treeview(
            frame,
            columns=("name",),
            show="headings",
            selectmode="browse",
        )
        self.archive_table.heading("name", text="Download")
        self.archive_table.column("name", width=400)
        self.archive_table.pack(fill=tk.BOTH, expand=True, pady=(8, 10))
        self.archive_table.bind(
            "<<TreeviewSelect>>",
            self.update_choose_button,
        )
        self.archive_table.bind(
            "<Double-1>",
            lambda _event: self.choose_selected_archive(),
        )

        for index, (name, _url) in enumerate(archives):
            self.archive_table.insert(
                "",
                tk.END,
                iid=str(index),
                values=(name,),
            )

        buttons = tk.Frame(frame)
        buttons.pack(fill=tk.X)
        tk.Button(
            buttons,
            text="Cancel",
            command=self.window.destroy,
        ).pack(side=tk.RIGHT)
        self.choose_button = tk.Button(
            buttons,
            text="Choose Download",
            command=self.choose_selected_archive,
            state=tk.DISABLED,
        )
        self.choose_button.pack(side=tk.RIGHT, padx=(0, 8))

        self.window.transient(parent)
        self.window.grab_set()

    def update_choose_button(self, _event: tk.Event) -> None:
        state = tk.NORMAL if self.archive_table.selection() else tk.DISABLED
        self.choose_button.config(state=state)

    def choose_selected_archive(self) -> None:
        selected_items = self.archive_table.selection()
        if not selected_items:
            return
        self.selected_archive = self.archives[int(selected_items[0])]
        self.window.destroy()

    def show(self) -> ReleaseArchive | None:
        self.window.wait_window()
        return self.selected_archive


class DXVKSelectorGUI:
    def __init__(
        self,
        parent: tk.Tk,
        app_actions: actions,
        install: InstallRow,
        on_install: Callable[
            [InstallRow, str, str, ReleaseArchive],
            None,
        ],
    ):
        self.app_actions = app_actions
        self.window = tk.Toplevel(parent)
        self.window.title("Select DXVK Fork")
        self.window.geometry(resolution)

        frame = tk.Frame(self.window, padx=10, pady=10)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text="Select DXVK Fork:").grid(
            row=0,
            column=0,
            sticky="w",
        )

        self.dxvk_forks = app_actions.get_available_dxvk_forks()
        self.selected_fork = tk.StringVar()
        self.dropdown = ttk.Combobox(
            frame,
            textvariable=self.selected_fork,
            values=self.dxvk_forks,
            state="readonly",
        )
        self.dropdown.grid(row=1, column=0, sticky="ew", pady=(5, 10))
        self.dropdown.bind(
            "<<ComboboxSelected>>",
            lambda _event: self.load_versions(),
        )

        self.versions_table = ttk.Treeview(
            frame,
            columns=("version",),
            show="headings",
            height=12,
        )
        self.versions_table.heading("version", text="Version")
        self.versions_table.column("version", width=400)
        self.versions_table.grid(row=2, column=0, sticky="nsew")
        self.versions_table.bind(
            "<<TreeviewSelect>>",
            lambda _event: self.show_selected_version(),
        )

        self.version_text = tk.StringVar(value="Select a fork to view versions.")
        tk.Label(
            frame,
            textvariable=self.version_text,
            anchor="w",
        ).grid(row=3, column=0, sticky="ew", pady=(10, 0))

        self.version_changelog_button = tk.Button(
            frame,
            text="View Changelog",
            command=self.view_changelog,
            state=tk.DISABLED,
        )
        self.version_changelog_button.grid(row=4, column=0, sticky="w", pady=(10, 0))

        self.install_button = tk.Button(
            frame,
            text="Download and Install",
            command=self.install_selected_version,
            state=tk.DISABLED,
        )
        self.install_button.grid(row=4, column=0, sticky="e", pady=(10, 0))

        frame.rowconfigure(2, weight=1)
        frame.columnconfigure(0, weight=1)
        self.window.transient(parent)
        self.window.grab_set()
        self.install = install
        self.on_install = on_install

    def view_changelog(self) -> None:
        fork_name = self.selected_fork.get()
        selected_items = self.versions_table.selection()
        if not fork_name or not selected_items:
            return

        version = str(
            self.versions_table.item(selected_items[0], "values")[0]
        )
        try:
            release_url = self.app_actions.get_release_page_url(
                fork_name,
                version,
            )
        except ValueError as error:
            messagebox.showerror(
                "Changelog Unavailable",
                str(error),
                parent=self.window,
            )
            return
        webbrowser.open(release_url)

    def load_versions(self) -> None:
        self.versions_table.delete(*self.versions_table.get_children())
        self.version_text.set("")
        self.version_changelog_button.config(state=tk.DISABLED)
        self.install_button.config(state=tk.DISABLED)

        fork_name = self.selected_fork.get()
        try:
            versions = self.app_actions.get_versions_for_fork(fork_name)
        except (requests.RequestException, ValueError) as error:
            self.version_text.set("Unable to load versions.")
            messagebox.showerror(
                "Release Lookup Failed",
                str(error),
                parent=self.window,
            )
            return

        for version in versions:
            self.versions_table.insert("", tk.END, values=(version,))

        if not versions:
            self.version_text.set("No versions found.")
        else:
            self.version_text.set("Select a version to view its tag.")

    def show_selected_version(self) -> None:
        selected_items = self.versions_table.selection()
        if not selected_items:
            self.version_text.set("Select a version to view its tag.")
            self.version_changelog_button.config(state=tk.DISABLED)
            self.install_button.config(state=tk.DISABLED)
            return

        version = self.versions_table.item(selected_items[0], "values")[0]
        self.version_text.set(f"Version: {version}")
        self.version_changelog_button.config(state=tk.NORMAL)
        self.install_button.config(state=tk.NORMAL)

    def install_selected_version(self) -> None:
        selected_items = self.versions_table.selection()
        if not selected_items:
            return

        version = str(
            self.versions_table.item(selected_items[0], "values")[0]
        )
        fork_name = self.selected_fork.get()
        try:
            archives = self.app_actions.get_release_archives(fork_name, version)
        except (requests.RequestException, ValueError) as error:
            messagebox.showerror(
                "Download Lookup Failed",
                str(error),
                parent=self.window,
            )
            return

        archive = archives[0] if len(archives) == 1 else (
            ReleaseArchiveSelectorGUI(self.window, archives).show()
        )
        if archive is None:
            return

        self.on_install(self.install, fork_name, version, archive)
        self.window.destroy()


def create_game_install_gui(
    parent: tk.Tk,
    app_actions: actions,
    on_created: Callable[[], None],
    install: InstallRow | None = None,
):
    window = tk.Toplevel(parent)
    window.title("Edit Game Install" if install else "Add New Game Install")
    window.geometry("480x230")

    frame = tk.Frame(window, padx=10, pady=10)
    frame.pack(fill=tk.BOTH, expand=True)

    labels = ("Game Install Name:", "Game Exec Location:")
    entries: list[tk.Entry] = []

    for i, label_text in enumerate(labels):
        label = tk.Label(frame, text=label_text)
        label.grid(row=i, column=0, sticky="w", pady=(0, 5))

        entry = tk.Entry(frame)
        entry.grid(row=i, column=1, sticky="ew", pady=(0, 5))
        entries.append(entry)

        if label_text == "Game Exec Location:":
            browse_button = tk.Button(
                frame,
                text="Browse",
                command=lambda e=entry: browse_file(e),
            )
            browse_button.grid(row=i, column=2, padx=(5, 0), pady=(0, 5))

    architecture_label = tk.Label(frame, text="Game Architecture:")
    architecture_label.grid(row=2, column=0, sticky="w", pady=(0, 5))
    architecture = tk.StringVar(value=install[3] if install else "x64")
    architecture_dropdown = ttk.Combobox(
        frame,
        textvariable=architecture,
        values=("x32", "x64"),
        state="readonly",
    )
    architecture_dropdown.grid(row=2, column=1, sticky="ew", pady=(0, 5))

    if install:
        entries[0].insert(0, install[1])
        entries[1].insert(0, install[2])

    frame.columnconfigure(1, weight=1)

    def save_install() -> None:
        values = [entry.get().strip() for entry in entries]
        if not all(values) or architecture.get() not in ("x32", "x64"):
            messagebox.showerror(
                "Missing Information",
                "Please fill in the name, executable location, and architecture.",
                parent=window,
            )
            return

        try:
            if install:
                app_actions.update_game(
                    install[0],
                    values[0],
                    values[1],
                    architecture.get(),
                )
            else:
                app_actions.add_game(
                    values[0],
                    values[1],
                    architecture.get(),
                    "",
                    "",
                )
        except sqlite3.Error as error:
            messagebox.showerror("Database Error", str(error), parent=window)
            return
        on_created()
        window.destroy()

    save_button = tk.Button(
        frame,
        text="Save Changes" if install else "Add Install",
        command=save_install,
    )
    save_button.grid(row=3, column=0, columnspan=2, pady=(10, 0))
    entries[0].focus_set()
    window.transient(parent)
    window.grab_set()
    return window


def main():
    app_actions = actions()
    app_actions.create_table()

    root = tk.Tk()
    root.title("DXVK Manager")
    root.geometry("900x400")

    installs_frame = tk.Frame(root, padx=10, pady=10)
    installs_frame.pack(fill=tk.BOTH, expand=True)

    columns = (
        "id",
        "game_install_name",
        "game_install_location",
        "architecture",
        "dxvk_name",
        "dxvk_version",
    )
    installs_table = ttk.Treeview(
        installs_frame,
        columns=columns,
        show="headings",
    )

    headings = {
        "id": "ID",
        "game_install_name": "Install Name",
        "game_install_location": "Install Location",
        "architecture": "Architecture",
        "dxvk_name": "DXVK Name",
        "dxvk_version": "DXVK Version",
    }

    for column, heading in headings.items():
        installs_table.heading(column, text=heading)

    installs_table.column("id", width=50, stretch=False)
    installs_table.column("game_install_name", width=150)
    installs_table.column("game_install_location", width=300)
    installs_table.column("architecture", width=90)
    installs_table.column("dxvk_name", width=150)
    installs_table.column("dxvk_version", width=120)

    vertical_scrollbar = tk.Scrollbar(
        installs_frame,
        orient=tk.VERTICAL,
        command=cast(
            Callable[..., tuple[float, float] | None],
            getattr(installs_table, "yview"),
        ),
    )
    horizontal_scrollbar = tk.Scrollbar(
        installs_frame,
        orient=tk.HORIZONTAL,
        command=cast(
            Callable[..., tuple[float, float] | None],
            getattr(installs_table, "xview"),
        ),
    )
    installs_table.configure(
        yscrollcommand=vertical_scrollbar.set,
        xscrollcommand=horizontal_scrollbar.set,
    )

    installs_table.grid(row=0, column=0, sticky="nsew")
    vertical_scrollbar.grid(row=0, column=1, sticky="ns")
    horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
    installs_frame.rowconfigure(0, weight=1)
    installs_frame.columnconfigure(0, weight=1)

    progress_bar = ttk.Progressbar(
        installs_frame,
        mode="determinate",
        maximum=100,
    )
    progress_bar.grid(
        row=2,
        column=0,
        columnspan=2,
        sticky="ew",
        pady=(10, 0),
    )
    buttons_frame = tk.Frame(installs_frame)
    buttons_frame.grid(row=3, column=0, columnspan=2, sticky="ew")
    status_text = tk.StringVar()
    status_label = tk.Label(
        buttons_frame,
        textvariable=status_text,
        anchor="w",
    )
    status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
    install_events: queue.Queue[
        tuple[str, int, int | None, str | None]
    ] = queue.Queue()
    install_in_progress = False
    install_context: tuple[InstallRow, str, str, str] | None = None

    def refresh_installs():
        installs_table.delete(*installs_table.get_children())
        for install in app_actions.get_installs():
            installs_table.insert("", tk.END, values=install)

    def update_remove_button_state() -> None:
        state = (
            tk.NORMAL
            if installs_table.selection() and not install_in_progress
            else tk.DISABLED
        )
        rm_install_button.config(state=state)
        edit_install_button.config(state=state)
        dxvk_install_button.config(state=state)
        add_install_button.config(
            state=tk.DISABLED if install_in_progress else tk.NORMAL
        )

    def remove_selected_install():
        selected_items = installs_table.selection()
        if not selected_items:
            return

        selected_item = selected_items[0]
        values = installs_table.item(selected_item)["values"]
        if not values:
            return

        try:
            app_actions.remove_install(int(values[0]))
        except sqlite3.Error as error:
            messagebox.showerror("Database Error", str(error), parent=root)
            return
        refresh_installs()

    rm_install_button = tk.Button(
        buttons_frame,
        text="Remove Install",
        state=tk.DISABLED,
    )
    rm_install_button.config(command=remove_selected_install)

    def edit_selected_install() -> None:
        selected_items = installs_table.selection()
        if not selected_items:
            return
        values = installs_table.item(selected_items[0], "values")
        install: InstallRow = (
            int(values[0]),
            str(values[1]),
            str(values[2]),
            str(values[3]),
            str(values[4]),
            str(values[5]),
        )
        create_game_install_gui(
            root,
            app_actions,
            refresh_installs,
            install,
        )

    edit_install_button = tk.Button(
        buttons_frame,
        text="Edit Install",
        command=edit_selected_install,
        state=tk.DISABLED,
    )

    def add_install() -> None:
        create_game_install_gui(root, app_actions, refresh_installs)

    add_install_button = tk.Button(
        buttons_frame,
        text="Add New Install",
        command=add_install,
    )

    def update_download_progress(
        downloaded_bytes: int,
        total_bytes: int | None,
        archive_name: str,
    ) -> None:
        if total_bytes is None:
            if progress_bar.cget("mode") != "indeterminate":
                progress_bar.configure(mode="indeterminate")
                progress_bar.start(10)
            downloaded_mb = downloaded_bytes / (1024 * 1024)
            status_text.set(
                f"Downloading {archive_name}: {downloaded_mb:.1f} MB"
            )
            return

        if progress_bar.cget("mode") == "indeterminate":
            progress_bar.stop()
            progress_bar.configure(mode="determinate")
        progress_bar.configure(maximum=total_bytes, value=downloaded_bytes)
        percentage = int(downloaded_bytes * 100 / total_bytes)
        status_text.set(f"Downloading {archive_name}: {percentage}%")

    def poll_install_events() -> None:
        nonlocal install_context, install_in_progress
        completion: tuple[str, str | None] | None = None
        while True:
            try:
                event, downloaded, total, error = install_events.get_nowait()
            except queue.Empty:
                break

            if event == "progress":
                if install_context is not None:
                    update_download_progress(
                        downloaded,
                        total,
                        install_context[3],
                    )
            else:
                completion = (event, error)

        if completion and install_context is not None:
            current_install, current_fork, current_version, archive_name = (
                install_context
            )
            progress_bar.stop()
            progress_bar.configure(mode="determinate", maximum=100)
            if completion[0] == "complete":
                progress_bar.configure(value=100)
                try:
                    app_actions.save_dxvk_selection(
                        current_install[0],
                        current_fork,
                        current_version,
                    )
                except sqlite3.Error as error:
                    status_text.set(
                        f"Files installed, but saving the selection failed: {error}"
                    )
                    status_label.config(fg="#b42318")
                else:
                    status_text.set(
                        f"Installed {current_fork} {current_version} "
                        f"from {archive_name}."
                    )
                    status_label.config(fg="#1a7f37")
                    refresh_installs()
            else:
                status_text.set(f"Install failed: {completion[1]}")
                status_label.config(fg="#b42318")

            install_in_progress = False
            install_context = None
            update_remove_button_state()
            return

        if install_in_progress:
            root.after(100, poll_install_events)

    def start_dxvk_install(
        install: InstallRow,
        fork_name: str,
        version: str,
        archive: ReleaseArchive,
    ) -> None:
        nonlocal install_context, install_in_progress
        if install_in_progress:
            return

        install_in_progress = True
        install_context = (install, fork_name, version, archive[0])
        status_label.config(fg="black")
        status_text.set(f"Starting download: {archive[0]}")
        progress_bar.stop()
        progress_bar.configure(mode="determinate", maximum=100, value=0)
        update_remove_button_state()

        def report_progress(downloaded: int, total: int | None) -> None:
            install_events.put(("progress", downloaded, total, None))

        def download() -> None:
            try:
                app_actions.download_dxvk(
                    install[2],
                    install[3],
                    fork_name,
                    version,
                    archive,
                    report_progress,
                )
            except (
                EOFError,
                OSError,
                requests.RequestException,
                tarfile.TarError,
                ValueError,
                zipfile.BadZipFile,
                zlib.error,
            ) as error:
                install_events.put(("error", 0, None, str(error)))
            else:
                install_events.put(("complete", 0, None, None))

        threading.Thread(target=download, daemon=True).start()
        root.after(100, poll_install_events)

    def install_dxvk():
        selected_items = installs_table.selection()
        if not selected_items:
            return

        row = installs_table.item(selected_items[0], "values")
        install: InstallRow = (
            int(row[0]),
            str(row[1]),
            str(row[2]),
            str(row[3]),
            str(row[4]),
            str(row[5]),
        )
        DXVKSelectorGUI(root, app_actions, install, start_dxvk_install)

    dxvk_install_button = tk.Button(
        buttons_frame,
        text="Install DXVK",
        command=install_dxvk,
        state=tk.DISABLED,
    )

    for button in (
        dxvk_install_button,
        rm_install_button,
        edit_install_button,
        add_install_button,
    ):
        button.pack(side=tk.RIGHT, padx=(10, 0))

    installs_table.bind(
        "<<TreeviewSelect>>",
        lambda _event: update_remove_button_state(),
    )
    refresh_installs()

    root.mainloop()
