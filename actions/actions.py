from typing import Callable

from .gameActions import game
from .downloadActions import DownloadActions


class actions:
    def __init__(self):
        self.games = game()
        self.downloads = DownloadActions()

    def create_table(self):
        self.games.create_table()

    def get_installs(self):
        return self.games.get_installs()

    def add_game(
        self,
        game_install_name: str,
        game_install_location: str,
        architecture: str,
        dxvk_name: str,
        dxvk_version: str,
    ):
        self.games.add_game(
            game_install_name,
            game_install_location,
            architecture,
            dxvk_name,
            dxvk_version,
        )

    def update_game(
        self,
        install_id: int,
        game_install_name: str,
        game_install_location: str,
        architecture: str,
    ):
        self.games.update_game(
            install_id,
            game_install_name,
            game_install_location,
            architecture,
        )

    def install_dxvk(
        self,
        install_id: int,
        game_exec_location: str,
        architecture: str,
        fork_name: str,
        version: str,
        archive: tuple[str, str],
        progress_callback: Callable[[int, int | None], None] | None = None,
    ):
        self.download_dxvk(
            game_exec_location,
            architecture,
            fork_name,
            version,
            archive,
            progress_callback,
        )
        self.save_dxvk_selection(install_id, fork_name, version)

    def download_dxvk(
        self,
        game_exec_location: str,
        architecture: str,
        fork_name: str,
        version: str,
        archive: tuple[str, str],
        progress_callback: Callable[[int, int | None], None] | None = None,
    ) -> None:
        self.downloads.install_release(
            fork_name,
            version,
            architecture,
            game_exec_location,
            archive,
            progress_callback,
        )

    def save_dxvk_selection(
        self,
        install_id: int,
        fork_name: str,
        version: str,
    ) -> None:
        self.games.update_dxvk(install_id, fork_name, version)

    def remove_install(self, install_id: int):
        self.games.remove_game(install_id)

    def get_available_dxvk_forks(self) -> list[str]:
        return self.downloads.get_available_dxvk_forks()

    def get_versions_for_fork(
        self,
        fork_name: str,
    ) -> list[str]:
        return self.downloads.get_versions_for_fork(fork_name)

    def get_fork_repository(self, fork_name: str) -> tuple[str, str]:
        return self.downloads.get_fork_repository(fork_name)

    def get_release_page_url(self, fork_name: str, version: str) -> str:
        return self.downloads.get_release_page_url(fork_name, version)

    def get_release_archives(
        self,
        fork_name: str,
        version: str,
    ) -> list[tuple[str, str]]:
        return self.downloads.get_release_archives(fork_name, version)
