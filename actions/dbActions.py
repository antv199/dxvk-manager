import sqlite3


class dbActions:
    def __init__(self):
        self.con = sqlite3.connect("dxvk.db")
        self.cursor = self.con.cursor()

    def create_table(self):
        self.cursor.execute("""CREATE TABLE IF NOT EXISTS dxvk_versions
											(id INTEGER PRIMARY KEY AUTOINCREMENT,
											game_install_name TEXT NOT NULL,
											game_install_location TEXT NOT NULL,
											dxvk_name TEXT NOT NULL,
											dxvk_version TEXT NOT NULL)""")

        self.con.commit()

    def get_installs(self):
        self.cursor.execute(
            """SELECT id, game_install_name, game_install_location,
                      dxvk_name, dxvk_version
               FROM dxvk_versions
               ORDER BY id"""
        )
        return self.cursor.fetchall()

    def add_install(self, game_install_name: str, game_install_location: str, dxvk_name: str, dxvk_version: str):
        self.cursor.execute(
            """INSERT INTO dxvk_versions (game_install_name, game_install_location,
                                           dxvk_name, dxvk_version)
               VALUES (?, ?, ?, ?)""",
            (game_install_name, game_install_location, dxvk_name, dxvk_version),
        )
        self.con.commit()
