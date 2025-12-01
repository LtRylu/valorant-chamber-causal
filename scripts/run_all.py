"""End-to-end: clean -> descriptives -> ITS -> DiD -> placebos/robustness."""
import sys, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

STAGES = [
    ("clean", "src.clean"),
    ("descriptives", "scripts.run_descriptives"),
    ("its", "scripts.run_its"),
    ("did", "scripts.run_did"),
    ("placebos", "scripts.run_placebos"),
    ("summary", "scripts.summary_stats"),
    ("fill_writeup", "scripts.fill_writeup"),
]


def main():
    import importlib.util
    for label, modname in STAGES:
        print(f"\n========== {label} ==========")
        if modname.startswith("src."):
            mod = __import__(modname, fromlist=["main"])
        else:
            spec = importlib.util.spec_from_file_location(
                modname, ROOT / "scripts" / f"{modname.split('.')[-1]}.py"
            )
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        try:
            mod.main()
        except Exception:
            print(f"!! {label} failed:")
            traceback.print_exc()


if __name__ == "__main__":
    main()
