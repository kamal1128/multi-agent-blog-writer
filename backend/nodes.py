from langchain_core.messages import HumanMessage
from langgraph.types import Send
from .agents import get_llm
from .prompts import PLANNER_PROMPT, RESEARCH_PROMPT, WRITER_PROMPT
from .tools import search_web

def planner_node(state):
    prompt = PLANNER_PROMPT.format(
        topic=state["topic"], audience=state.get("audience", "General readers")
    )
    response = get_llm().invoke([HumanMessage(content=prompt)])
    headings = [
        line.strip().lstrip("-•0123456789. ").strip()
        for line in response.content.splitlines() if line.strip()
    ]
    headings = [h for h in headings if h]
    if not headings:
        raise ValueError("Planner returned an empty outline.")
    return {"outline": headings[:7]}

def route_after_planning(state):
    if state.get("use_research", True):
        return "researcher"
    return dispatch_writers(state)

def researcher_node(state):
    results = search_web(state["topic"], max_results=5)
    formatted = "\n\n".join(
        f"Title: {r.get('title', '')}\nContent: {r.get('content', '')}\nURL: {r.get('url', '')}"
        for r in results
    )
    prompt = RESEARCH_PROMPT.format(
        topic=state["topic"], search_results=formatted or "No results returned."
    )
    response = get_llm().invoke([HumanMessage(content=prompt)])
    return {"research_notes": response.content}

def dispatch_writers(state):
    return [
        Send("writer", {
            "topic": state["topic"],
            "audience": state.get("audience", "General readers"),
            "tone": state.get("tone", "Professional"),
            "research_notes": state.get("research_notes", "No web research requested."),
            "section": heading,
        })
        for heading in state["outline"]
    ]

def writer_node(state):
    prompt = WRITER_PROMPT.format(
        topic=state["topic"], section=state["section"],
        audience=state.get("audience", "General readers"),
        tone=state.get("tone", "Professional"),
        research_notes=state.get("research_notes", "No web research requested."),
    )
    response = get_llm().invoke([HumanMessage(content=prompt)])
    return {"completed_sections": [{"heading": state["section"], "content": response.content}]}

def finalize_node(state):
    order = {h: i for i, h in enumerate(state.get("outline", []))}
    sections = sorted(
        state.get("completed_sections", []),
        key=lambda x: order.get(x["heading"], 999)
    )
    body = "\n\n".join(item["content"] for item in sections)
    blog = f"# {state['topic']}\n\n{body}"
    return {"final_blog": blog}
