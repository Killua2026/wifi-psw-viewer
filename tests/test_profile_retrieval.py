import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from project_setup import add_source_to_path

add_source_to_path()

from wifi_psw_viewer import app as app_module


class WifiProfileRetrievalTests(unittest.TestCase):
    def test_profile_parsing_and_per_profile_failure(self):
        commands = []
        progress = []

        def fake_check_output(command, **_kwargs):
            commands.append(command)
            if command[-1] == "profiles":
                return "All User Profile : Home\nAll User Profile : Open\n"
            if "Home" in command:
                return "Key Content : test-secret\n"
            raise subprocess.CalledProcessError(1, command)

        with (
            patch.object(
                app_module.subprocess,
                "STARTUPINFO",
                return_value=SimpleNamespace(dwFlags=0),
                create=True,
            ),
            patch.object(
                app_module.subprocess,
                "STARTF_USESHOWWINDOW",
                1,
                create=True,
            ),
            patch.object(
                app_module.subprocess,
                "check_output",
                side_effect=fake_check_output,
            ),
        ):
            results = app_module.get_wifi_passwords(
                lambda completed, total: progress.append((completed, total))
            )

        self.assertEqual(
            results,
            [
                ("Home", "test-secret"),
                ("Open", "(Error reading profile)"),
            ],
        )
        self.assertEqual(len(commands), 3)
        self.assertEqual(progress, [(0, 2), (1, 2), (2, 2)])
