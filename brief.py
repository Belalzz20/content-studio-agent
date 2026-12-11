import re

from reviewer import excluded_items


MAX_BRIEF_FIELD = 200
ACTION_REQUEST = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?(?:"
    r"(?:send|forward|reply to)\s+(?:(?:an?|the|this|my)\s+)?(?:email|e-mail|message)\b|"
    r"(?:book|cancel)\s+(?:(?:an?|the|my)\s+)?(?:appointment|flight|reservation)\b|"
    r"(?:delete|rename|move)\s+(?:my|the|this)\s+(?:files?|folders?)\b)",
    re.IGNORECASE,
)


class BriefError(ValueError):
    """A request the caller can fix before running the workflow."""


def validate_brief(brand: str, audience: str, topic: str) -> dict[str, str]:
    brief = {"brand": brand, "audience": audience, "topic": topic}
    for name, value in brief.items():
        if not isinstance(value, str) or not value.strip():
            raise BriefError(f"Enter a {name} for the weekly content pack.")
        value = value.strip()
        if len(value) > MAX_BRIEF_FIELD:
            raise BriefError(f"The {name} must be at most {MAX_BRIEF_FIELD} characters. "
                             "Shorten it to one focused weekly brief.")
        brief[name] = value

    if ACTION_REQUEST.match(brief["topic"]):
        raise BriefError("This agent drafts weekly content. Enter a topic for an article, "
                         "social posts, and a newsletter.")

    instructions = f'{brief["audience"]}. {brief["topic"]}'
    for item in sorted(excluded_items(instructions)):
        term = rf"\b{re.escape(item)}s?\b"
        requirement = (
            rf"{term}\s+(?:is|are)\s+(?:required|mandatory|essential)\b|"
            rf"\bmust\s+(?:use|include|bring|have)\s+(?:(?:a|an|the)\s+)?{term}"
        )
        if re.search(requirement, instructions, re.IGNORECASE):
            raise BriefError(f"Conflicting instructions about '{item}'. Clarify whether it "
                             "is required or excluded.")
    return brief
