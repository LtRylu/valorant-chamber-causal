"""Wrapper that runs src/clean.py main()."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.clean import main
if __name__ == "__main__":
    main()
