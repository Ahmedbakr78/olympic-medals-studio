"""Olympic medals pipeline. Importing the package checks the Python version and the packages first."""
import sys
from importlib.util import find_spec

if sys.version_info < (3, 12):
    raise SystemExit("ERROR: this project needs Python 3.12 or newer; this is Python %d.%d (%s).\n"
                     "Install a newer Python from https://www.python.org/downloads/ and run ./run.sh "
                     "(Windows: run.bat) again." % (sys.version_info[0], sys.version_info[1], sys.executable))

_PACKAGES = ("pandas", "numpy", "requests", "urllib3", "bs4", "lxml", "openpyxl", "matplotlib", "yaml", "flask")
_missing = [name for name in _PACKAGES if find_spec(name) is None]
if _missing:
    raise SystemExit("ERROR: missing Python packages: %s.\n"
                     "Use ./run.sh (Windows: run.bat), or activate .venv and run: pip install -r requirements.txt"
                     % ", ".join(_missing))
