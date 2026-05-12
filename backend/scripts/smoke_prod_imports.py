"""Quick import smoke test for production modules (run: uv run python scripts/smoke_prod_imports.py)."""

from __future__ import annotations


def main() -> None:
    from app.main import app  # noqa: F401
    from app.workers.worker import WorkerSettings  # noqa: F401

    assert WorkerSettings.functions
    print("smoke_ok")


if __name__ == "__main__":
    main()
