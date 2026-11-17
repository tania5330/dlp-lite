def build_tags(severity: str, quarantined: bool) -> list[str]:
    tags = ["dlp", severity or "unknown"]
    if quarantined:
        tags.append("quarantined")
    return tags
