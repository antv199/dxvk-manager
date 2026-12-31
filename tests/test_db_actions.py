import sqlite3
import unittest

from actions.dbActions import dbActions


class DatabaseActionsTests(unittest.TestCase):
    def setUp(self):
        self.db = dbActions.__new__(dbActions)
        self.db.con = sqlite3.connect(":memory:")
        self.db.cursor = self.db.con.cursor()

    def tearDown(self):
        self.db.con.close()

    def test_create_table_adds_x64_default_to_existing_rows(self):
        self.db.cursor.execute(
            """CREATE TABLE dxvk_versions (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   game_install_name TEXT NOT NULL,
                   game_exec_location TEXT NOT NULL,
                   dxvk_name TEXT NOT NULL,
                   dxvk_version TEXT NOT NULL
               )"""
        )
        self.db.cursor.execute(
            """INSERT INTO dxvk_versions
               (game_install_name, game_exec_location, dxvk_name, dxvk_version)
               VALUES ('Legacy game', 'game.exe', '', '')"""
        )
        self.db.con.commit()

        self.db.create_table()

        self.assertEqual(
            self.db.get_installs(),
            [(1, "Legacy game", "game.exe", "x64", "", "")],
        )

    def test_update_install_updates_only_selected_entry(self):
        self.db.create_table()
        self.db.add_install("First", "first.exe", "x32", "", "")
        self.db.add_install("Second", "second.exe", "x64", "", "")

        self.db.update_install(1, "Renamed", "renamed.exe", "x64")

        self.assertEqual(
            self.db.get_installs(),
            [
                (1, "Renamed", "renamed.exe", "x64", "", ""),
                (2, "Second", "second.exe", "x64", "", ""),
            ],
        )


if __name__ == "__main__":
    unittest.main()
