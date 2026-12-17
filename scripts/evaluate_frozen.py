"""Run from repo root: .venv/bin/python -m scripts.evaluate_frozen <command>."""

from app.frozen_eval.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
