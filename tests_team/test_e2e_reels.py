"""End-to-end reels runner, offline: C0 answers against a Role 2 library of sample sources."""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from mediamind.agents import local_state
from evaluation import e2e_reels


def run_main(run,library,*extra):
    with patch('builtins.print'),patch('dotenv.load_dotenv'):
        e2e_reels.main(['--run-dir',str(run),'--library',str(library.directory),'--workflows','fixed',*extra])
    return sorted((run/'asks').iterdir())


def test_answers_cite_saved_sources_by_title_and_restore_paths(sample_library,tmp_path):
    original=(local_state.DATA,local_state.DB,os.environ.get('CITATION_INDEX_DIR'))
    with patch.dict(os.environ,{'OPENROUTER_API_KEY':'openrouter-test'}):[asked]=run_main(tmp_path/'run',sample_library)
    results=[json.loads(x) for x in (asked/'results.jsonl').read_text().splitlines()]
    summary=json.loads((asked/'summary.json').read_text())
    assert len(results)==len(e2e_reels.SMOKE_QUESTIONS)
    cited={p.split(':')[0] for r in results if r['answer'] for c in r['answer']['claims'] for p in c['cited']}
    assert cited and cited<={'Pan paneer & peppers','Besan breakfast chilla','Baked apple oats'}
    assert (summary['sources'],summary['metrics']['C0']['mean_model_calls'])==(3,0)
    assert all((asked/r['trace_file']).is_file() for r in results)
    assert (local_state.DATA,local_state.DB,os.environ.get('CITATION_INDEX_DIR'))==original
    assert 'openrouter-test' not in (asked/'results.jsonl').read_text()+(asked/'summary.json').read_text()


def test_each_round_keeps_its_own_results(sample_library,tmp_path):
    run_main(tmp_path/'run',sample_library)
    rounds=run_main(tmp_path/'run',sample_library)
    assert len(rounds)==2 and all((r/'results.jsonl').exists() and any((r/'traces').iterdir()) for r in rounds)


def test_empty_library_is_refused(tmp_path):
    with pytest.raises(SystemExit,match='No ready sources'):
        e2e_reels.main(['--run-dir',str(tmp_path/'run'),'--library',str(tmp_path/'empty'),'--workflows','fixed'])
