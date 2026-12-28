import tkinter as tk
from tkinter import ttk

import dbActions


def main():
    db = dbActions.dbActions()
    db.create_table()

    root = tk.Tk()
    root.title("DXVK Manager")
    root.geometry("900x400")

    installs_frame = ttk.Frame(root, padding=10)
    installs_frame.pack(fill=tk.BOTH, expand=True)

    columns = (
        "id",
        "game_install_name",
        "game_install_location",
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
        "dxvk_name": "DXVK Name",
        "dxvk_version": "DXVK Version",
    }

    # Installed Games table
    for column, heading in headings.items():
        installs_table.heading(column, text=heading)

    installs_table.column("id", width=50, stretch=False)
    installs_table.column("game_install_name", width=150)
    installs_table.column("game_install_location", width=350)
    installs_table.column("dxvk_name", width=150)
    installs_table.column("dxvk_version", width=120)

    vertical_scrollbar = ttk.Scrollbar(
        installs_frame,
        orient=tk.VERTICAL,
        command=installs_table.yview,
    )
    horizontal_scrollbar = ttk.Scrollbar(
        installs_frame,
        orient=tk.HORIZONTAL,
        command=installs_table.xview,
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

    for install in db.get_installs():
        installs_table.insert("", tk.END, values=install)

    ttk.Button(installs_frame, text="Add New Install").grid(
        row=2,
        column=0,
        sticky="e",
        pady=(10, 0),
    )

    root.mainloop()


if __name__ == "__main__":
    main()
