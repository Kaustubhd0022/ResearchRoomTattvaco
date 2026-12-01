"""OpenAlex response fixtures, shaped from a live /works?search= response (2026-11-27)."""


def work(n: int = 1, **overrides) -> dict:
    base = {
        "id": f"https://openalex.org/W100000000{n}",
        "doi": f"https://doi.org/10.1234/Example.{n}",
        "display_name": f"Test work {n}",
        "publication_year": 2023,
        "publication_date": "2023-01-27",
        "type": "article",
        "authorships": [
            {"author_position": "first", "author": {"display_name": "A. Author"},
             "raw_author_name": "Author, A."},
            {"author_position": "last", "author": {}, "raw_author_name": "B. Raw"},
        ],
        "primary_location": {
            "landing_page_url": f"https://journal.example/{n}",
            "license": "cc-by",
            "source": {"id": "https://openalex.org/S1", "display_name": "Journal of Examples",
                       "type": "journal"},
            "raw_source_name": "J. Examples",
        },
        "open_access": {"is_oa": True, "oa_status": "gold", "oa_url": f"https://oa.example/{n}.pdf"},
        "abstract_inverted_index": {"Monsoon": [0], "winds": [1], "shaped": [2], "trade.": [3]},
        "cited_by_count": 4,
        "is_retracted": False,
        "language": "en",
    }
    base.update(overrides)
    return base


def search_body(works: list[dict], count: int | None = None) -> dict:
    return {"meta": {"count": count if count is not None else len(works), "per_page": len(works)},
            "results": works}


HEADERS_OK = {"x-ratelimit-remaining-usd": "0.087", "x-ratelimit-cost-usd": "0.001"}
