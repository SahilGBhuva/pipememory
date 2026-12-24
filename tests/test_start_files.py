"""Start files for non-developers."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_start_files_exist_with_right_names():
    assert (ROOT / "START PipeMemory.command").is_file()
    assert (ROOT / "START PipeMemory.bat").is_file()

def test_start_files_have_ready_and_error_lines():
    mac = (ROOT / "START PipeMemory.command").read_text(encoding="utf-8")
    win = (ROOT / "START PipeMemory.bat").read_text(encoding="utf-8")
    for text in (mac, win):
        assert "Python 3 is not installed. Install it from python.org, then run this file again." in text
        assert "Could not install the needed packages. Check your internet connection and try again." in text
        assert "PipeMemory is running. Close this window to stop it." in text
        assert "requirements.txt" in text

def test_docs_describe_start_path():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    doc = (ROOT / "docs" / "Using PipeMemory.md").read_text(encoding="utf-8")
    assert "START PipeMemory" in readme or "START PipeMemory" in doc