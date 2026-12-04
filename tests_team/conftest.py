import pytest
from mediamind.agents import local_state
from mediamind.library.library_service import Library
from evaluation import library_fixtures


@pytest.fixture(autouse=True)
def isolated_local_state(tmp_path,monkeypatch):
    """Preferences, notes, lessons and the default Role 2 library must never be the real data folder."""
    monkeypatch.setattr(local_state,'DATA',tmp_path/'local-state')
    monkeypatch.setattr(local_state,'DB',tmp_path/'local-state'/'memory.sqlite3')
    monkeypatch.setenv('CITATION_INDEX_DIR',str(tmp_path/'library'))


@pytest.fixture
def sample_library(tmp_path,monkeypatch,request):
    """The three sample recipes in an isolated Role 2 library, on the instance as self.lib and self.ids.
    The model reranker cannot run offline, so searches that ask for it use Role 2's hybrid ranking instead."""
    original=Library.search_passages
    def offline(self,query,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal',rerank=True):
        return original(self,query,category,collection_id,after,before,defenses,modality,False)
    monkeypatch.setattr(Library,'search_passages',offline)
    with library_fixtures.isolated_library(tmp_path/'library') as lib:
        ids=library_fixtures.load_samples(lib)
        if request.instance is not None:request.instance.lib,request.instance.ids=lib,ids
        yield lib
