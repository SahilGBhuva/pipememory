"""Run the EPA benzene/PE-pipe reproduction + retrospective validation.

Usage (from repo root): .venv/bin/python scripts/run_epa_validation.py
Writes results/epa_validation.{json,md} and data/processed/epa_fig2_long.csv (+ README.md).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.validation.epa_reproduction import main  # noqa: E402

if __name__ == "__main__":
    main()
