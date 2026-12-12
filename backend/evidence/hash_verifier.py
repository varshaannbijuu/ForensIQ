
import hashlib
from pathlib import Path


def calculate_sha256(
    file_path: str,
    chunk_size: int = 1024 * 1024
) -> str:
    """
    Calculate the SHA-256 hash of a file.

    Reads the file in chunks to support large forensic files.
    Opens original evidence in read-only binary mode.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            chunk = file.read(chunk_size)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python hash_verifier.py <file_path>")
        raise SystemExit(1)

    result = calculate_sha256(sys.argv[1])

    print("\nSHA-256 Integrity Hash")
    print("----------------------")
    print(result)
