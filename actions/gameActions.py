from .dbActions import dbActions


class game:
    def __init__(self):
        self.db = dbActions()

    def create_table(self):
        self.db.create_table()

    def get_installs(self):
        return self.db.get_installs()

    def add_game(
        self,
        game_install_name: str,
        game_exec_location: str,
        architecture: str,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.db.add_install(
            game_install_name,
            game_exec_location,
            architecture,
            dxvk_name,
            dxvk_version,
        )

    def update_game(
        self,
        install_id: int,
        game_install_name: str,
        game_exec_location: str,
        architecture: str,
    ):
        self.db.update_install(
            install_id,
            game_install_name,
            game_exec_location,
            architecture,
        )

    def update_dxvk(
        self,
        install_id: int,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.db.update_dxvk(install_id, dxvk_name, dxvk_version)

    def remove_game(self, install_id: int):
        self.db.remove_install(install_id)
