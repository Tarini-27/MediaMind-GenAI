import os
import tempfile

# Tests must never touch the developer's real database or media folders.
# Set before anything imports mediamind.api.
_tmp = tempfile.mkdtemp(prefix="mm_test_")
# Tests are self-contained, whatever the shell or `docker compose run` passes in:
os.environ["MEDIAMIND_CONFIG"] = os.path.join(os.path.dirname(__file__), "..", "config", "mediamind.yaml")  # not e2_*
os.environ.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)   # test runs never reach your Tempo / traces dashboard
os.environ["MEDIAMIND_DB"] = os.path.join(_tmp, "test.sqlite")
os.environ["MEDIAMIND_DATA"] = os.path.join(_tmp, "data")
os.environ["MEDIAMIND_TRACES"] = os.path.join(_tmp, "traces")
# Most tests exercise one layer with an explicit user_id; tests/test_auth.py turns login back on.
os.environ["MEDIAMIND_AUTH"] = "off"
# API-layer tests use the keyword stub; tests/test_agents.py runs the real agent graph.
os.environ["MEDIAMIND_RUNNER"] = "stub"
# Role 2 library and Role 3 agent state in temp folders; no background media workers in tests.
os.environ["CITATION_INDEX_DIR"] = os.path.join(_tmp, "library")
os.environ["KNOWLEDGE_DATA_DIR"] = os.path.join(_tmp, "agents")
os.environ["MEDIAMIND_LIBRARY_WORKERS"] = "off"
os.environ["MEDIAMIND_VOICE_PRELOAD"] = "off"      # no speech model download in tests
os.environ["MEDIAMIND_RERANK"] = "off"           # the model reranker needs a key; tests use keyword search
_ws = os.path.join(_tmp, "workspace.json")
with open(_ws, "w") as _f:
    _f.write('{"retrieval_mode": "bm25", "max_results_per_source": 3}')
os.environ["ROLE2_WORKSPACE_CONFIG"] = _ws
