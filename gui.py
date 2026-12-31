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


def browse_file(entry: tk.Entry) -> None:
    file_path = filedialog.askopenfilename()
    if file_path:
        entry.delete(0, tk.END)
        entry.insert(0, file_path)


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


    root.mainloop()
