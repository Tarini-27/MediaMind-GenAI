"""Memory consent, async CRUD, process restart and documented retention limits."""
import asyncio,json,os,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import pytest
from mediamind.agents import local_state as app
from mediamind.agents import storage
from mediamind.agents.memory import PersistentStore

@pytest.fixture
def isolated(tmp_path):
    with patch.object(app,'DATA',tmp_path),patch.object(app,'DB',tmp_path/'memory.sqlite3'):
        app.init();storage.init();yield tmp_path

def test_consent_correction_expiry_and_delete(isolated):
    with pytest.raises(ValueError):storage.set_memory('answer_style','brief')
    storage.set_memory('answer_style','brief',True);storage.set_memory('answer_style','detailed',True)
    assert storage.memory()['answer_style']=='detailed'
    with app.conn() as c:c.execute('UPDATE preferences SET expires=0')
    assert storage.memory()=={}
    storage.set_memory('answer_style','brief',True);storage.delete_memory();assert storage.memory()=={}

def test_async_store_and_durable_delete(isolated):
    async def run():
        store=PersistentStore();await store.aput(('audit','preferences'),'current',{'answer_style':'brief'})
        assert (await store.aget(('audit','preferences'),'current')).value['answer_style']=='brief'
        await store.adelete(('audit','preferences'),'current')
        assert await store.aget(('audit','preferences'),'current') is None
    asyncio.run(run());assert PersistentStore().get(('audit','preferences'),'current') is None

def test_store_survives_real_process_restart_and_delete(isolated):
    store=PersistentStore();store.put(('audit','preferences'),'current',{'answer_style':'brief'})
    env={**os.environ,'KNOWLEDGE_DATA_DIR':str(isolated),'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')}
    code="from mediamind.agents.memory import PersistentStore; s=PersistentStore(); assert s.get(('audit','preferences'),'current').value=={'answer_style':'brief'}; s.delete(('audit','preferences'),'current')"
    subprocess.run([sys.executable,'-c',code],env=env,check=True,capture_output=True)
    assert PersistentStore().get(('audit','preferences'),'current') is None

def test_authoritative_expiry_does_not_physically_expire_old_graph_snapshot(isolated):
    storage.set_memory('answer_style','brief',True)
    store=PersistentStore();store.put(('local','preferences'),'current',storage.memory())
    with app.conn() as c:c.execute('UPDATE preferences SET expires=0')
    assert storage.memory()=={}
    # Explicitly record the retention limitation: graph supervisor refreshes
    # this on the next enabled run; consumers must not trust the raw snapshot.
    assert PersistentStore().get(('local','preferences'),'current').value=={'answer_style':'brief'}

def test_existing_memory_api_deletes_both_preferences_and_graph_snapshot(isolated):
    from fastapi.testclient import TestClient
    from mediamind.api.app import api
    store=PersistentStore();client=TestClient(api);headers={'X-App-Request':'1'}
    refused=client.post('/api/memory',json={'key':'answer_style','value':'brief'},headers=headers)
    assert refused.status_code==400
    saved=client.post('/api/memory',json={'key':'answer_style','value':'brief','consent':True},headers=headers)
    assert saved.json()['preferences']['answer_style']=='brief'
    store.put(('local','preferences'),'current',storage.memory())
    deleted=client.post('/api/memory',json={'action':'delete'},headers=headers)
    assert deleted.json()['preferences']=={}
    assert storage.memory()=={}
    assert PersistentStore().get(('local','preferences'),'current') is None
