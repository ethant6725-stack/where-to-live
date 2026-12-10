"""Run a project script with the base Python and the course packages.

Smart App Control blocks .venv\\Scripts\\python.exe (the venv launcher), so
this does the launcher's job: it adds the course environment's packages
folder and then runs the script.

Usage: <base python> -I scripts/run.py SCRIPT [ARGS...]
"""
import runpy
import site
import sys
from pathlib import Path

SITE_PACKAGES = Path(__file__).resolve().parents[2] / ".venv" / "Lib" / "site-packages"

site.addsitedir(str(SITE_PACKAGES))
sys.stdout.reconfigure(encoding="utf-8")  # the Windows console default can't print symbols like superscripts
script = Path(sys.argv[1]).resolve()
sys.argv = [str(script)] + sys.argv[2:]
sys.path.insert(0, str(script.parent))
runpy.run_path(str(script), run_name="__main__")
