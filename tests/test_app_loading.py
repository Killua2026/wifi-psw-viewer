import threading
import time
from unittest.mock import patch

from project_setup import add_source_to_path

add_source_to_path()

from wifi_psw_viewer import app as app_module
from ui_test_support import TkinterAppTestCase


class WifiViewerLoadingTests(TkinterAppTestCase):
    def test_slow_retrieval_keeps_ui_responsive_and_reports_elapsed_time(self):
        calls = []
        progress_snapshots = []
        main_thread_id = threading.get_ident()

        def delayed_retrieval(progress_callback):
            calls.append(threading.get_ident())
            progress_callback(0, 2)
            time.sleep(0.35)
            progress_callback(1, 2)
            time.sleep(0.35)
            progress_callback(2, 2)
            return [("test-network", "test-password")]

        with (
            patch.object(
                app_module, "get_wifi_passwords", side_effect=delayed_retrieval
            ),
            patch.object(app_module, "is_admin", return_value=True),
            patch.object(app_module.messagebox, "showerror") as showerror,
        ):
            app = app_module.WifiViewerApp(self.root)
            self.assertEqual(app.status_var.get(), "Retrieving wifi profiles...")
            self.assertTrue(app.refresh_button.instate(["disabled"]))
            self.assertEqual(str(app.progress_bar.cget("mode")), "indeterminate")
            self.assertEqual(app.progress_var.get(), "0%")

            app.load_data()
            self.root.after(
                100,
                lambda: progress_snapshots.append(
                    (app.progress_var.get(), str(app.progress_bar.cget("mode")))
                ),
            )
            self.root.after(
                450,
                lambda: progress_snapshots.append(
                    (app.progress_var.get(), str(app.progress_bar.cget("mode")))
                ),
            )
            self.run_until_loading_finishes(app)

        self.assertEqual(
            progress_snapshots,
            [("0%", "determinate"), ("50%", "determinate")],
        )
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0], main_thread_id)
        self.assertRegex(app.status_var.get(), r"Loaded 1 networks in \d+\.\d{2}s")
        reported_duration = float(app.status_var.get().rsplit(" ", 1)[-1][:-1])
        self.assertGreaterEqual(reported_duration, 0.70)
        self.assertLess(reported_duration, 5)
        self.assertEqual(app.progress_var.get(), "100%")
        self.assertTrue(app.refresh_button.instate(["!disabled"]))
        showerror.assert_not_called()

    def test_loading_status_flashes_until_retrieval_finishes(self):
        with (
            patch.object(
                app_module,
                "get_wifi_passwords",
                return_value=[("test-network", "test-password")],
            ),
            patch.object(app_module, "is_admin", return_value=True),
        ):
            app = app_module.WifiViewerApp(self.root)
            self.assertEqual(app.status_var.get(), "Retrieving wifi profiles...")

            self.root.after_cancel(app._blink_after_id)
            app._blink_after_id = None
            with patch.object(self.root, "after", return_value="mock-after") as after:
                app._blink_loading_status()
                self.assertEqual(app.status_var.get(), "")
                app._blink_loading_status()
                self.assertEqual(app.status_var.get(), "Retrieving wifi profiles...")

            self.assertEqual(after.call_count, 2)
            app._blink_after_id = None
            self.run_until_loading_finishes(app)

    def test_progress_hides_after_completion_and_returns_on_refresh(self):
        with (
            patch.object(
                app_module,
                "get_wifi_passwords",
                return_value=[("test-network", "test-password")],
            ),
            patch.object(app_module, "is_admin", return_value=True),
        ):
            app = app_module.WifiViewerApp(self.root)
            self.assertTrue(app.root.geometry().startswith("720x420"))
            self.run_until_loading_finishes(app)

            self.assertEqual(app.progress_var.get(), "100%")
            self.assertEqual(app.progress_frame.winfo_manager(), "pack")

            self.root.after(900, self.root.quit)
            self.root.mainloop()
            self.assertEqual(app.progress_frame.winfo_manager(), "")

            app.load_data()
            self.assertEqual(app.progress_frame.winfo_manager(), "pack")
            self.assertEqual(app.progress_var.get(), "0%")
            self.run_until_loading_finishes(app)

    def test_retrieval_error_is_reported_and_refresh_is_reenabled(self):
        error_threads = []
        main_thread_id = threading.get_ident()

        def record_error_thread(*_args):
            error_threads.append(threading.get_ident())

        with (
            patch.object(
                app_module,
                "get_wifi_passwords",
                side_effect=RuntimeError("test failure"),
            ),
            patch.object(
                app_module.messagebox,
                "showerror",
                side_effect=record_error_thread,
            ) as showerror,
        ):
            app = app_module.WifiViewerApp(self.root)
            self.run_until_loading_finishes(app)

        self.assertEqual(app.status_var.get(), "Could not retrieve Wi-Fi profiles.")
        self.assertTrue(app.refresh_button.instate(["!disabled"]))
        showerror.assert_called_once()
        self.assertEqual(error_threads, [main_thread_id])
