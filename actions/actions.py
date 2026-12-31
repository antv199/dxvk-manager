from .gameActions import game


class actions:
    def __init__(self):
        self.games = game()

    def create_table(self):
        self.games.create_table()

    def get_installs(self):
        return self.games.get_installs()

    def add_game(
        self,
        game_install_name: str,
        game_install_location: str,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.games.add_game(
            game_install_name,
            game_install_location,
            dxvk_name,
            dxvk_version,
        )
