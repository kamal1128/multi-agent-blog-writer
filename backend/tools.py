import os
from langchain_community.tools.tavily_search import TavilySearchResults

def search_web(query: str, max_results: int = 5):
    if not os.getenv("TAVILY_API_KEY"):
        raise RuntimeError("TAVILY_API_KEY is missing. Add it to .env or turn off web research.")
    return TavilySearchResults(max_results=max_results).invoke({"query": query})
