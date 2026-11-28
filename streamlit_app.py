"""Community Cloud entry point. Personal-host APIs are never exposed by this server."""

import re
import tempfile
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from cloud_workspace import dispatch, frontend, frontend_version, prepare_runtime

st.set_page_config(
    page_title="Al-ʿIlm",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)


st.html(
    '<style>[data-testid="stMainBlockContainer"]{max-width:100%;padding:3.5rem 0 0} iframe[title*="al_ilm_workspace"]{display:block;width:100%}</style>'
)


@st.cache_resource
def assets(version):
    dest = Path(tempfile.mkdtemp(prefix="al-ilm-ui-"))
    frontend(dest)
    return dest


@st.cache_resource
def runtime(dest):
    prepare_runtime(dest)
    return True


version = frontend_version()
dest = assets(version)
workspace = components.declare_component(f"al_ilm_workspace_{version}", path=str(dest))
reply = st.session_state.get("workspace_reply")
request = workspace(reply=reply, key="workspace", default=None)
if (
    isinstance(request, dict)
    and re.fullmatch(r"[a-f0-9-]{36}", str(request.get("id", "")))
    and (not reply or request["id"] != reply["id"])
):
    try:
        if request.get("path") == "runtime":
            runtime(dest)
            result = {"json": {"ok": True}}
        elif request.get("path") == "github/connect":
            import json
            from github_connection import connection_action
            body = request.get("body")
            if not isinstance(body, str) or len(body) > 700000:
                raise ValueError("Invalid GitHub connection request.")
            result = {"json": connection_action(st.session_state, json.loads(body))}
        else:
            result = dispatch(request)
    except Exception as exc:
        result = {
            "error": str(exc)
            if isinstance(exc, ValueError)
            else "This operation could not finish on the Streamlit host."
        }
    st.session_state.workspace_reply = {"id": request["id"], **result}
    st.rerun()
