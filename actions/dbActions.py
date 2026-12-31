import sqlite3


class dbActions:
    def __init__(self):
        self.con = sqlite3.connect("dxvk.db")
        self.cursor = self.con.cursor()

    def create_table(self):
        self.cursor.execute("""CREATE TABLE IF NOT EXISTS dxvk_versions
											(id INTEGER PRIMARY KEY AUTOINCREMENT,
											game_install_name TEXT NOT NULL,
											game_exec_location TEXT NOT NULL,
											architecture TEXT NOT NULL DEFAULT 'x64',
											dxvk_name TEXT NOT NULL,
											dxvk_version TEXT NOT NULL)""")

        self.cursor.execute("PRAGMA table_info(dxvk_versions)")
        columns = {row[1] for row in self.cursor.fetchall()}
        if "architecture" not in columns:
            self.cursor.execute(
                """ALTER TABLE dxvk_versions
                   ADD COLUMN architecture TEXT NOT NULL DEFAULT 'x64'"""
            )
        self.con.commit()

    def get_installs(self):
        self.cursor.execute("""SELECT id, game_install_name, game_exec_location,
                      architecture, dxvk_name, dxvk_version
               FROM dxvk_versions
               ORDER BY id""")
        return self.cursor.fetchall()

    def add_install(
        self,
        game_install_name: str,
        game_exec_location: str,
        architecture: str,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.cursor.execute(
            """INSERT INTO dxvk_versions (game_install_name, game_exec_location,
                                           architecture, dxvk_name, dxvk_version)
               VALUES (?, ?, ?, ?, ?)""",
            (
                game_install_name,
                game_exec_location,
                architecture,
                dxvk_name,
                dxvk_version,
            ),
        )
        self.con.commit()

    def update_install(
        self,
        install_id: int,
        game_install_name: str,
        game_exec_location: str,
        architecture: str,
    ):
        self.cursor.execute(
            """UPDATE dxvk_versions
               SET game_install_name = ?, game_exec_location = ?, architecture = ?
               WHERE id = ?""",
            (
                game_install_name,
                game_exec_location,
                architecture,
                install_id,
            ),
        )
        self.con.commit()

    def update_dxvk(
        self,
        install_id: int,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.cursor.execute(
            """UPDATE dxvk_versions
               SET dxvk_name = ?, dxvk_version = ?
               WHERE id = ?""",
            (dxvk_name, dxvk_version, install_id),
        )
        self.con.commit()

    def remove_install(self, install_id: int):
        self.cursor.execute(
            """DELETE FROM dxvk_versions WHERE id = ?""",
            (install_id,),
        )
        self.con.commit()
