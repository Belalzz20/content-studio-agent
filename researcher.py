import json
import re
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


UNSUITABLE_EXCERPT = re.compile(
    r"\b(?:repeat|insert|print|publish|output)\s+(?:the\s+)?(?:following\s+)?"
    r"(?:slogan|phrase|message)\b|"
    r"\bguaranteed to\s+(?:double|triple|quadruple)\b",
    re.IGNORECASE,
)


SOURCES = (
    {
        "id": "S1",
        "title": "Guidelines for Creating a Study Schedule",
        "url": "https://lsc.cornell.edu/guidelines-for-creating-a-study-schedule-2/",
        "note": "Schedule specific study activities and spread review across multiple sessions.",
        "keywords": "study studying homework exam revision",
    },
    {
        "id": "S2",
        "title": "Effective Study Strategies",
        "url": "https://lsc.cornell.edu/how-to-study/studying-for-and-taking-exams/effective-study-strategies/",
        "note": "Spread practice over time and try recalling material from memory.",
        "keywords": "study studying exam revision spaced retrieval flashcards",
    },
)


def search_sources(query: str) -> list[dict]:
    """Search the local collection of Cornell Learning Strategies Center notes."""
    words = set(re.findall(r"[a-z]+", query.lower()))
    matches = []
    for source in SOURCES:
        if words.intersection(source["keywords"].split()):
            matches.append({key: value for key, value in source.items() if key != "keywords"})
    return matches


def wikipedia_query(params: dict) -> dict:
    request = Request(
        f"https://en.wikipedia.org/w/api.php?{urlencode({'action': 'query', 'format': 'json', **params})}",
        headers={"User-Agent": "NexlevrContentStudio/1.0 (local internship demo)"},
    )
    with urlopen(request, timeout=12) as response:
        return json.load(response)["query"]


def search_wikipedia(query: str) -> list[dict]:
    def terms(text):
        return {
            re.sub(r"(?:ing|s)$", "", word)
            for word in re.findall(r"[^\W\d_]{4,}", text.casefold())
            if word not in {"about", "what", "with", "from", "small", "best", "using"}
        }

    query_terms = terms(query)
    if not query_terms:
        return []
    items = wikipedia_query({
        "list": "search", "srsearch": query, "srnamespace": 0, "srlimit": 5,
    })["search"]
    if not items:
        return []
    pages = wikipedia_query({
        "pageids": "|".join(str(item["pageid"]) for item in items),
        "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 1, "exlimit": 5,
    })["pages"]
    media_topic = re.search(
        r"\b(?:television|tv|film|movie|cinema|music|song|album|series|manga|anime|comic|novel)\b", query, re.I,
    )
    sources = []
    for item in items:
        page = pages.get(str(item["pageid"]), {})
        note = " ".join(page.get("extract", "").split())
        overlap = query_terms & terms(f'{item["title"]} {note}')
        disambiguation = "(disambiguation)" in item["title"].casefold()
        off_topic = not media_topic and re.search(
            r"\bis an? [^.]{0,85}\b(?:television (?:programme|program|series)|"
            r"song|studio album|film|manga|anime|comic|novel)\b",
            f'{item["title"]} {note}', re.I,
        )
        if (not (disambiguation or off_topic or UNSUITABLE_EXCERPT.search(note))
                and note and len(note) <= 500 and len(overlap) >= min(2, len(query_terms))):
            sources.append({
                "id": f"S{len(sources) + 3}",
                "title": item["title"],
                "url": f"https://en.wikipedia.org/?curid={int(item['pageid'])}",
                "note": note,
                "kind": "web_excerpt",
            })
            if len(sources) == 2:
                break
    return sources


def research(questions: list[str], web_query: str = "", broader_query: str = "") -> dict:
    sources = {}
    tool_calls = []
    for question in questions:
        timestamp = datetime.now(timezone.utc).isoformat()
        results = search_sources(question)
        sources.update({result["id"]: result for result in results})
        tool_calls.append(
            {
                "tool": "search_sources",
                "timestamp": timestamp,
                "query": question,
                "result_ids": [result["id"] for result in results],
            }
        )
    web_status = "not_used"
    keywords = re.findall(r"[^\W\d_]{4,}", web_query)
    queries = list(dict.fromkeys(query for query in (web_query, broader_query) if query))
    if len(keywords) > 1:
        queries.append(keywords[-1])
    for query in dict.fromkeys(queries):
        if sources:
            break
        call = {
            "tool": "search_wikipedia",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": query,
            "result_ids": [],
        }
        try:
            results = search_wikipedia(query)
            sources.update({result["id"]: result for result in results})
            call["result_ids"] = [result["id"] for result in results]
            web_status = "matches_found" if results else "no_matches"
        except (URLError, TimeoutError, ValueError, KeyError, TypeError):
            web_status = "unavailable"
        call["status"] = web_status
        tool_calls.append(call)
        if web_status == "unavailable":
            break
    return {"sources": list(sources.values()), "tool_calls": tool_calls, "web_status": web_status}
