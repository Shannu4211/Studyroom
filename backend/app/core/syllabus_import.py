"""Reading and writing a syllabus as plain text, so it can be pasted in or shared with a friend.

The format, one item per line:

    # Polity                 <- a line starting with # is a SUBJECT
    Preamble                 <- every other line is a TOPIC of the subject above it
    - Fundamental Rights     <- bullets and numbers in front are removed ("-", "*", "•", "1.", "2)")
    # History
    1. Harappan civilisation

Blank lines are ignored. Repeated subjects are merged, repeated topics are skipped.
"""
import re
from dataclasses import dataclass, field

MAX_NAME = 200
_BULLET = re.compile(r"^(?:[-*•·–—]+|\d{1,3}[.)])\s*")


class OutlineError(ValueError):
    """The text can't be imported. The message says which line and why."""


@dataclass
class ParsedSubject:
    name: str
    topics: list[str] = field(default_factory=list)


def parse_outline(text: str) -> list[ParsedSubject]:
    subjects: list[ParsedSubject] = []
    by_name: dict[str, ParsedSubject] = {}
    seen_topics: dict[str, set[str]] = {}
    current: ParsedSubject | None = None

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            name = line.lstrip("#").strip()
            if not name:
                raise OutlineError(f"Line {number}: write the subject's name after the #")
            if len(name) > MAX_NAME:
                raise OutlineError(f"Line {number}: a subject name can have at most {MAX_NAME} characters")
            key = name.casefold()
            if key not in by_name:  # the same subject twice: add to the first one
                by_name[key] = ParsedSubject(name)
                seen_topics[key] = set()
                subjects.append(by_name[key])
            current = by_name[key]
            continue

        if current is None:
            raise OutlineError(f"Line {number}: start with a subject line (for example '# Polity') before the first topic")
        name = _BULLET.sub("", line).strip()
        if not name:
            continue
        if len(name) > MAX_NAME:
            raise OutlineError(f"Line {number}: a topic name can have at most {MAX_NAME} characters")
        key = current.name.casefold()
        if name.casefold() not in seen_topics[key]:
            seen_topics[key].add(name.casefold())
            current.topics.append(name)

    if not subjects:
        raise OutlineError("Nothing to import: add at least one subject line starting with #")
    return subjects


def build_outline(subjects: list[tuple[str, list[str]]]) -> str:
    """The opposite of parse_outline: [(subject, [topics])] -> text in the same format."""
    blocks = []
    for name, topics in subjects:
        blocks.append("\n".join([f"# {name}", *topics]))
    return "\n\n".join(blocks) + ("\n" if blocks else "")
