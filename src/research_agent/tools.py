import httpx
import re


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value)).strip()


def _abstract_from_inverted_index(index):
    if not index:
        return ""
    words = [(position, word) for word, positions in index.items() for position in positions]
    words.sort(key=lambda item: item[0])
    return " ".join(word for _, word in words)


async def fetch_openalex(topic: str):
    url = "https://api.openalex.org/works"
    params = {"search": topic, "per-page": 30, "sort": "relevance_score:desc"}
    headers = {"User-Agent": "ResearchAI/1.0 (mailto:research@example.com)"}

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(url, params=params, headers=headers)
        response.raise_for_status()
        items = response.json()["results"]

    posts = []
    for item in items:
        title = _clean_text(item.get("title") or "")
        if not title:
            continue
        authorships = item.get("authorships") or []
        authors = [
            authorship["author"]["display_name"]
            for authorship in authorships[:3]
            if authorship.get("author", {}).get("display_name")
        ]
        location = item.get("primary_location") or {}
        posts.append({
            "id": item.get("id") or item.get("doi") or title,
            "title": title,
            "body": _abstract_from_inverted_index(item.get("abstract_inverted_index")),
            "author": ", ".join(authors) or "OpenAlex author",
            "year": str(item.get("publication_year") or ""),
            "url": item.get("doi") or location.get("landing_page_url") or item.get("id") or "",
            "source": "OpenAlex",
        })
    return posts


async def fetch_research(topic: str):
    try:
        posts = await fetch_openalex(topic)
        if posts:
            return posts
    except (httpx.HTTPError, KeyError, TypeError):
        pass

    url = "https://api.crossref.org/works"
    params = {
        "query": topic,
        "rows": 30,
        "sort": "relevance",
        "select": "DOI,title,author,abstract,published,URL",
    }
    headers = {"User-Agent": "ResearchAI/1.0 (mailto:research@example.com)"}

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(url, params=params, headers=headers)
        response.raise_for_status()
        items = response.json()["message"]["items"]

    posts = []
    for item in items:
        titles = item.get("title") or []
        if not titles:
            continue
        title = _clean_text(titles[0])
        authors = item.get("author") or []
        author_names = []
        for author in authors[:3]:
            name = " ".join(
                part
                for part in (author.get("given"), author.get("family"))
                if part
            )
            if name:
                author_names.append(name)

        published = item.get("published") or {}
        date_parts = published.get("date-parts") or []
        year = str(date_parts[0][0]) if date_parts and date_parts[0] else ""
        posts.append({
            "id": item.get("DOI"),
            "title": title,
            "body": _clean_text(item.get("abstract") or ""),
            "author": ", ".join(author_names) or "Crossref author",
            "year": year,
            "url": item.get("URL") or (
                f"https://doi.org/{item['DOI']}" if item.get("DOI") else ""
            ),
            "source": "Crossref",
        })
    return posts


async def research_tools(topic: str):
    return {"posts": await fetch_research(topic), "users": []}