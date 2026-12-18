import unittest
from unittest.mock import Mock, patch

from project_setup import add_source_to_path

add_source_to_path()

import wifi_psw_viewer
from wifi_psw_viewer import app as app_module


class AppEntrypointTests(unittest.TestCase):
    def test_main_starts_the_gui(self):
        root = Mock()

        self.assertIs(wifi_psw_viewer.main, app_module.main)
        with (
            patch.object(app_module.sys, "platform", "win32"),
            patch.object(app_module.tk, "Tk", return_value=root) as create_root,
            patch.object(app_module, "WifiViewerApp") as create_app,
        ):
            app_module.main()

        create_root.assert_called_once_with()
        create_app.assert_called_once_with(root)
        root.mainloop.assert_called_once_with()
