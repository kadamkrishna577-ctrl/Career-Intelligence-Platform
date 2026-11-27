from backend.app.services.ats import semantic_similarity
from backend.app.services.gemini import GeminiError
from backend.app.workflows.market_intel import MarketSearchError, search_market
from backend.app.workflows.resume_rewriter import RewriteError, generate_bullet


def main() -> int:
    failed = False
    try:
        generate_bullet("Built an API using Python.", "Backend Developer")
        print("Gemini: generated a rewrite from synthetic input.")
    except RewriteError as error:
        print(f"Gemini: {error}")
        failed = True
    else:
        try:
            semantic_similarity("Built an API using Python.", "Develop and test Python APIs.")
            print("Gemini embeddings: compared two synthetic text samples.")
        except GeminiError as error:
            print(f"Gemini embeddings: {error}")
            failed = True

    try:
        sources = search_market("Backend Developer jobs in India hiring skills requirements")
        print(f"Tavily: search returned {len(sources)} result(s).")
    except MarketSearchError as error:
        print(f"Tavily: {error}")
        failed = True

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
