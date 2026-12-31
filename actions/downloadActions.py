import os
import tempfile
import tarfile
import zipfile
from typing import Callable, TypeGuard, cast
from urllib.parse import quote, unquote, urlparse

import requests

_dxvk_releases: dict[str, dict[str, str]] = {
    "vanilla": {
      "github": "doitsujin/dxvk"
    },
    "dxvk-all": {
        "github": "Digger1955/dxvk-all",
    },
    "dxvk-gplasync": {
        "gitlab": "Ph42oN/dxvk-gplasync",
    },
}


def _is_string_object_dict(value: object) -> TypeGuard[dict[str, object]]:
    if not isinstance(value, dict):
        return False
    fields = cast(dict[object, object], value)
    return all(isinstance(key, str) for key in fields)


def _is_object_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)

def get_available_dxvk_forks() -> list[str]:
		return list(_dxvk_releases.keys())

class DownloadActions:
    def __init__(self):
        self.github = self.GitHub()
        self.gitlab = self.GitLab()

    def get_available_dxvk_forks(self) -> list[str]:
        return list(_dxvk_releases)

    def download_file(
        self,
        url: str,
        dest_path: str,
        progress_callback: Callable[[int, int | None], None] | None = None,
    ) -> None:
        with requests.get(url, stream=True) as response:
            response.raise_for_status()
            content_length = response.headers.get("content-length")
            try:
                total_bytes = (
                    int(content_length) if content_length is not None else None
                )
                if total_bytes is not None and total_bytes <= 0:
                    total_bytes = None
            except ValueError:
                total_bytes = None

            downloaded_bytes = 0
            if progress_callback:
                progress_callback(downloaded_bytes, total_bytes)
            with open(dest_path, "wb") as file:
                for chunk in response.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    file.write(chunk)
                    downloaded_bytes += len(chunk)
                    if progress_callback:
                        progress_callback(downloaded_bytes, total_bytes)

    def extract_tar_gz(self, file_path: str, extract_to: str):
        with tarfile.open(file_path, "r:gz") as tar:
            tar.extractall(path=extract_to)

    def get_latest_release(self, repo_host: str, repo: str):
        provider = self._get_provider(repo_host)
        return provider.get_latest_release(repo)

    def get_releases(
        self,
        repo_host: str,
        repo: str,
    ) -> list[dict[str, object]]:
        provider = self._get_provider(repo_host)
        return provider.get_releases(repo)

    def get_releases_for_fork(
        self,
        fork_name: str,
    ) -> list[dict[str, object]]:
        repo_host, repo = self.get_fork_repository(fork_name)
        return self.get_releases(repo_host, repo)

    def get_fork_repository(self, fork_name: str) -> tuple[str, str]:
        sources = _dxvk_releases.get(fork_name)
        if not sources:
            raise ValueError(f"Unknown DXVK fork: {fork_name}")
        if len(sources) != 1:
            raise ValueError(
                f"DXVK fork {fork_name} must map to exactly one repository."
            )
        return next(iter(sources.items()))

    def get_release_page_url(self, fork_name: str, version: str) -> str:
        repo_host, repo = self.get_fork_repository(fork_name)
        provider = self._get_provider(repo_host)
        return provider.get_release_page_url(repo, version)

    def get_release_archives(
        self,
        fork_name: str,
        version: str,
    ) -> list[tuple[str, str]]:
        releases = self.get_releases_for_fork(fork_name)
        release = next(
            (
                item
                for item in releases
                if item.get("tag_name") == version
            ),
            None,
        )
        if release is None:
            raise ValueError(f"Release {version} was not found for {fork_name}.")

        archives: list[tuple[str, str]] = []
        assets = release.get("assets")
        if _is_string_object_dict(assets):
            links = assets.get("links")
        else:
            links = assets

        asset_entries: list[object] = (
            links if _is_object_list(links) else []
        )
        for asset in asset_entries:
            if not _is_string_object_dict(asset):
                continue
            url = asset.get("browser_download_url") or asset.get(
                "direct_asset_url"
            ) or asset.get("url")
            name = asset.get("name")
            if not isinstance(url, str):
                continue
            if not isinstance(name, str) or not name:
                name = unquote(os.path.basename(urlparse(url).path))
            normalized_name = name.lower().replace(" ", ".")
            if (
                normalized_name.endswith((".tar.gz", ".zip"))
                and "source.code" not in normalized_name
                and "source_code" not in normalized_name
            ):
                archives.append((name, url))

        if not archives:
            raise ValueError(
                f"No .tar.gz or .zip download was found for {fork_name} "
                f"{version}."
            )
        return archives

    def get_release_archive_url(self, fork_name: str, version: str) -> str:
        archives = self.get_release_archives(fork_name, version)
        if len(archives) > 1:
            raise ValueError(
                f"Multiple archive downloads were found for {fork_name} "
                f"{version}; choose one before installing."
            )
        return archives[0][1]

    def install_release(
        self,
        fork_name: str,
        version: str,
        architecture: str,
        game_exec_location: str,
        archive: tuple[str, str] | None = None,
        progress_callback: Callable[[int, int | None], None] | None = None,
    ) -> None:
        if architecture not in ("x32", "x64"):
            raise ValueError(f"Unsupported game architecture: {architecture}")

        install_directory = os.path.dirname(os.path.abspath(game_exec_location))
        if not os.path.isfile(game_exec_location):
            raise ValueError("The selected game executable does not exist.")

        if archive is None:
            archives = self.get_release_archives(fork_name, version)
            if len(archives) > 1:
                raise ValueError(
                    f"Multiple downloads were found for {fork_name} {version}; "
                    "choose one before installing."
                )
            archive = archives[0]

        archive_name, archive_url = archive
        with tempfile.TemporaryDirectory() as temporary_directory:
            if archive_name.lower().endswith(".zip"):
                archive_path = os.path.join(temporary_directory, "dxvk.zip")
            elif archive_name.lower().endswith(".tar.gz"):
                archive_path = os.path.join(temporary_directory, "dxvk.tar.gz")
            else:
                raise ValueError(
                    f"Unsupported DXVK archive format: {archive_name}"
                )
            self.download_file(
                archive_url,
                archive_path,
                progress_callback,
            )
            if archive_name.lower().endswith(".zip"):
                dlls = self._read_zip_architecture_dlls(
                    archive_path,
                    architecture,
                )
            else:
                dlls = self._read_architecture_dlls(
                    archive_path,
                    architecture,
                )
            self._copy_dlls(dlls, install_directory)

    @staticmethod
    def _read_architecture_dlls(
        archive_path: str,
        architecture: str,
    ) -> dict[str, bytes]:
        dlls: dict[str, bytes] = {}
        with tarfile.open(archive_path, "r:gz") as archive:
            for member in archive.getmembers():
                parts = member.name.replace("\\", "/").split("/")
                if (
                    architecture not in parts
                    or not member.isfile()
                    or not parts[-1].lower().endswith(".dll")
                ):
                    continue
                dll_name = parts[-1]
                if dll_name in dlls:
                    raise ValueError(
                        f"Duplicate {dll_name} files found in the archive."
                    )
                file_object = archive.extractfile(member)
                if file_object is None:
                    raise ValueError(
                        f"Unable to read {dll_name} from the DXVK archive."
                    )
                with file_object:
                    dlls[dll_name] = file_object.read()

        if not dlls:
            raise ValueError(
                f"No DLL files were found in the {architecture} archive folder."
            )
        return dlls

    @staticmethod
    def _read_zip_architecture_dlls(
        archive_path: str,
        architecture: str,
    ) -> dict[str, bytes]:
        dlls: dict[str, bytes] = {}
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                parts = member.filename.replace("\\", "/").split("/")
                if (
                    architecture not in parts
                    or member.is_dir()
                    or not parts[-1].lower().endswith(".dll")
                ):
                    continue
                dll_name = parts[-1]
                if dll_name in dlls:
                    raise ValueError(
                        f"Duplicate {dll_name} files found in the archive."
                    )
                with archive.open(member) as file:
                    dlls[dll_name] = file.read()

        if not dlls:
            raise ValueError(
                f"No DLL files were found in the {architecture} archive folder."
            )
        return dlls

    @staticmethod
    def _copy_dlls(dlls: dict[str, bytes], install_directory: str) -> None:
        staged_files: list[tuple[str, str]] = []
        try:
            for dll_name, contents in dlls.items():
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    dir=install_directory,
                    prefix=f".{dll_name}.",
                    suffix=".tmp",
                    delete=False,
                ) as staged_file:
                    staged_file.write(contents)
                    staged_files.append((staged_file.name, dll_name))
            for staged_path, dll_name in staged_files:
                os.replace(
                    staged_path,
                    os.path.join(install_directory, dll_name),
                )
        finally:
            for staged_path, _ in staged_files:
                if os.path.exists(staged_path):
                    os.remove(staged_path)

    def get_versions_for_fork(self, fork_name: str) -> list[str]:
        releases = self.get_releases_for_fork(fork_name)
        versions: list[str] = []
        for release in releases:
            version = release.get("tag_name")
            if not isinstance(version, str) or not version:
                raise ValueError(
                    f"A release for {fork_name} has no version tag."
                )
            versions.append(version)
        return versions

		# Private methods
    # --------------------------------------
    def _get_provider(self, repo_host: str):
        if repo_host == "github":
            return self.github
        if repo_host == "gitlab":
            return self.gitlab
        raise ValueError(f"Unsupported repository host: {repo_host}")

    class GitHub:
        def get_release_page_url(self, repo: str, version: str) -> str:
            project = quote(repo, safe="/")
            tag = quote(version, safe="")
            return f"https://github.com/{project}/releases/tag/{tag}"

        def get_latest_release(self, repo: str):
            url = f"https://api.github.com/repos/{repo}/releases/latest"
            response = requests.get(url)
            if response.status_code == 200:
                return response.json()
            else:
                raise Exception(
                    f"Failed to fetch latest release for {repo}. Status code: {response.status_code}"
                )

        def get_releases(self, repo: str) -> list[dict[str, object]]:
            url = f"https://api.github.com/repos/{repo}/releases"
            response = requests.get(url)
            response.raise_for_status()
            return response.json()

    class GitLab:
        def get_release_page_url(self, repo: str, version: str) -> str:
            project = quote(repo, safe="/")
            tag = quote(version, safe="")
            return f"https://gitlab.com/{project}/-/releases/{tag}"

        def get_latest_release(self, repo: str):
            project = quote(repo, safe="")
            url = f"https://gitlab.com/api/v4/projects/{project}/releases"
            response = requests.get(url)
            if response.status_code == 200:
                releases = response.json()
                if releases:
                    return releases[0]  # Return the latest release
                else:
                    raise Exception(f"No releases found for {repo}.")
            else:
                raise Exception(
                    f"Failed to fetch latest release for {repo}. Status code: {response.status_code}"
                )

        def get_releases(self, repo: str) -> list[dict[str, object]]:
            project = quote(repo, safe="")
            url = f"https://gitlab.com/api/v4/projects/{project}/releases"
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
