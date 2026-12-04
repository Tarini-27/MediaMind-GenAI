"""Signed approvals: only the human Approve endpoint can produce a valid approval (lecture p.38)."""
import json
import os
import stat

import pytest
from fastapi.testclient import TestClient

from mediamind.api import store
from mediamind.api.main import app, gate
from mediamind.control import signing
from mediamind.control.approval import ApprovalError, payload_hash
from mediamind.db import connect
from mediamind.runs import load_trace

client = TestClient(app)
U = "sign-demo"


def item(title="signed item"):
    return store.save_item({"user_id": U, "media": "x.png", "category": "other", "title": title})["id"]


def propose_edit(rid, title="new title"):
    return client.post(f"/items/{rid}/update", json={"user_id": U, "title": title}).json()


def forge_approved(pid):
    """What an attacker with database access could do: mark it approved with the correct (unkeyed) hash."""
    with connect() as c:
        r = c.execute("SELECT * FROM proposals WHERE id = ?", (pid,)).fetchone()
        h = payload_hash(r["user_id"], r["action"], json.loads(r["payload"]))
        c.execute("UPDATE proposals SET status='approved', approved_hash=?, approved_at=?, approval_sig=? WHERE id=?",
                  (h, "2026-12-04T10:00:00+00:00", "deadbeef:" + "0" * 64, pid))


def test_approval_is_signed_and_verifiable():
    rid = item()
    p = propose_edit(rid)
    r = client.post(f"/approvals/{p['proposal_id']}/approve", json={"user_id": U}).json()
    assert r["status"] == "updated" and r["signed_by_key"] == signing.key_id()
    v = client.get(f"/approvals/{p['proposal_id']}/verify", params={"user_id": U}).json()
    assert v["signature_valid"] and v["payload_unchanged"] and v["status"] == "executed"
    assert v["signed_by_key"] == v["current_key"]


def test_forged_approval_in_database_never_writes():
    rid = item("keep me")
    p = propose_edit(rid, "hijacked")
    forge_approved(p["proposal_id"])
    with pytest.raises(ApprovalError, match="signature invalid"):
        gate.execute(p["proposal_id"], U, lambda payload: store.update_item(payload))
    assert store.get_item(rid)["title"] == "keep me"                     # nothing written
    assert gate.get(p["proposal_id"], U).status.value == "pending"      # voided: a person must approve again
    assert client.get(f"/approvals/{p['proposal_id']}/verify", params={"user_id": U}).json()["signature_valid"] is False


@pytest.mark.parametrize("column,value", [("approved_at", "2030-01-01T00:00:00+00:00"), ("action", "library.soft_delete"),
                                          ("user_id", "sign-mallory")])
def test_signature_covers_every_field(column, value):
    rid = item()
    p = propose_edit(rid)
    pid = p["proposal_id"]
    gate.approve(pid, U)                                   # a real, signed approval ...
    with connect() as c:                                   # ... then one signed field is changed in the database
        c.execute(f"UPDATE proposals SET {column} = ? WHERE id = ?", (value, pid))
    owner = value if column == "user_id" else U
    with pytest.raises(ApprovalError):
        gate.execute(pid, owner, lambda payload: store.update_item(payload))
    assert store.get_item(rid)["title"] == "signed item"


def test_key_rotation_voids_signed_but_unexecuted(monkeypatch):
    rid = item()
    pid = propose_edit(rid)["proposal_id"]
    gate.approve(pid, U)
    monkeypatch.setenv("APPROVAL_SIGNING_KEY", "a-completely-different-key-123456")
    signing.reset_cache()
    try:
        with pytest.raises(ApprovalError, match="signature invalid"):
            gate.execute(pid, U, lambda payload: store.update_item(payload))
    finally:
        monkeypatch.delenv("APPROVAL_SIGNING_KEY")
        signing.reset_cache()


def test_key_file_private_and_key_never_exposed():
    rid = item()
    p = propose_edit(rid)
    r = client.post(f"/approvals/{p['proposal_id']}/approve", json={"user_id": U}).json()
    path = signing._key_file()
    assert path.exists()
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    key = path.read_text().strip()
    trace = json.dumps(load_trace(r["run_id"]))
    assert key not in json.dumps(r) and key not in trace
    with connect() as c:
        sig = c.execute("SELECT approval_sig FROM proposals WHERE id=?", (p["proposal_id"],)).fetchone()[0]
    assert key not in sig and sig.split(":")[1] not in trace          # the MAC itself stays out of traces too


def test_edit_and_reject_clear_the_signature():
    rid = item()
    pid = propose_edit(rid)["proposal_id"]
    gate.approve(pid, U)
    gate.edit(pid, U, {**gate.get(pid, U).payload, "title": "changed"})
    p = gate.get(pid, U)
    assert p.approval_sig is None and p.status.value == "pending"
    gate.approve(pid, U)
    gate.reject(pid, U)
    assert gate.get(pid, U).approval_sig is None
