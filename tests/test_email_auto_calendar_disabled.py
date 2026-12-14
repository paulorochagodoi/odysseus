"""Auto calendar writes stay off unless email_auto_calendar is explicitly enabled."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from routes.email import email_pollers as pollers


def test_calendar_automation_disabled_by_default():
    assert pollers._calendar_automation_enabled({}) is False
    assert pollers._calendar_automation_enabled(None) is False
    assert pollers._calendar_automation_enabled({"email_auto_calendar": False}) is False
    assert pollers._calendar_automation_enabled({"email_auto_calendar": True}) is True


@pytest.mark.asyncio
async def test_pass_does_not_import_or_create_when_auto_calendar_is_off(monkeypatch):
    settings = {
        "email_auto_summarize": False,
        "email_auto_reply": False,
        "email_auto_tag": False,
        "email_auto_spam": False,
        "email_auto_calendar": False,
    }
    monkeypatch.setattr(pollers, "_load_settings", lambda: dict(settings))
    monkeypatch.setattr(pollers, "_effective_settings_for_email_account", lambda s, _a: dict(s))
    monkeypatch.setattr(pollers, "_owner_for_email_account", lambda _a: "owner")

    imap_connect = MagicMock(side_effect=AssertionError("IMAP should not be used"))
    monkeypatch.setattr(pollers, "_imap_connect", imap_connect)
    import_attachments = AsyncMock(side_effect=AssertionError("ICS import should not be used"))
    monkeypatch.setattr(pollers, "_import_calendar_attachments", import_attachments)

    result = await pollers._auto_summarize_pass_single(days_back=1, account_id="acct")
    assert result == "Nothing to do"
    imap_connect.assert_not_called()
    import_attachments.assert_not_called()


@pytest.mark.asyncio
async def test_scheduled_do_calendar_does_not_override_disabled_setting(monkeypatch):
    stored = {
        "email_auto_summarize": False,
        "email_auto_reply": False,
        "email_auto_tag": False,
        "email_auto_spam": False,
        "email_auto_calendar": False,
        "_email_auto_reply_draft_only": False,
    }

    def load():
        return dict(stored)

    def save(new_settings):
        stored.clear()
        stored.update(new_settings)

    monkeypatch.setattr(pollers, "_load_settings", load)
    monkeypatch.setattr(pollers, "_save_settings", save)

    async def fake_pass(**_kwargs):
        assert stored.get("email_auto_calendar") is False
        return "Nothing to do"

    monkeypatch.setattr(pollers, "_auto_summarize_pass", fake_pass)

    result = await pollers._run_auto_summarize_once(
        do_summary=False, do_reply=False, do_calendar=True,
    )
    assert result == "Nothing to do"
    assert stored.get("email_auto_calendar") is False


@pytest.mark.asyncio
async def test_extract_email_events_action_noops_when_disabled(monkeypatch):
    from src import builtin_actions
    from src.builtin_actions import TaskNoop

    monkeypatch.setattr(
        builtin_actions,
        "_load_settings",
        lambda: {"email_auto_calendar": False},
        raising=False,
    )
    # The action imports these from routes.email_pollers at call time.
    run_once = AsyncMock(side_effect=AssertionError("scheduled extract should not run"))
    monkeypatch.setattr(pollers, "_run_auto_summarize_once", run_once)
    monkeypatch.setattr(pollers, "_load_settings", lambda: {"email_auto_calendar": False})
    monkeypatch.setattr(pollers, "_calendar_automation_enabled", lambda _s: False)

    with pytest.raises(TaskNoop, match="auto calendar is disabled"):
        await builtin_actions.action_extract_email_events(owner="owner")
    run_once.assert_not_called()
