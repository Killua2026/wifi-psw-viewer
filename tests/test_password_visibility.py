import csv
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from project_setup import add_source_to_path

add_source_to_path()

from wifi_psw_viewer import app as app_module
from ui_test_support import TkinterAppTestCase


class WifiPasswordVisibilityTests(TkinterAppTestCase):
    def test_passwords_toggle_independently_and_copy_export_remain_unmasked(self):
        networks = [("Home", "home-secret"), ("Office", "office-secret")]

        with (
            patch.object(app_module, "get_wifi_passwords", return_value=networks),
            patch.object(app_module, "is_admin", return_value=True),
        ):
            app = app_module.WifiViewerApp(self.root)
            self.run_until_loading_finishes(app)

        home_id, office_id = app.tree.get_children()
        self.assertEqual(
            app.tree.item(home_id, "values"), ("Home", "********", "Show")
        )
        self.assertEqual(
            app.tree.item(office_id, "values"), ("Office", "********", "Show")
        )

        def click_visibility(item_id):
            with (
                patch.object(app.tree, "identify_region", return_value="cell"),
                patch.object(app.tree, "identify_column", return_value="#3"),
                patch.object(app.tree, "identify_row", return_value=item_id),
            ):
                return app._toggle_password_cell(SimpleNamespace(x=0, y=0))

        self.assertEqual(click_visibility(home_id), "break")
        self.assertEqual(
            app.tree.item(home_id, "values"), ("Home", "home-secret", "Hide")
        )
        self.assertEqual(
            app.tree.item(office_id, "values"), ("Office", "********", "Show")
        )

        self.assertEqual(click_visibility(office_id), "break")
        self.assertEqual(click_visibility(home_id), "break")
        self.assertEqual(
            app.tree.item(home_id, "values"), ("Home", "********", "Show")
        )
        self.assertEqual(
            app.tree.item(office_id, "values"), ("Office", "office-secret", "Hide")
        )

        app.tree.selection_set(home_id)
        with (
            patch.object(self.root, "clipboard_clear"),
            patch.object(self.root, "clipboard_append") as clipboard_append,
            patch.object(self.root, "update"),
        ):
            app.copy_selected()
        clipboard_append.assert_called_once_with("home-secret")

        with tempfile.TemporaryDirectory() as directory:
            export_path = Path(directory) / "networks.csv"
            with patch.object(
                app_module.filedialog,
                "asksaveasfilename",
                return_value=str(export_path),
            ):
                app.export_csv()

            with export_path.open(newline="", encoding="utf-8") as file:
                exported_rows = list(csv.reader(file))

        self.assertEqual(
            exported_rows,
            [
                ["Wi-Fi Network (SSID)", "Password"],
                ["Home", "home-secret"],
                ["Office", "office-secret"],
            ],
        )
