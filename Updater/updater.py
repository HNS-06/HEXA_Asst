# HEXA OS Auto-Updater

import subprocess
import sys
from pathlib import Path


def check_for_updates():
    """Check for available updates."""
    try:
        result = subprocess.run(
            ["git", "pull", "--dry-run"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if "Already up to date" not in result.stdout:
            print("Update available!")
            return True
        print("HEXA OS is up to date.")
        return False
    except Exception as e:
        print(f"Update check failed: {e}")
        return False


def apply_update():
    """Apply available updates."""
    try:
        subprocess.run(["git", "pull"], check=True, timeout=60)
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True,
            timeout=120,
        )
        print("Update applied successfully!")
        print("Please restart HEXA OS.")
    except Exception as e:
        print(f"Update failed: {e}")


if __name__ == "__main__":
    if check_for_updates():
        response = input("Apply update? (y/n): ")
        if response.lower() == "y":
            apply_update()
