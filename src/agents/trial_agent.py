from langchain_core.tools import tool
from src.snowflake_utils import run_query, run_cortex_complete
import json


@tool
def query_trial_counts(question: str) -> str:
    """Query clinical trial counts by phase, status, or sponsor type."""
    sql = """
        SELECT
            trial_phase,
            trial_status,
            sponsor_type,
            COUNT(*) AS trial_count,
            AVG(enrollment_count) AS avg_enrollment
        FROM pharma_agent_db.marts.trial_analytics
        GROUP BY trial_phase, trial_status, sponsor_type
        ORDER BY trial_count DESC
        LIMIT 20
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_active_trials(condition_keyword: str = "") -> str:
    """Query currently active or recruiting clinical trials."""
    if condition_keyword:
        sql = f"""
            SELECT
                nct_id,
                brief_title,
                trial_phase,
                trial_status,
                lead_sponsor,
                enrollment_count,
                start_date,
                conditions_list
            FROM pharma_agent_db.marts.trial_analytics
            WHERE is_active = true
            AND (
                lower(conditions_list) like '%{condition_keyword.lower()}%'
                OR lower(brief_title) like '%{condition_keyword.lower()}%'
            )
            ORDER BY start_date DESC
            LIMIT 15
        """
    else:
        sql = """
            SELECT
                nct_id,
                brief_title,
                trial_phase,
                trial_status,
                lead_sponsor,
                enrollment_count,
                start_date
            FROM pharma_agent_db.marts.trial_analytics
            WHERE is_active = true
            ORDER BY start_date DESC
            LIMIT 15
        """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_sponsor_analytics(sponsor_type: str = "") -> str:
    """Query trial analytics by sponsor — counts, phases, enrollment."""
    if sponsor_type:
        sql = f"""
            SELECT
                lead_sponsor,
                sponsor_type,
                COUNT(*) AS total_trials,
                SUM(CASE WHEN is_active THEN 1 ELSE 0 END) AS active_trials,
                SUM(CASE WHEN is_completed THEN 1 ELSE 0 END) AS completed_trials,
                AVG(enrollment_count) AS avg_enrollment
            FROM pharma_agent_db.marts.trial_analytics
            WHERE sponsor_type = '{sponsor_type}'
            GROUP BY lead_sponsor, sponsor_type
            ORDER BY total_trials DESC
            LIMIT 15
        """
    else:
        sql = """
            SELECT
                sponsor_type,
                COUNT(*) AS total_trials,
                AVG(enrollment_count) AS avg_enrollment
            FROM pharma_agent_db.marts.trial_analytics
            GROUP BY sponsor_type
            ORDER BY total_trials DESC
        """
    results = run_query(sql)
    return json.dumps(results, default=str)


@tool
def query_trial_by_nct_id(nct_id: str) -> str:
    """Get full details for a specific trial by NCT ID."""
    sql = f"""
        SELECT *
        FROM pharma_agent_db.marts.trial_analytics
        WHERE nct_id = '{nct_id.upper()}'
        LIMIT 1
    """
    results = run_query(sql)
    return json.dumps(results, default=str)


def run_trial_agent(question: str) -> dict:
    """
    Trial Data Agent — answers questions about clinical trials
    using structured SQL queries on ClinicalTrials.gov data.
    """
    tools = [
        query_trial_counts,
        query_active_trials,
        query_sponsor_analytics,
        query_trial_by_nct_id
    ]

    tool_map = {t.name: t for t in tools}

    # Step 1 — decide which tool to use
    tool_selection_prompt = f"""You are a clinical trial data analyst.
A user asked: "{question}"

Available tools:
- query_trial_counts: for questions about counts, distributions, phases, statuses
- query_active_trials: for questions about currently recruiting or active trials
- query_sponsor_analytics: for questions about sponsors, companies, universities
- query_trial_by_nct_id: for questions about a specific trial by NCT ID

Respond with ONLY a JSON object like:
{{"tool": "tool_name", "input": "input_value"}}

For query_trial_counts and query_sponsor_analytics with no filter, use empty string as input.
For query_active_trials, extract any condition keyword from the question.
For query_trial_by_nct_id, extract the NCT ID."""

    tool_decision = run_cortex_complete(tool_selection_prompt)

    try:
        import re
        json_match = re.search(r'\{.*\}', tool_decision, re.DOTALL)
        if json_match:
            decision = json.loads(json_match.group())
            tool_name = decision.get("tool", "query_trial_counts")
            tool_input = decision.get("input", "")
        else:
            tool_name = "query_trial_counts"
            tool_input = ""
    except Exception:
        tool_name = "query_trial_counts"
        tool_input = ""

    # Step 2 — execute the tool
    selected_tool = tool_map.get(tool_name, query_trial_counts)
    raw_results = selected_tool.invoke(tool_input)

    # Step 3 — generate natural language answer
    answer_prompt = f"""You are a clinical trial data analyst.
A user asked: "{question}"

Here is the data from our clinical trials database:
{raw_results}

Provide a clear, concise answer using the data above.
Include specific numbers and highlight key insights.
Keep the answer under 200 words."""

    answer = run_cortex_complete(answer_prompt)

    return {
        "agent": "Trial Data Agent",
        "tool_used": tool_name,
        "question": question,
        "answer": answer,
        "raw_data": raw_results
    }