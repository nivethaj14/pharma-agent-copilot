import streamlit as st
from src.orchestrator import run_orchestrator

st.set_page_config(
    page_title="PharmaAgent — Clinical Trial Copilot",
    page_icon="🧬",
    layout="wide"
)

st.title("🧬 PharmaAgent")
st.subheader("Agentic Clinical Trial Operations Copilot")
st.markdown(
    "A multi-agent AI system for clinical trial intelligence "
    "and pharmacovigilance signal detection."
)

st.divider()

with st.sidebar:
    st.header("About")
    st.markdown("""
    **PharmaAgent** orchestrates 3 specialized AI agents:
    
    🔬 **Trial Data Agent**
    Queries ClinicalTrials.gov structured data
    
    ⚠️ **Adverse Event Agent** 
    Detects FDA FAERS safety signals
    
    📋 **Regulatory Agent**
    Searches FDA guidance documents
    """)

    st.divider()
    st.info(
        "ℹ️ **Portfolio Demo**\n\n"
        "Running on a Snowflake trial account. "
        "If the app is slow to respond, the warehouse "
        "may be warming up — please wait 10-15 seconds "
        "and try again.\n\n"
        "Built by Nivetha Jayaram Raja · "
        "[LinkedIn](https://www.linkedin.com/in/nivetha-jayaram-raja-data-analytics/)"
    )

    st.divider()
    st.header("Sample Questions")

    sample_questions = [
        "How many phase 3 trials are currently recruiting?",
        "What are the top safety signals for cancer drugs?",
        "Which sponsors have the most active oncology trials?",
        "What adverse events are associated with XTANDI?",
        "Show me signals that require human review",
        "What is the relationship between trial phases and adverse events?"
    ]

    for q in sample_questions:
        if st.button(q, use_container_width=True):
            st.session_state.question = q

    st.divider()
    st.header("Agent Activity")
    if "last_result" in st.session_state:
        result = st.session_state.last_result
        st.markdown(f"**Question type:** `{result.get('question_type', '')}`")
        st.markdown("**Agents invoked:**")
        for agent in result.get("agents_used", []):
            st.markdown(f"- ✅ {agent}")
        if result.get("requires_human_review"):
            st.error("⚠️ Human Review Required")
        else:
            st.success("✅ No Review Required")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "question" not in st.session_state:
    st.session_state.question = ""

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            if message.get("requires_human_review"):
                st.error("⚠️ This response requires human review")
            cols = st.columns(3)
            cols[0].metric("Question Type", message.get("question_type", ""))
            cols[1].metric("Agents Used", len(message.get("agents_used", [])))
            cols[2].metric(
                "Human Review",
                "Required" if message.get("requires_human_review") else "Not Required"
            )
            if message.get("agents_used"):
                with st.expander("🤖 Agent activity details"):
                    for agent in message.get("agents_used", []):
                        st.markdown(f"- ✅ **{agent}** invoked")
                    if message.get("trial_result"):
                        st.markdown(
                            f"**Trial tool used:** "
                            f"`{message['trial_result'].get('tool_used', '')}`"
                        )
                    if message.get("faers_result"):
                        st.markdown(
                            f"**FAERS tool used:** "
                            f"`{message['faers_result'].get('tool_used', '')}`"
                        )

if st.session_state.question:
    prompt = st.session_state.question
    st.session_state.question = ""
else:
    prompt = st.chat_input(
        "Ask about clinical trials, safety signals, or regulatory guidance..."
    )

if prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Orchestrating agents..."):
            result = run_orchestrator(prompt)

        st.session_state.last_result = result

        if result.get("requires_human_review"):
            st.error("⚠️ This response requires human review")

        st.markdown(result["final_answer"])

        cols = st.columns(3)
        cols[0].metric("Question Type", result["question_type"])
        cols[1].metric("Agents Used", len(result["agents_used"]))
        cols[2].metric(
            "Human Review",
            "Required" if result["requires_human_review"] else "Not Required"
        )

        with st.expander("🤖 Agent activity details"):
            for agent in result["agents_used"]:
                st.markdown(f"- ✅ **{agent}** invoked")
            if result.get("trial_result"):
                st.markdown(
                    f"**Trial tool used:** "
                    f"`{result['trial_result'].get('tool_used', '')}`"
                )
            if result.get("faers_result"):
                st.markdown(
                    f"**FAERS tool used:** "
                    f"`{result['faers_result'].get('tool_used', '')}`"
                )

        st.session_state.messages.append({
            "role": "assistant",
            "content": result["final_answer"],
            "question_type": result["question_type"],
            "agents_used": result["agents_used"],
            "requires_human_review": result["requires_human_review"],
            "trial_result": result.get("trial_result", {}),
            "faers_result": result.get("faers_result", {})
        })