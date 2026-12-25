import time
from approval_store import create_pending, resolve

def test_approval_is_user_bound_and_single_use(tmp_path, monkeypatch):
    monkeypatch.setenv("APPROVAL_DB_PATH", str(tmp_path / "approvals.sqlite3"))
    approval_id = create_pending(123, 456, "EURUSD", "CALL", 1.08, 4)
    assert resolve(approval_id, 999, "approved_manual") == "unavailable"
    assert resolve(approval_id, 123, "approved_manual") == "approved_manual"
    assert resolve(approval_id, 123, "cancelled") == "already_resolved"

def test_expired_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("APPROVAL_DB_PATH", str(tmp_path / "approvals.sqlite3"))
    approval_id = create_pending(123, 456, "EURUSD", "PUT", 1.08, 3, ttl_seconds=-1)
    assert resolve(approval_id, 123, "approved_manual") == "expired"
