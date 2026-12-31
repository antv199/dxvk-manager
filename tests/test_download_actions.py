import io
import os
import shutil
import tarfile
import tempfile
import unittest
import zipfile
from typing import Callable
from unittest.mock import patch

from actions.downloadActions import DownloadActions


class DownloadActionsTests(unittest.TestCase):
    def test_download_file_reports_byte_progress(self):
        class FakeResponse:
            headers = {"content-length": "5"}
            chunk_size_used: int | None = None

            def __enter__(self):
                return self

            def __exit__(
                self,
                _exc_type: object,
                _exc_value: object,
                _traceback: object,
            ) -> None:
                return None

            def raise_for_status(self):
                return None

            def iter_content(self, chunk_size: int):
                self.chunk_size_used = chunk_size
                return iter((b"abc", b"de"))

        with tempfile.TemporaryDirectory() as directory:
            destination = os.path.join(directory, "download.zip")
            response = FakeResponse()
            progress: list[tuple[int, int | None]] = []
            with patch(
                "actions.downloadActions.requests.get",
                return_value=response,
            ):
                DownloadActions().download_file(
                    "https://example.test/download.zip",
                    destination,
                    lambda downloaded, total: progress.append(
                        (downloaded, total)
                    ),
                )

            with open(destination, "rb") as downloaded:
                self.assertEqual(downloaded.read(), b"abcde")
            self.assertEqual(response.chunk_size_used, 8192)
            self.assertEqual(progress, [(0, 5), (3, 5), (5, 5)])

    def test_release_archive_url_uses_selected_version_asset(self):
        downloader = DownloadActions()
        releases: list[dict[str, object]] = [
            {
                "tag_name": "v3.2.1",
                "assets": [
                    {
                        "name": "dxvk-3.2.1.tar.gz",
                        "browser_download_url": (
                            "https://example.test/dxvk-3.2.1.tar.gz"
                        ),
                    }
                ],
            }
        ]
        with patch.object(
            downloader,
            "get_releases_for_fork",
            return_value=releases,
        ):
            self.assertEqual(
                downloader.get_release_archive_url("vanilla", "v3.2.1"),
                "https://example.test/dxvk-3.2.1.tar.gz",
            )

    def test_multiple_release_archives_are_returned_for_selection(self):
        downloader = DownloadActions()
        releases: list[dict[str, object]] = [
            {
                "tag_name": "v3.2.1",
                "assets": [
                    {
                        "name": "dxvk-3.2.1.tar.gz",
                        "browser_download_url": "https://example.test/standard.tar.gz",
                    },
                    {
                        "name": "dxvk-3.2.1-async.tar.gz",
                        "browser_download_url": "https://example.test/async.tar.gz",
                    },
                    {
                        "name": "DXVK-ALL-MSVC-AVX2.zip",
                        "browser_download_url": "https://example.test/avx2.zip",
                    },
                    {
                        "name": "DXVK-ALL_Source.Code.zip",
                        "browser_download_url": "https://example.test/source.zip",
                    },
                ],
            }
        ]
        with patch.object(
            downloader,
            "get_releases_for_fork",
            return_value=releases,
        ):
            self.assertEqual(
                downloader.get_release_archives("vanilla", "v3.2.1"),
                [
                    (
                        "dxvk-3.2.1.tar.gz",
                        "https://example.test/standard.tar.gz",
                    ),
                    (
                        "dxvk-3.2.1-async.tar.gz",
                        "https://example.test/async.tar.gz",
                    ),
                    (
                        "DXVK-ALL-MSVC-AVX2.zip",
                        "https://example.test/avx2.zip",
                    ),
                ],
            )

    def test_install_release_copies_only_selected_architecture_dlls(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = os.path.join(directory, "release.tar.gz")
            executable_path = os.path.join(directory, "game.exe")
            with open(executable_path, "wb") as executable:
                executable.write(b"")

            with tarfile.open(archive_path, "w:gz") as archive:
                for architecture in ("x32", "x64"):
                    content = f"{architecture}-dll".encode()
                    info = tarfile.TarInfo(
                        f"dxvk-3.2.1/{architecture}/d3d11.dll"
                    )
                    info.size = len(content)
                    archive.addfile(info, io.BytesIO(content))

            downloader = DownloadActions()

            def copy_test_archive(
                _url: str,
                destination: str,
                _progress_callback: (
                    Callable[[int, int | None], None] | None
                ) = None,
            ) -> None:
                shutil.copyfile(archive_path, destination)

            with patch.object(
                downloader,
                "download_file",
                side_effect=copy_test_archive,
            ):
                downloader.install_release(
                    "vanilla",
                    "v3.2.1",
                    "x32",
                    executable_path,
                    ("dxvk-3.2.1.tar.gz", "https://example.test/dxvk.tar.gz"),
                )

            with open(os.path.join(directory, "d3d11.dll"), "rb") as installed:
                self.assertEqual(installed.read(), b"x32-dll")

    def test_install_release_reads_selected_architecture_from_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = os.path.join(directory, "release.zip")
            executable_path = os.path.join(directory, "game.exe")
            with open(executable_path, "wb") as executable:
                executable.write(b"")

            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("DXVK/x32/dxgi.dll", b"x32-dll")
                archive.writestr("DXVK/x64/dxgi.dll", b"x64-dll")

            downloader = DownloadActions()

            def copy_test_archive(
                _url: str,
                destination: str,
                _progress_callback: (
                    Callable[[int, int | None], None] | None
                ) = None,
            ) -> None:
                shutil.copyfile(archive_path, destination)

            with patch.object(
                downloader,
                "download_file",
                side_effect=copy_test_archive,
            ):
                downloader.install_release(
                    "dxvk-all",
                    "DXVK-ALL-2.6.10-1",
                    "x64",
                    executable_path,
                    ("DXVK-ALL-MSVC-AVX2.zip", "https://example.test/dxvk.zip"),
                )

            with open(os.path.join(directory, "dxgi.dll"), "rb") as installed:
                self.assertEqual(installed.read(), b"x64-dll")


if __name__ == "__main__":
    unittest.main()
