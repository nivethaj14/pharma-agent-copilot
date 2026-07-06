import json
import re
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from src.agents.trial_agent import run_trial_agent
from src.agents.faers_agent import run_faers_agent
from src.snowflake_utils import run_cortex_complete


class AgentState(TypedDict):
    question: str
    question_type: str
    trial_result: dict
    faers_result: dict
    final_answer: str
    requires_human_review: bool
    agents_used: list


def classify_question(state: AgentState) -> AgentState:
    """Classify the question to determine which agents to invoke."""
    question = state["question"]

    prompt = f"""Classify this question into one or more categories.
Question: "{question}"

Categories:
- TRIAL: questions about clinical trials, phases, sponsors, recruitment, enrollment
- FAERS: questions about adverse events, safety signals, drug reactions, pharmacovigilance
- BOTH: questions that need both trial and safety data

Respond with ONLY one word: TRIAL, FAERS, or BOTH"""

    classification = run_cortex_complete(prompt).strip().upper()

    if "BOTH" in classification:
        question_type = "BOTH"
    elif "FAERS" in classification:
        question_type = "FAERS"
    else:
        question_type = "TRIAL"

    return {**state, "question_type": question_type}


def run_trial_node(state: AgentState) -> AgentState:
    """Run the Trial Data Agent."""
    if state["question_type"] in ("TRIAL", "BOTH"):
        result = run_trial_agent(state["question"])
        return {**state, "trial_result": result,
                "agents_used": state.get("agents_used", []) + ["Trial Data Agent"]}
    return state


def run_faers_node(state: AgentState) -> AgentState:
    """Run the Adverse Event Signal Agent."""
    if state["question_type"] in ("FAERS", "BOTH"):
        result = run_faers_agent(state["question"])
        needs_review = result.get("requires_human_review", False)
        return {**state, "faers_result": result,
                "requires_human_review": needs_review,
                "agents_used": state.get("agents_used", []) + ["Adverse Event Signal Agent"]}
    return state


def synthesize_answer(state: AgentState) -> AgentState:
    """Synthesize final answer from agent results."""
    question = state["question"]
    trial_result = state.get("trial_result", {})
    faers_result = state.get("faers_result", {})

    if trial_result and faers_result:
        prompt = f"""You are a pharma AI assistant combining insights from two data sources.

Question: "{question}"

Clinical Trial Data Analysis:
{trial_result.get("answer", "")}

Pharmacovigilance Safety Signal Analysis:
{faers_result.get("answer", "")}

Synthesize both analyses into one comprehensive answer.
Highlight connections between trial data and safety signals where relevant.
Keep under 300 words."""

    elif trial_result:
        return {**state, "final_answer": trial_result.get("answer", "")}

    elif faers_result:
        return {**state, "final_answer": faers_result.get("answer", "")}

    else:
        return {**state, "final_answer": "Unable to answer this question with available data."}

    final_answer = run_cortex_complete(prompt)
    return {**state, "final_answer": final_answer}


def human_review_node(state: AgentState) -> AgentState:
    """Flag answers that require human review."""
    if state.get("requires_human_review"):
        review_notice = (
            "\n\n⚠️ HUMAN REVIEW REQUIRED: This response contains strong safety "
            "signals with high serious event rates. A qualified pharmacovigilance "
            "professional should review before any action is taken."
        )
        return {**state,
                "final_answer": state.get("final_answer", "") + review_notice}
    return state


def should_run_faers(state: AgentState) -> str:
    """Conditional edge — decide whether to run FAERS agent."""
    if state["question_type"] in ("FAERS", "BOTH"):
        return "run_faers"
    return "synthesize"


def should_review(state: AgentState) -> str:
    """Conditional edge — decide whether human review is needed."""
    if state.get("requires_human_review"):
        return "human_review"
    return "end"


def build_graph():
    """Build the LangGraph multi-agent workflow."""
    workflow = StateGraph(AgentState)

    workflow.add_node("classify", classify_question)
    workflow.add_node("run_trial", run_trial_node)
    workflow.add_node("run_faers", run_faers_node)
    workflow.add_node("synthesize", synthesize_answer)
    workflow.add_node("human_review", human_review_node)

    workflow.set_entry_point("classify")

    workflow.add_edge("classify", "run_trial")

    workflow.add_conditional_edges(
        "run_trial",
        should_run_faers,
        {
            "run_faers": "run_faers",
            "synthesize": "synthesize"
        }
    )

    workflow.add_edge("run_faers", "synthesize")

    workflow.add_conditional_edges(
        "synthesize",
        should_review,
        {
            "human_review": "human_review",
            "end": END
        }
    )

    workflow.add_edge("human_review", END)

    return workflow.compile()


def run_orchestrator(question: str) -> dict:
    """Run the full multi-agent orchestrator."""
    graph = build_graph()

    initial_state = AgentState(
        question=question,
        question_type="",
        trial_result={},
        faers_result={},
        final_answer="",
        requires_human_review=False,
        agents_used=[]
    )

    result = graph.invoke(initial_state)

    return {
        "question": question,
        "question_type": result["question_type"],
        "agents_used": result["agents_used"],
        "final_answer": result["final_answer"],
        "requires_human_review": result["requires_human_review"],
        "trial_result": result.get("trial_result", {}),
        "faers_result": result.get("faers_result", {})
    }


if __name__ == "__main__":
    questions = [
        "How many phase 3 trials are currently recruiting?",
        "What are the top safety signals for cancer drugs?",
        "What is the relationship between clinical trial phases and adverse event rates?"
    ]

    for q in questions:
        print(f"\n{'='*60}")
        print(f"Question: {q}")
        print(f"{'='*60}")
        result = run_orchestrator(q)
        print(f"Question type: {result['question_type']}")
        print(f"Agents used: {result['agents_used']}")
        print(f"Requires review: {result['requires_human_review']}")
        print(f"\nAnswer:\n{result['final_answer']}")