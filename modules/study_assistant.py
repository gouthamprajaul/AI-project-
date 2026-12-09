"""Module 7: Conversational AI Study Assistant (Offline Engine + Optional LLM)."""

import streamlit as st

from agent.intelligent_agent import StudyGeniusAgent
from modules.ui_components import render_empty_state


QUICK_PROMPTS = [
    "What should I study today?",
    "Which assignment should I complete first?",
    "How many hours should I study?",
    "Which subjects need more attention?",
    "What deadlines are approaching?",
    "Create a revision plan for my exams.",
]


def render_study_assistant(agent: StudyGeniusAgent, student_id: int | None) -> None:
    """Render conversational AI Study Assistant grounded in live SQLite student data."""
    st.markdown("### AI Study Assistant")
    st.caption(
        "Ask questions about your workload, deadlines, priorities, and revision strategy. "
        "Runs 100% offline on the StudyGenius Decision Engine, with optional LLM API enhancement."
    )

    if student_id is None:
        render_empty_state("No Student Profile", "Create a profile or load sample data to chat with your AI companion.")
        return

    with st.expander("Optional LLM Enhancement Settings (Works Fully Offline Without API Key)", expanded=False):
        c1, c2, c3 = st.columns([2, 1.5, 1])
        with c1:
            api_key = st.text_input(
                "OpenAI-Compatible API Key (Optional)",
                type="password",
                value=st.session_state.get("llm_api_key", ""),
                placeholder="Leave blank for offline Decision Engine",
            )
            st.session_state["llm_api_key"] = api_key
        with c2:
            api_base = st.text_input(
                "API Base URL",
                value=st.session_state.get("llm_api_base", "https://api.openai.com/v1"),
            )
            st.session_state["llm_api_base"] = api_base
        with c3:
            model_name = st.text_input(
                "Model Name",
                value=st.session_state.get("llm_model_name", "gpt-4o-mini"),
            )
            st.session_state["llm_model_name"] = model_name

    if "assistant_messages" not in st.session_state:
        st.session_state["assistant_messages"] = [
            {
                "role": "assistant",
                "content": (
                    "Hello! I'm **STUDYGENIUS AI**. Every answer I give is computed directly from your "
                    "live subjects, deadlines, priority scores, and study history. Try one of the quick questions below or ask your own!"
                ),
                "mode": "Offline Decision Engine",
            }
        ]

    # Quick Prompt Buttons
    st.markdown("**Quick Academic Queries:**")
    cols = st.columns(3)
    selected_quick = None
    for idx, prompt in enumerate(QUICK_PROMPTS):
        with cols[idx % 3]:
            if st.button(prompt, key=f"qp_{idx}", use_container_width=True):
                selected_quick = prompt

    col_clear, _ = st.columns([1, 4])
    with col_clear:
        if st.button("Clear Conversation", use_container_width=True):
            st.session_state["assistant_messages"] = st.session_state["assistant_messages"][:1]
            st.rerun()

    # Render chat history
    for msg in st.session_state["assistant_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("mode"):
                st.caption(f"Engine: {msg['mode']}")

    typed_query = st.chat_input("Ask StudyGenius AI about your study plan, deadlines, or exams...")
    active_query = selected_quick or typed_query

    if active_query:
        st.session_state["assistant_messages"].append({"role": "user", "content": active_query})
        result = agent.answer_query(
            student_id=student_id,
            user_query=active_query,
            api_key=st.session_state.get("llm_api_key", ""),
            api_base=st.session_state.get("llm_api_base", "https://api.openai.com/v1"),
            model_name=st.session_state.get("llm_model_name", "gpt-4o-mini"),
        )
        st.session_state["assistant_messages"].append(
            {
                "role": "assistant",
                "content": result["answer"],
                "mode": result["mode"],
            }
        )
        st.rerun()

