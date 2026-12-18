import tkinter as tk
import unittest


class TkinterAppTestCase(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tkinter display is unavailable: {exc}")
        self.root.withdraw()

    def tearDown(self):
        if hasattr(self, "root"):
            self.root.destroy()

    def run_until_loading_finishes(self, app):
        def check_loading():
            if app._is_loading:
                self.root.after(20, check_loading)
            else:
                self.root.quit()

        self.root.after(20, check_loading)
        self.root.after(5000, self.root.quit)
        self.root.mainloop()
