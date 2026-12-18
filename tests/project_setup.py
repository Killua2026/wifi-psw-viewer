import sys
from pathlib import Path


def add_source_to_path():
    source_directory = str(Path(__file__).resolve().parent.parent / "src")
    if source_directory not in sys.path:
        sys.path.insert(0, source_directory)
