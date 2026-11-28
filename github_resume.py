"""Short-lived, tab-bound server-side GitHub session continuation.

No GitHub tokens are returned to the browser. A random opaque tab handle is
hashed before indexing this process-local cache. Full host restarts may clear it.
"""
import copy
import hashlib
import re
import threading
import time

from github_connection import STATE, connection_action

MAX_SESSIONS = 128
_HANDLE = re.compile(r"[a-f0-9]{64}")
_LOCK = threading.RLock()
_STRIPES = [threading.Lock() for _ in range(32)]
_SESSIONS = {}


def resumable_connection(session, payload, call=connection_action, now=time.time):
    if not isinstance(payload, dict):
        raise ValueError("Invalid connection request.")
    handle = payload.get("resume_handle")
    if handle is None:
        return call(session, payload)
    if not isinstance(handle, str) or not _HANDLE.fullmatch(handle):
        raise ValueError("Invalid connection continuation handle.")
    key = hashlib.sha256(handle.encode("ascii")).hexdigest()
    stripe = _STRIPES[int(key[:8], 16) % len(_STRIPES)]
    # Serialize requests for this handle, including consuming a review approval.
    with stripe:
        with _LOCK:
            current = now()
            for k, state in list(_SESSIONS.items()):
                if state.get("expires", 0) <= current:
                    del _SESSIONS[k]
            cached = _SESSIONS.get(key)
            # One-time migration from a live session; never revive a removed handle.
            if cached is None and session.get("_alilm_resume_key") is None:
                old = session.get(STATE, {})
                if old.get("expires", 0) > current and len(_SESSIONS) < MAX_SESSIONS:
                    cached = copy.deepcopy(old)
            if cached is None and payload.get("action") == "start" and len(_SESSIONS) >= MAX_SESSIONS:
                raise ValueError("Connection capacity reached. Try again after an existing session expires.")
            session["_alilm_resume_key"] = key
            if cached is not None:
                session[STATE] = copy.deepcopy(cached)
            else:
                session.pop(STATE, None)
        clean = {k:v for k,v in payload.items() if k != "resume_handle"}
        try:
            result = call(session, clean)
        finally:
            with _LOCK:
                state = session.get(STATE, {})
                if state.get("expires", 0) > now() and (key in _SESSIONS or len(_SESSIONS) < MAX_SESSIONS):
                    _SESSIONS[key] = copy.deepcopy(state)
                else:
                    _SESSIONS.pop(key, None)
                # Canonical state lives in the cache, never a stale session copy.
                session.pop(STATE, None)
        return result
