from urllib.parse import urlsplit

MAX_URL_CHARS = 2000


def check_url(value: str | None) -> str | None:
    """A web link the user typed in. Only http:// and https:// with a real host are allowed,
    so a dangerous link like "javascript:..." can never be saved and later clicked.

    Returns the trimmed link, or None for an empty value. Raises ValueError otherwise.
    """
    if value is None:
        return None
    value = value.strip()
    if value == "":
        return None
    if len(value) > MAX_URL_CHARS:
        raise ValueError(f"A link can have at most {MAX_URL_CHARS} characters")
    if any(ch.isspace() for ch in value):
        raise ValueError("A link can't contain spaces")
    try:
        parts = urlsplit(value)
        host = parts.hostname
    except ValueError:
        raise ValueError("That doesn't look like a web link")
    if parts.scheme.lower() not in ("http", "https") or not host:
        raise ValueError("A link must start with http:// or https://")
    return value
