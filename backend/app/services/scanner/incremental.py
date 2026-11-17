from __future__ import annotations


def is_file_modified(current_hash: str, recorded_hash: str | None) -> bool:
    if not recorded_hash:
        return True
    return current_hash != recorded_hash
