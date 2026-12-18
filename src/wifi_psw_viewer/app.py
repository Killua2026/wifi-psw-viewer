import csv
import ctypes
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from collections.abc import Callable
from tkinter import filedialog, messagebox, ttk


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller."""
    base_path = getattr(
        sys,
        "_MEIPASS",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
    )
    return os.path.join(base_path, relative_path)


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def get_wifi_passwords(
    progress_callback: Callable[[int, int], None] | None = None,
) -> list[tuple[str, str]]:
    """Fetch all saved Wi-Fi profiles and their passwords via netsh."""
    results = []
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    profiles_output = subprocess.check_output(
        ["netsh", "wlan", "show", "profiles"],
        text=True,
        errors="ignore",
        startupinfo=startupinfo,
    )
    profiles = re.findall(r"All User Profile\s*:\s*(.*)", profiles_output)
    total_profiles = len(profiles)
    if progress_callback is not None:
        progress_callback(0, total_profiles)

    for completed_profiles, profile in enumerate(profiles, start=1):
        name = profile.strip()
        try:
            detail_output = subprocess.check_output(
                ["netsh", "wlan", "show", "profile", name, "key=clear"],
                text=True,
                errors="ignore",
                startupinfo=startupinfo,
            )
            match = re.search(r"Key Content\s*:\s*(.*)", detail_output)
            password = match.group(1).strip() if match else "(No password / Open)"
            results.append((name, password))
        except subprocess.CalledProcessError:
            results.append((name, "(Error reading profile)"))
        if progress_callback is not None:
            progress_callback(completed_profiles, total_profiles)

    return results


class WifiViewerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Saved Wi-Fi Passwords")
        self.root.geometry("720x420")
        self.root.minsize(720, 320)

        # Load custom icon if available
        icon_file = resource_path("wifi.ico")
        if os.path.exists(icon_file):
            try:
                self.root.iconbitmap(icon_file)
            except tk.TclError:
                pass

        self.all_networks = []
        self._revealed_profiles = set()
        self._tree_rows = {}
        self._load_results = queue.Queue()
        self._is_loading = False
        self._loading_text_visible = True
        self._blink_after_id = None
        self._progress_hide_after_id = None
        self.build_ui()
        self.root.bind("<Destroy>", self._on_root_destroy, add="+")
        self.load_data()

    def build_ui(self):
        # Top search bar
        top_frame = ttk.Frame(self.root, padding=(10, 10, 10, 5))
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Search:").pack(side=tk.LEFT, padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.filter_rows())
        search_entry = ttk.Entry(top_frame, textvariable=self.search_var)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        search_entry.focus()

        self.refresh_button = ttk.Button(
            top_frame, text="Refresh", command=self.load_data
        )
        self.refresh_button.pack(side=tk.LEFT, padx=(8, 0))

        # Table area
        table_frame = ttk.Frame(self.root, padding=(10, 5, 10, 5))
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("ssid", "password", "visibility")
        self.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse"
        )
        self.tree.heading("ssid", text="Wi-Fi Network (SSID)")
        self.tree.heading("password", text="Password")
        self.tree.heading("visibility", text="Visibility")
        self.tree.column("ssid", width=250, anchor=tk.W)
        self.tree.column("password", width=250, anchor=tk.W)
        self.tree.column("visibility", width=75, anchor=tk.CENTER, stretch=False)

        scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Button-1>", self._toggle_password_cell)
        self.tree.bind("<Double-1>", self._copy_from_double_click)

        # Bottom action bar
        bottom_frame = ttk.Frame(self.root, padding=(10, 5, 10, 10))
        bottom_frame.pack(fill=tk.X)

        self.status_var = tk.StringVar(value="Ready")
        self.status_label = ttk.Label(
            bottom_frame, textvariable=self.status_var, width=0
        )
        self.status_label.pack(side=tk.LEFT)

        self.progress_frame = ttk.Frame(bottom_frame)
        self.progress_bar = ttk.Progressbar(
            self.progress_frame,
            length=120,
            mode="indeterminate",
            maximum=100,
            value=0,
        )
        self.progress_bar.pack(side=tk.LEFT, padx=(0, 4))

        self.progress_var = tk.StringVar(value="0%")
        ttk.Label(self.progress_frame, textvariable=self.progress_var, width=5).pack(
            side=tk.LEFT
        )
        self.progress_frame.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Button(
            bottom_frame, text="Copy Password", command=self.copy_selected
        ).pack(side=tk.RIGHT)

        ttk.Button(
            bottom_frame, text="Export CSV", command=self.export_csv
        ).pack(side=tk.RIGHT, padx=(0, 8))

    def load_data(self):
        if self._is_loading:
            return

        self._is_loading = True
        self._loading_text_visible = True
        self._show_progress()
        self.status_label.configure(width=28)
        self.status_var.set("Retrieving wifi profiles...")
        self._blink_after_id = self.root.after(500, self._blink_loading_status)
        self.refresh_button.configure(state=tk.DISABLED)
        self.progress_var.set("0%")
        self.progress_bar.configure(mode="indeterminate", maximum=100, value=0)
        self.progress_bar.start()
        started_at = time.perf_counter()
        threading.Thread(
            target=self._retrieve_data, args=(started_at,), daemon=True
        ).start()
        self.root.after(50, self._finish_loading)

    def _blink_loading_status(self):
        if not self._is_loading:
            return

        self._loading_text_visible = not self._loading_text_visible
        self.status_var.set(
            "Retrieving wifi profiles..." if self._loading_text_visible else ""
        )
        self._blink_after_id = self.root.after(500, self._blink_loading_status)

    def _report_progress(self, completed, total):
        self._load_results.put(("progress", completed, total))

    def _update_progress(self, completed, total):
        self.progress_bar.stop()
        maximum = max(total, 1)
        value = completed if total else maximum
        self.progress_bar.configure(
            mode="determinate", maximum=maximum, value=value
        )
        percentage = 100 if total == 0 else int(completed * 100 / total)
        self.progress_var.set(f"{percentage}%")

    def _retrieve_data(self, started_at):
        try:
            result = get_wifi_passwords(self._report_progress)
        except Exception as exc:
            self._load_results.put(("error", exc, started_at))
        else:
            self._load_results.put(("result", result, started_at))

    def _finish_loading(self):
        while True:
            try:
                event = self._load_results.get_nowait()
            except queue.Empty:
                self.root.after(50, self._finish_loading)
                return

            if event[0] == "progress":
                self._update_progress(event[1], event[2])
                continue
            break

        event_type, payload, started_at = event
        self._stop_loading_indicators()
        self.refresh_button.configure(state=tk.NORMAL)
        self.status_label.configure(width=0)
        if event_type == "error":
            self.progress_var.set("")
            self.progress_bar.configure(
                mode="determinate", maximum=100, value=0
            )
            self._hide_progress()
            self.status_var.set("Could not retrieve Wi-Fi profiles.")
            messagebox.showerror(
                "Error", f"Could not retrieve Wi-Fi profiles:\n{payload}"
            )
            return

        self.progress_bar.configure(mode="determinate", maximum=100, value=100)
        self.progress_var.set("100%")
        self._progress_hide_after_id = self.root.after(
            800, self._hide_progress
        )
        self.all_networks = payload
        self.filter_rows()
        elapsed = time.perf_counter() - started_at
        if not is_admin():
            self.status_var.set(
                f"Loaded {len(self.all_networks)} networks in {elapsed:.2f}s "
                "(run as Admin if passwords are hidden)"
            )
        else:
            self.status_var.set(
                f"Loaded {len(self.all_networks)} networks in {elapsed:.2f}s"
            )

    def _stop_loading_indicators(self):
        self._is_loading = False
        self.progress_bar.stop()
        if self._blink_after_id is not None:
            self.root.after_cancel(self._blink_after_id)
            self._blink_after_id = None

    def _show_progress(self):
        if self._progress_hide_after_id is not None:
            self.root.after_cancel(self._progress_hide_after_id)
            self._progress_hide_after_id = None
        if not self.progress_frame.winfo_manager():
            self.progress_frame.pack(side=tk.LEFT, padx=(8, 0))

    def _hide_progress(self):
        self.progress_frame.pack_forget()
        self._progress_hide_after_id = None

    def _on_root_destroy(self, event):
        if (
            event.widget is self.root
            and self._progress_hide_after_id is not None
        ):
            self.root.after_cancel(self._progress_hide_after_id)
            self._progress_hide_after_id = None

    def filter_rows(self):
        query = self.search_var.get().lower().strip()
        for row in self.tree.get_children():
            self.tree.delete(row)
        self._tree_rows.clear()

        for ssid, password in self.all_networks:
            if query in ssid.lower() or query in password.lower():
                item_id = self.tree.insert(
                    "", tk.END, values=self._display_row_values(ssid, password)
                )
                self._tree_rows[item_id] = (ssid, password)

    def _display_row_values(self, ssid, password):
        if password.startswith("("):
            return ssid, password, ""
        if ssid in self._revealed_profiles:
            return ssid, password, "Hide"
        return ssid, "********", "Show"

    def _toggle_password_cell(self, event):
        if (
            self.tree.identify_region(event.x, event.y) != "cell"
            or self.tree.identify_column(event.x) != "#3"
        ):
            return

        item_id = self.tree.identify_row(event.y)
        row = self._tree_rows.get(item_id)
        if row is None:
            return

        ssid, password = row
        if password.startswith("("):
            return

        self.tree.selection_set(item_id)
        if ssid in self._revealed_profiles:
            self._revealed_profiles.remove(ssid)
        else:
            self._revealed_profiles.add(ssid)
        self.tree.item(item_id, values=self._display_row_values(ssid, password))
        return "break"

    def _copy_from_double_click(self, event):
        if self.tree.identify_column(event.x) != "#3":
            self.copy_selected()

    def copy_selected(self):
        selected = self.tree.selection()
        if not selected:
            self.status_var.set("Select a network first.")
            return

        row = self._tree_rows.get(selected[0])
        if row is None:
            self.status_var.set("Select a network first.")
            return

        ssid, password = row
        if password.startswith("("):
            self.status_var.set(f"No valid password to copy for '{ssid}'.")
            return

        self.root.clipboard_clear()
        self.root.clipboard_append(password)
        self.root.update()
        self.status_var.set(f"Copied password for '{ssid}'!")

    def export_csv(self):
        rows = [
            self._tree_rows[item]
            for item in self.tree.get_children()
            if item in self._tree_rows
        ]
        if not rows:
            self.status_var.set("No networks to export.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="wifi_passwords.csv",
            title="Export Wi-Fi Passwords to CSV",
        )
        if not file_path:
            return

        try:
            with open(file_path, mode="w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["Wi-Fi Network (SSID)", "Password"])
                writer.writerows(rows)
            self.status_var.set(f"Exported {len(rows)} networks to CSV!")
        except Exception as exc:
            messagebox.showerror("Export Error", f"Could not save CSV file:\n{exc}")


def main():
    if sys.platform != "win32":
        print("This script only works on Windows.")
        raise SystemExit(1)

    root = tk.Tk()
    WifiViewerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()