"""Request-scoped retrieval credentials. Never stored in tool args or checkpoints."""
from contextlib import contextmanager
from contextvars import ContextVar

_request_key=ContextVar('retrieval_key',default='')
HEADER='x-mediamind-openrouter-key'

@contextmanager
def retrieval_key(key):
    token=_request_key.set(key or '')
    try:yield
    finally:_request_key.reset(token)


def current_key():
    key=_request_key.get()
    if key:return key
    # Lazy import avoids a Library <-> workspace initialization cycle. This
    # reads the current page key, so fresh Library instances see key rotations.
    from mediamind.api.library import connection_key
    return connection_key()
