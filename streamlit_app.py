"""Default Streamlit entry point for NutriCare."""

import runpy
from pathlib import Path


runpy.run_path(
    str(Path(__file__).resolve().parent / "frontend" / "app.py"),
    run_name="__main__",
)
