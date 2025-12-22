import shutil
from pathlib import Path


class Clear_cache:
    def __init__(self) -> None:
        """Remove the local __pycache__ folder safely (cross-platform)."""
        pycache_dir = Path(__file__).parent / "__pycache__"

        if not pycache_dir.exists():
            print("__pycache__ not found – nothing to clear")
            return

        try:
            shutil.rmtree(pycache_dir, ignore_errors=True)
            print("__pycache__ cleared")
        except Exception as exc:
            # Don't crash app startup if deletion fails; just log.
            print(f"Failed to clear __pycache__: {exc}")