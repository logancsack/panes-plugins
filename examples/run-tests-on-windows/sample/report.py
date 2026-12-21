import hashlib


def save_report(path, lines):
    """Write the lines to path and return the SHA-256 the file should have."""
    text = "\n".join(lines) + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
