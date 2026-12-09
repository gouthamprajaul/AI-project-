"""Module 9: Agent Activity Log & Explainability Inspector."""

import pandas as pd
import streamlit as st

from agent.intelligent_agent import StudyGeniusAgent
from modules.ui_components import render_empty_state
from utils.helpers import safe_escape


def render_activity_log(agent: StudyGeniusAgent, student_id: int | None) -> None:
    """Display explainable agent decision records, tool calls, priority scores, and reasoning."""
    st.markdown("### Agent Activity Log & Decision Explainability")
    st.caption(
        "Every decision, selected task, priority score, and schedule adaptation is recorded "
        "so you can inspect exactly why the AI agent acted."
    )

    if student_id is None:
        render_empty_state("No Student Profile", "Create a profile or load sample data to view agent logs.")
        return

    c1, c2 = st.columns([3, 1])
    with c2:
        if st.button("Run Fresh Audit Cycle", type="primary", use_container_width=True):
            agent.run_agent_cycle(student_id, force_reschedule=False)
            st.toast("New agent decision cycle logged.", icon="✅")
            st.rerun()

    decisions = agent.memory.get_recent_decisions(student_id, limit=50)
    memories = agent.memory.recall(student_id)

    if not decisions:
        render_empty_state(
            "No Agent Decisions Logged Yet",
            "Click 'Run Fresh Audit Cycle' above or run the agent from the Dashboard.",
        )
        return

    with c1:
        filter_tool = st.text_input("Filter by tool, task, or keyword", placeholder="e.g., reschedule, Exam, A*...")

    filtered = [
        d
        for d in decisions
        if not filter_tool.strip()
        or filter_tool.lower() in (d.tool_used or "").lower()
        or filter_tool.lower() in (d.selected_task_title or "").lower()
        or filter_tool.lower() in (d.action_taken or "").lower()
        or filter_tool.lower() in (d.reasoning or "").lower()
    ]

    for dec in filtered:
        score_str = f"{dec.priority_score:.1f}/100" if dec.priority_score is not None else "N/A"
        st.markdown(
            f"""
            <div class="sg-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                    <strong style="color:#F8FAFC;font-size:1rem;">{safe_escape(dec.action_taken)}</strong>
                    <span style="color:#94A3B8;font-size:0.8rem;">
                        Cycle: <code>{safe_escape(dec.cycle_id)}</code> &bull;
                        {safe_escape(dec.created_at.strftime('%b %d, %Y %I:%M:%S %p'))}
                    </span>
                </div>
                <div style="font-size:0.84rem;color:#22D3EE;margin-top:0.3rem;">
                    Tools Invoked: <code>{safe_escape(dec.tool_used)}</code>
                    {f' &bull; Selected Task: <strong>{safe_escape(dec.selected_task_title)}</strong> (Priority {score_str})' if dec.selected_task_title else ''}
                </div>
                <div style="font-size:0.88rem;color:#CBD5E1;margin-top:0.45rem;line-height:1.5;">
                    <strong>Reasoning:</strong> {safe_escape(dec.reasoning)}<br/>
                    <strong>Recommendation:</strong> {safe_escape(dec.recommendation)}
                    {f'<br/><strong>Schedule Changes:</strong> {safe_escape(dec.schedule_changes)}' if dec.schedule_changes else ''}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("#### Agent Long-Term Memory Snapshot")
    if memories:
        mdf = pd.DataFrame(
            [
                {
                    "Memory Key": m["memory_key"],
                    "Type": m["memory_type"],
                    "Confidence": f"{m['confidence']:.0%}",
                    "Observations": m["observation_count"],
                    "Details": m["value"].get("reason", str(m["value"])),
                    "Updated": m["last_updated"].strftime("%b %d, %I:%M %p"),
                }
                for m in memories
            ]
        )
        st.dataframe(mdf, use_container_width=True, hide_index=True)

