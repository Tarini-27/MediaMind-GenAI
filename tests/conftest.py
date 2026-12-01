import pytest
from capstone import local_state


@pytest.fixture(autouse=True)
def isolated_local_state(tmp_path,monkeypatch):
    """Preferences, notes and lessons live in local_state, which no test may share with the real data folder.
    Agent fixtures are built in the legacy store; Role 2 adapter tests opt in with SOURCE_BACKEND=role2."""
    monkeypatch.setattr(local_state,'DATA',tmp_path/'local-state')
    monkeypatch.setattr(local_state,'DB',tmp_path/'local-state'/'memory.sqlite3')
    monkeypatch.setenv('SOURCE_BACKEND','legacy')
