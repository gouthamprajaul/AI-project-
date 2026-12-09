"""Automated UI integration tests using Streamlit AppTest across all 7 modules."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_FILE = Path(__file__).resolve().parent.parent / "app.py"


def test_all_pages_render_and_interact_without_errors(tmp_path, monkeypatch):
    """Verify every sidebar module and key interactive buttons run cleanly in Streamlit."""
    test_db = tmp_path / "ui_test.db"
    monkeypatch.setattr("config.DB_PATH", test_db)
    monkeypatch.setattr("config.DATABASE_URL", f"sqlite:///{test_db}")
    monkeypatch.setattr("database.db.DATABASE_URL", f"sqlite:///{test_db}")
    monkeypatch.setattr("app.DB_PATH", test_db)

    at = AppTest.from_file(APP_FILE, default_timeout=25)
    at.run()
    assert not at.exception, f"Dashboard raised exception: {at.exception}"
    assert not at.error

    # Navigate across every module in the sidebar radio
    nav_pages = [
        "AI Decision & Planner",
        "Task Manager",
        "AI Study Assistant",
        "Performance Analytics",
        "Agent Activity Log",
        "Student Profile",
        "Dashboard",
    ]
    for page in nav_pages:
        at.radio[0].set_value(page).run()
        assert not at.exception, f"Page '{page}' raised exception: {at.exception}"
        assert not at.error, f"Page '{page}' displayed error: {at.error}"

    # Test interactive button on Dashboard: Run AI Agent
    run_btn = next((b for b in at.button if b.label == "Run AI Agent"), None)
    assert run_btn is not None
    run_btn.click().run()
    assert not at.exception

    # Test interactive quick prompt on AI Study Assistant
    at.radio[0].set_value("AI Study Assistant").run()
    qp_btn = next((b for b in at.button if b.label == "What should I study today?"), None)
    assert qp_btn is not None
    qp_btn.click().run()
    assert not at.exception
    assert len(at.chat_message) >= 2
