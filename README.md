# Wi-Fi Password Viewer

A Windows desktop app for viewing saved Wi-Fi network names and passwords. It uses Windows `netsh` and a Tkinter interface.

## Features

- Retrieves saved Wi-Fi profiles and their passwords.
- Loads profiles in the background so the window stays responsive, and shows the retrieval time when loading finishes.
- Flashes the retrieval status and shows an indeterminate indicator until the profile count is known, then displays progress as a percentage. The progress indicator briefly shows 100% after loading, then hides until the next refresh.
- Masks passwords by default, with a per-profile **Show**/**Hide** control.
- Searches network names and passwords as you type.
- Copies a selected password with the **Copy Password** button or by double-clicking its row.
- Exports the currently visible (including filtered) rows to CSV.
- Includes an optional `wifi.ico` window and executable icon.

## Download

You can run the app without installing Python:

1. Go to the [Releases](https://github.com/Killua2026/wifi-psw-viewer/releases) page.
2. Under **Assets**, download `wifi_psw_viewer.exe`.
3. Double-click the file to launch it. (If passwords are hidden for some profiles, right-click the file and choose **Run as administrator**.)

> **Note:** Because the executable is built locally with PyInstaller and is not code-signed, Windows Defender SmartScreen may show an unrecognized app prompt. Click **More info > Run anyway** to open it.

## Requirements

- Windows 10 or Windows 11
- Python 3.12 or newer, with Tkinter available, to run from source
- Administrator privileges may be needed to read passwords for some profiles

## Run from source

From the project directory, run:

```powershell
python run_wifi_psw_viewer.py
```

After installing the project with `uv sync`, the installed command is also available:

```powershell
uv run wifi-psw-viewer
```

The app retrieves profiles at startup. Its status bar shows the number of loaded networks and the retrieval duration.

## Build a Windows executable

Install the build dependency:

```powershell
python -m pip install -r requirements.txt
```

Then build a single-file, windowed executable:

```powershell
python -m PyInstaller --onefile --windowed --name wifi_psw_viewer --icon=wifi.ico --add-data "wifi.ico;." run_wifi_psw_viewer.py
```

The executable will be created at `dist\wifi_psw_viewer.exe`.

## Tests

Run the tests from the project directory:

```powershell
python -m unittest discover -s tests -v
```

The tests use mocked profile data and do not read real saved Wi-Fi passwords. The UI tests require Tkinter; they are skipped if a Tk display cannot be created.

## Security and privacy

Passwords are masked in the table by default, but they are revealed when you use a row's **Show** control. Copying and CSV export still use the actual passwords. The app does not save them unless you explicitly export a CSV, and exported CSV files are not encrypted. Store exports securely and only inspect profiles on devices and networks you are authorized to access.

## Future improvements

- Investigate ways to reduce Wi-Fi profile retrieval time, particularly when many profiles are saved.

## Project structure

```text
wifi-psw-viewer/
├── run_wifi_psw_viewer.py
├── wifi.ico
├── requirements.txt
├── pyproject.toml
├── uv.lock
├── tests/
│   ├── ui_test_support.py
│   ├── project_setup.py
│   ├── test_app_entrypoint.py
│   ├── test_app_loading.py
│   ├── test_password_visibility.py
│   └── test_profile_retrieval.py
├── src/
│   └── wifi_psw_viewer/
│       ├── __init__.py
│       └── app.py
├── AGENTS.md
└── README.md
```
