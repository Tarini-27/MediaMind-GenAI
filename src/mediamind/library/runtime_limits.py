"""Process-wide resource limits shared by every media preparation job."""
import threading
from functools import wraps

GPU_SLOT=threading.RLock()
VISUAL_LIMIT=4
_visual_slots=threading.BoundedSemaphore(VISUAL_LIMIT)

def configure_visual_limit(limit):
    """Startup-only override for an isolated benchmark; never per-media-file."""
    global VISUAL_LIMIT,_visual_slots
    if limit not in (1,2,4,8):raise ValueError('Unsupported visual concurrency')
    VISUAL_LIMIT=limit;_visual_slots=threading.BoundedSemaphore(limit)

def limited_visual_requests(fn):
    @wraps(fn)
    def run(*args,**kwargs):
        with _visual_slots:return fn(*args,**kwargs)
    return run
