from pathlib import Path
import sys


def main():
    source_directory = Path(__file__).resolve().parent / "src"
    sys.path.insert(0, str(source_directory))

    from wifi_psw_viewer import main as app_main

    app_main()


if __name__ == "__main__":
    main()
