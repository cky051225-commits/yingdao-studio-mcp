"""Run the bridge connection check from a source checkout."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("yingdao_studio_mcp") / "smoke.py"), run_name="__main__")
