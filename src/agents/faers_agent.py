from langchain_core.tools import tool
from src.snowflake_utils import run_query, run_cortex_complete
import json


@tool
def query_top_signals(limit: int = 10) -> str:
    """Get top adverse event safety signals ranked by reporting odds ratio."""
    sql = f"""
        SELECT
            drug_name,
            reaction,
            signal_strength,
            reporting_odds_ratio,
            observed_count,
            serious_rate_pct,
            requires_human_review
        FROM pharma_agent_db.marts.safety_signals
        ORDER BY reporting_odds_ratio DESC
        LIMIT {limit}
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_signals_by_drug(drug_name: str) -> str:
    """Get all safety signals for a specific drug."""
    sql = f"""
        SELECT
            drug_name,
            reaction,
            signal_strength,
            reporting_odds_ratio,
            observed_count,
            serious_rate_pct,
            first_reported,
            last_reported,
            requires_human_review
        FROM pharma_agent_db.marts.safety_signals
        WHERE lower(drug_name) like '%{drug_name.lower()}%'
        ORDER BY reporting_odds_ratio DESC
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_signals_by_reaction(reaction: str) -> str:
    """Get all drugs associated with a specific adverse reaction."""
    sql = f"""
        SELECT
            drug_name,
            reaction,
            signal_strength,
            reporting_odds_ratio,
            observed_count,
            serious_rate_pct,
            requires_human_review
        FROM pharma_agent_db.marts.safety_signals
        WHERE lower(reaction) like '%{reaction.lower()}%'
        ORDER BY reporting_odds_ratio DESC
        LIMIT 15
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_human_review_signals() -> str:
    """Get all signals that require human review — strong signals with high serious rates."""
    sql = """
        SELECT
            drug_name,
            reaction,
            signal_strength,
            reporting_odds_ratio,
            observed_count,
            serious_rate_pct,
            first_reported,
            last_reported
        FROM pharma_agent_db.marts.safety_signals
        WHERE requires_human_review = true
        ORDER BY reporting_odds_ratio DESC
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_signal_summary() -> str:
    """Get overall summary of safety signals by strength."""
    sql = """
        SELECT
            signal_strength,
            COUNT(*) AS signal_count,
            AVG(reporting_odds_ratio) AS avg_ror,
            AVG(serious_rate_pct) AS avg_serious_rate,
            SUM(CASE WHEN requires_human_review THEN 1 ELSE 0 END) AS needs_review
        FROM pharma_agent_db.marts.safety_signals
        GROUP BY signal_strength
        ORDER BY avg_ror DESC
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


def run_faers_agent(question: str) -> dict:
    """
    Adverse Event Signal Agent — detects and reports pharmacovigilance
    safety signals from FDA FAERS data.
    """
    tools = [
        query_top_signals,
        query_signals_by_drug,
        query_signals_by_reaction,
        query_human_review_signals,
        query_signal_summary
    ]

    tool_map = {t.name: t for t in tools}

    tool_selection_prompt = f"""You are a pharmacovigilance analyst.
A user asked: "{question}"

Available tools:
- query_top_signals: for questions about top signals, strongest signals, highest ROR
- query_signals_by_drug: for questions about a specific drug's safety signals
- query_signals_by_reaction: for questions about a specific adverse reaction
- query_human_review_signals: for questions about signals needing review or urgent signals
- query_signal_summary: for overall summary, counts, overview of signals

Respond with ONLY a JSON object like:
{{"tool": "tool_name", "input": "input_value"}}

For tools with no specific input needed use empty string.
For drug/reaction queries extract the drug or reaction name."""

    tool_decision = run_cortex_complete(tool_selection_prompt)

    try:
        import re
        json_match = re.search(r'\{.*\}', tool_decision, re.DOTALL)
        if json_match:
            decision = json.loads(json_match.group())
            tool_name = decision.get("tool", "query_signal_summary")
            tool_input = decision.get("input", "")
        else:
            tool_name = "query_signal_summary"
            tool_input = ""
    except Exception:
        tool_name = "query_signal_summary"
        tool_input = ""

    selected_tool = tool_map.get(tool_name, query_signal_summary)

    if tool_name == "query_top_signals":
        raw_results = selected_tool.invoke({"limit": 10})
    elif tool_name in ("query_human_review_signals", "query_signal_summary"):
        raw_results = selected_tool.invoke("")
    else:
        raw_results = selected_tool.invoke(tool_input)

    answer_prompt = f"""You are a pharmacovigilance analyst.
A user asked: "{question}"

Here is the safety signal data from our FAERS database:
{raw_results}

Provide a clear, professional answer using the data above.
- Mention specific drug names, reactions, and ROR values
- Flag any signals that require human review
- Use pharmacovigilance terminology appropriately
- Keep the answer under 250 words
- Add a disclaimer that this is for research purposes only"""

    answer = run_cortex_complete(answer_prompt)

    needs_review = (
        "requires_human_review" in raw_results and
        '"requires_human_review": true' in raw_results
    )

    return {
        "agent": "Adverse Event Signal Agent",
        "tool_used": tool_name,
        "question": question,
        "answer": answer,
        "requires_human_review": needs_review,
        "raw_data": raw_results
    }