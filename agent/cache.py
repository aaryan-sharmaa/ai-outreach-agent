# Saves and retrieves company research to reduce repeated API calls.

import hashlib
import json
from pathlib import Path
from time import time

from agent.schemas import CompanyResearch


CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_TTL = 24 * 60 * 60
CACHE_VERSION = "3"


def get_cache_path(url: str) -> Path:
    key = hashlib.sha256(
        f"{CACHE_VERSION}:{url.strip()}".encode("utf-8")
    ).hexdigest()

    return CACHE_DIR / f"{key}.json"


def load_research(url: str):
    path = get_cache_path(url)

    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))

        if time() - data["cached_at"] > CACHE_TTL:
            return None

        return {
            "research": CompanyResearch.model_validate(
                data["research"]
            ),
            "website_content": data["website_content"],
            "search_results": data["search_results"],
            "errors": data.get("errors", [])
        }

    except (ValueError, KeyError, OSError):
        return None


def save_research(url: str, result: dict):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    data = {
        "company_url": url,
        "cached_at": time(),
        "research": result["research"].model_dump(),
        "website_content": result.get("website_content", ""),
        "search_results": result.get("search_results", []),
        "errors": result.get("errors", [])
    }

    path = get_cache_path(url)

    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )