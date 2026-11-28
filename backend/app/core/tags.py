MAX_TAGS = 10
MAX_TAG_CHARS = 30


def clean_tags(tags: list[str]) -> list[str]:
    """Lowercase, trim, drop empty and duplicate tags. Used by notes, resources and current affairs."""
    result: list[str] = []
    for tag in tags:
        tag = tag.strip().lower()
        if not tag:
            continue
        if len(tag) > MAX_TAG_CHARS:
            raise ValueError(f"A tag can have at most {MAX_TAG_CHARS} characters")
        if tag not in result:
            result.append(tag)
    if len(result) > MAX_TAGS:
        raise ValueError(f"You can add at most {MAX_TAGS} tags")
    return result
