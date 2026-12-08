
from pathlib import Path

DATA_DIR = Path(
    r"C:\Users\Anu Radha Banerjee\Desktop\Job Stuff\AI Career Projects\Reporting Pipeline Legacy Modernisation\data"
)

PROTECTED_DIR = DATA_DIR / "raw"


def clean_directory(directory: Path) -> int:
    """Delete files recursively while preserving directory structures."""

    deleted_count = 0

    for item in directory.iterdir():

        if item.is_symlink() or item.is_file():
            item.unlink()
            deleted_count += 1

        elif item.is_dir():
            deleted_count += clean_directory(item)

    return deleted_count


def clean_data():
    if not DATA_DIR.exists():
        print(f"Data directory not found: {DATA_DIR}")
        return

    if not PROTECTED_DIR.is_dir() or PROTECTED_DIR.is_symlink():
        raise FileNotFoundError(
            f"Protected directory is missing or invalid: {PROTECTED_DIR}. "
            "Cleanup cancelled."
        )

    print(f"Cleaning: {DATA_DIR}")
    print(f"Protected: {PROTECTED_DIR}")

    deleted_count = 0

    for folder in DATA_DIR.iterdir():

        if folder.resolve() == PROTECTED_DIR.resolve():
            print(f"Preserved: {folder.name}")
            continue

        if folder.is_symlink():
            continue

        if folder.is_dir():
            deleted_count += clean_directory(folder)

        elif folder.is_file():
            folder.unlink()
            deleted_count += 1

    print(f"Cleanup complete. Deleted {deleted_count} files.")


if __name__ == "__main__":
    clean_data()