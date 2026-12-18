
import os
import platform
import mimetypes

from pathlib import Path
from datetime import datetime, timezone


def format_timestamp(timestamp):
    """Convert Unix timestamp to UTC ISO-8601."""
    if timestamp is None:
        return None

    return datetime.fromtimestamp(
        timestamp, timezone.utc
    ).isoformat()


def extract_metadata(file_path: str) -> dict:
    """
    Extract platform-aware filesystem metadata.

    Original evidence is never modified.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    stat = path.stat()
    os_name = platform.system()

    # Platform-aware creation/birth time
    if hasattr(stat, "st_birthtime"):
        creation_timestamp = stat.st_birthtime
        creation_source = "filesystem_birth_time"

    elif os.name == "nt":
        creation_timestamp = stat.st_ctime
        creation_source = "windows_creation_time"

    else:
        creation_timestamp = None
        creation_source = "unavailable"

    # On POSIX systems, ctime is metadata change time.
    metadata_change_timestamp = (
        stat.st_ctime if os.name != "nt" else None
    )

    # Extension-based MIME guess (not verified file signature)
    mime_type, encoding = mimetypes.guess_type(
        path.name
    )

    return {
        "file_name": path.name,
        "file_path": str(path.resolve()),
        "extension": path.suffix.lower(),

        "file_size_bytes": stat.st_size,
        "file_size_kb": round(
            stat.st_size / 1024, 2
        ),

        "mime_type_guess": mime_type or "unknown",
        "encoding_guess": encoding,

        "operating_system": os_name,

        "created_time": format_timestamp(
            creation_timestamp
        ),

        "created_timestamp": creation_timestamp,
        "creation_time_source": creation_source,

        "modified_time": format_timestamp(
            stat.st_mtime
        ),
        "modified_timestamp": stat.st_mtime,

        "accessed_time": format_timestamp(
            stat.st_atime
        ),
        "accessed_timestamp": stat.st_atime,

        "metadata_changed_time": format_timestamp(
            metadata_change_timestamp
        ),

        "permissions": oct(
            stat.st_mode & 0o777
        ),

        "is_empty": stat.st_size == 0,
        "is_file": path.is_file()
    }


if __name__ == "__main__":
    import sys
    import json

    if len(sys.argv) != 2:
        print(
            "Usage: python metadata_extractor.py <file_path>"
        )
        raise SystemExit(1)

    result = extract_metadata(sys.argv[1])

    print("\nPLATFORM-AWARE FILE METADATA")
    print("----------------------------")
    print(json.dumps(result, indent=4))
