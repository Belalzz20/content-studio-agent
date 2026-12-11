import re
from difflib import SequenceMatcher


CITATION = re.compile(r"\[(S\d+)\]")
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+(?!\[S\d+\])|\n+")
CLAIM = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s*%|[\s-]+(?:inch(?:es)?|centimeters?|cm)\b)|"
    r"\b(?:according to|research shows|studies show|"
    r"guarantee[ds]?|proven|doubles?|triples?|improves?|increases?|reduces?|"
    r"significantly impact|retain more)\b|"
    r"\b\d+(?:st|nd|rd|th)\s+(?:day\s+)?of (?:the|each|every) month\b|"
    r"\b(?:[01]?\d|2[0-3]):[0-5]\d\s*(?:and|to|[-–])\s*(?:[01]?\d|2[0-3]):[0-5]\d\b|"
    r"\b\d{1,2}(?::[0-5]\d)?\s*(?:a\.?m\.?|p\.?m\.?)\b|"
    r"\b(?:best time|darkest)\b[^.!?]*\b(?:midnight|noon|sunrise|sunset)\b|"
    r"\bknown for (?:its|their)\b|"
    r"\b(?:best time|usually happens|most visible)\b[^.!?]*"
    r"\b(?:months?|solstice|equinox|January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\b",
    re.IGNORECASE,
)
EXCLUSION = re.compile(r"\b(?:without|no)\s+(?:(?:a|an|any|the)\s+)?([\w-]+)", re.I)


def excluded_items(brief: str) -> set[str]:
    return {match.casefold() for match in EXCLUSION.findall(brief)}


def contradicts_exclusion(sentence: str, items: set[str]) -> bool:
    for item in items:
        mention = rf"\b{re.escape(item)}s?\b"
        remaining = re.sub(rf"\b(?:without|no|do not (?:use|bring)|never (?:use|bring))"
                           rf"\s+(?:(?:a|an|any|the)\s+)?{mention}", "", sentence, flags=re.I)
        if re.search(mention, remaining, re.I):
            return True
    return False
BRAND_ASSET = re.compile(
    r"\b(?:success stories|customer testimonials|our app|our platform|"
    r"our (?:video|tutorial)|join (?:our|the) community)\b",
    re.IGNORECASE,
)
SCHEDULE_REFERRAL = re.compile(
    r"(?:use|consult|follow) the (?:guidelines(?: provided in the link)?|guide) "
    r"to (?:make|create|plan) (?:a |your )?(?:detailed )?study schedule[.!]?",
    re.IGNORECASE,
)


def similar_posts(first: str, second: str) -> bool:
    first_words = re.findall(r"\w+", first.casefold())
    second_words = re.findall(r"\w+", second.casefold())
    return first_words == second_words or (
        min(len(first_words), len(second_words)) >= 12
        and SequenceMatcher(None, first_words, second_words, autojunk=False).ratio() >= 0.9
    )


def review_content_pack(pack: dict, sources: list[dict], brand: str = "",
                        exclusions: set[str] | None = None) -> dict:
    notes = {source["id"]: source["note"] for source in sources}
    brand_name = re.escape(brand)
    asset = r"(?:app(?:lication)?|platform|community|blog)"
    branded_asset = re.compile(
        rf"\b(?:{brand_name}(?:['’]s)?\s+{asset}\b|"
        rf"{asset}s?\s+(?:like|such as|including|called)\s+{brand_name}(?!\w)|"
        rf"{brand_name}\s+is\s+an?\s+{asset}\b)",
        re.IGNORECASE,
    ) if brand else None
    sections = {
        "blog.title": pack["blog"]["title"],
        "blog.body": pack["blog"]["body"],
        "newsletter.subject": pack["newsletter"]["subject"],
        "newsletter.body": pack["newsletter"]["body"],
    }
    sections.update(
        {f"social_posts[{number}]": post for number, post in enumerate(pack["social_posts"], 1)}
    )

    issues = []
    seen_posts = []
    for number, post in enumerate(pack["social_posts"], 1):
        repeated = next(
            (previous_number for previous_number, previous in seen_posts
             if similar_posts(post, previous)),
            None,
        )
        if repeated is not None:
            issues.append({
                "section": f"social_posts[{number}]",
                "text": post,
                "reason": f"Repeats post {repeated}. Give this post a different action.",
            })
        else:
            seen_posts.append((number, post))
    for section, text in sections.items():
        for sentence in SENTENCE_BREAK.split(text):
            citations = CITATION.findall(sentence)
            claim_text = re.sub(r"\s+", " ", CITATION.sub("", sentence)).strip()
            # A numbered bold label is presentation, not part of the referral.
            referral = re.sub(r"^(?:\d+\.\s*)?\*\*[^*]+\*\*:\s*", "", claim_text)
            if citations and all(claim_text == notes.get(citation) for citation in citations):
                continue
            if contradicts_exclusion(claim_text, exclusions or set()):
                reason = "This recommendation conflicts with a restriction in the brief."
            elif BRAND_ASSET.search(claim_text) or (branded_asset and branded_asset.search(claim_text)):
                reason = "Verify that this brand asset or story was supplied before mentioning it."
            elif citations:
                unknown = [citation for citation in citations if citation not in notes]
                if unknown:
                    reason = f"Unknown source ID: {', '.join(unknown)}."
                elif set(citations) == {"S1"} and SCHEDULE_REFERRAL.fullmatch(referral):
                    continue
                else:
                    reason = "Check whether the cited source supports this wording."
            elif CLAIM.search(claim_text) or claim_text in notes.values():
                reason = "Add a supporting citation or revise this claim."
            else:
                continue

            issues.append({"section": section, "text": sentence, "reason": reason})

    return {
        "status": "needs_review" if issues else "no_issues_detected",
        "issues": issues,
    }
