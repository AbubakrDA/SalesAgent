"""Conftest.py - Add project source to path for tests."""
import sys
from pathlib import Path

# Add the salesagent source directory to Python path
src_path = Path(__file__).resolve().parent.parent.parent.parent / "apps" / "api" / "src" / "salesagent"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))