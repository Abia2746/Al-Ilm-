"""Session-scoped GitHub App device authorization and reviewed public-repo writes."""
import base64
import json
import os
import re
import secrets
import time
import hashlib
import threading
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from repository_reader import NoRedirect, repository_name, regular_path
from source_change import prepare_source_change

STATE = "alilm_github_connection"
SHA = re.compile(r"[a-f0-9]{40}")
# Single-process, short-lived callback rendezvous; credentials stay in originating session.
_PENDING = {}
_LOCK = threading.Lock()
_CALLBACK = "https://a7vcyqu5e8jcyt9hzvpwtm.streamlit.app/"

def github_request(path, token=None, method="GET", payload=None, oauth=False):
    if oauth:
        if path not in ("/login/device/code", "/login/oauth/access_token"):
            raise ValueError("Unsupported authorization endpoint.")
        url = "https://github.com" + path
        data = urlencode(payload or {}).encode()
        headers = {"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"}
    else:
        if path != "/user" and not path.startswith("/repos/") and not re.fullmatch(r"/user/installations(?:/[1-9][0-9]*/repositories)?\?per_page=100&page=[1-9][0-9]*",path):
            raise ValueError("Unsupported GitHub endpoint.")
        url = "https://api.github.com" + path
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
    headers["User-Agent"]="AlIlmGitHubConnector/1"
    try:
        with build_opener(NoRedirect()).open(Request(url,data=data,headers=headers,method=method),timeout=12) as response:
            raw=response.read(2_000_001)
            if len(raw)>2_000_000:
                raise ValueError("GitHub response exceeded the limit.")
            return json.loads(raw)
    except HTTPError as exc:
        raise ValueError("GitHub refused the operation (HTTP %d). Check installation permissions or rate limits." % exc.code) from None
    except (URLError,TimeoutError):
        raise ValueError("GitHub could not be reached. Check GitHub before retrying a write.") from None

def connection_action(session, payload, call=github_request, now=time.time):
    if not isinstance(payload,dict):
        raise ValueError("Invalid connection request.")
    client_id=os.environ.get("ALILM_GITHUB_APP_CLIENT_ID","").strip()
    configured=bool(re.fullmatch(r"[A-Za-z0-9_]{10,100}",client_id))
    state=session.get(STATE,{})
    if state.get("expires",0)<=now():
        session.pop(STATE,None)
        state={}
    action=payload.get("action")
    if action=="status":
        return {"configured":configured,"connected":bool(state.get("token")),"login":state.get("login",""),"repo":state.get("repo",""),"pending":bool(state.get("device") or state.get("web_state"))}
    if action=="disconnect":
        if state.get("web_state"):
            with _LOCK:
                _PENDING.pop(state["web_state"],None)
        session.pop(STATE,None)
        return {"connected":False,"message":"Session disconnected. Revoke the app authorization on GitHub to invalidate it there as well."}
    if not configured:
        raise ValueError("GitHub App authorization is not configured. The operator must register a GitHub App and set ALILM_GITHUB_APP_CLIENT_ID.")
    if action=="start":
        if state.get("token"):
            raise ValueError("Disconnect the current GitHub session first.")
        if (state.get("device") or state.get("web_state")) and state.get("expires",0)>now():
            raise ValueError("An authorization is already pending. Finish or cancel it first.")
        if os.environ.get("ALILM_GITHUB_APP_CLIENT_SECRET","").strip():
            nonce=secrets.token_urlsafe(32)
            verifier=secrets.token_urlsafe(48)
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            expires=now()+600
            with _LOCK:
                for key in list(_PENDING):
                    if _PENDING[key]["expires"]<=now():
                        del _PENDING[key]
                if len(_PENDING)>=100:
                    raise ValueError("Authorization is busy. Try again shortly.")
                _PENDING[nonce]={"expires":expires}
            session[STATE]={"web_state":nonce,"verifier":verifier,"expires":expires,"next_poll":now()+5}
            url="https://github.com/login/oauth/authorize?"+urlencode({"client_id":client_id,"redirect_uri":_CALLBACK,"state":nonce,"code_challenge":challenge,"code_challenge_method":"S256"})
            return {"flow":"web","authorization_url":url,"interval":5,"expires_in":600}
        out=call("/login/device/code",method="POST",payload={"client_id":client_id},oauth=True)
        code=out.get("device_code")
        user_code=out.get("user_code")
        if not isinstance(code,str) or not isinstance(user_code,str) or not re.fullmatch(r"[A-Z0-9-]{4,20}",user_code):
            raise ValueError("GitHub did not return a device authorization.")
        interval=max(5,min(60,int(out.get("interval",5))))
        expires=max(1,min(900,int(out.get("expires_in",900))))
        session[STATE]={"device":code,"expires":now()+expires,"next_poll":now()+interval,"interval":interval}
        return {"flow":"device","verification_uri":"https://github.com/login/device","user_code":user_code,"interval":interval,"expires_in":expires}
    if action=="poll":
        if state.get("web_state"):
            if now()<state["next_poll"]:
                return {"connected":False,"pending":True,"interval":5}
            state["next_poll"]=now()+5
            session[STATE]=state
            with _LOCK:
                entry=_PENDING.get(state["web_state"])
                if entry and (entry.get("code") or entry.get("denied")):
                    entry=_PENDING.pop(state["web_state"])
                else:
                    entry=None
            if not entry:
                return {"connected":False,"pending":True,"interval":5}
            if entry.get("denied") or entry["expires"]<=now():
                session.pop(STATE,None)
                raise ValueError("GitHub authorization was declined or expired.")
            try:
                out=call("/login/oauth/access_token",method="POST",payload={"client_id":client_id,"client_secret":os.environ["ALILM_GITHUB_APP_CLIENT_SECRET"],"code":entry["code"],"redirect_uri":_CALLBACK,"code_verifier":state["verifier"]},oauth=True)
                return complete_connection(session,out,call,now)
            except Exception:
                session.pop(STATE,None)
                raise
        if not state.get("device"):
            raise ValueError("Start a new authorization.")
        if now()<state["next_poll"]:
            return {"connected":False,"pending":True,"interval":state["interval"],"message":"Waiting for GitHub authorization."}
        state["next_poll"]=now()+state["interval"]
        session[STATE]=state
        out=call("/login/oauth/access_token",method="POST",payload={"client_id":client_id,"device_code":state["device"],"grant_type":"urn:ietf:params:oauth:grant-type:device_code"},oauth=True)
        if out.get("error") in ("authorization_pending","slow_down"):
            if out["error"]=="slow_down":
                state["interval"]+=5
                state["next_poll"]=now()+state["interval"]
                session[STATE]=state
            return {"connected":False,"pending":True,"interval":state["interval"],"message":"Waiting for GitHub authorization."}
        return complete_connection(session,out,call,now)
    token=state.get("token")
    if not token:
        raise ValueError("Connect and authorize your GitHub account first.")
    if action=="repositories":
        return repository_choices(token,call)
    if action=="select":
        repo=repository_name(payload.get("repo"))
        available=repository_choices(token,call)["repositories"]
        if not any(item["name"].lower()==repo.lower() for item in available):
            raise ValueError("Choose a repository from your authorized installations.")
        info=call("/repos/"+repo,token=token)
        if info.get("private") or info.get("visibility") not in (None,"public"):
            raise ValueError("This release supports public repositories only.")
        if not info.get("permissions",{}).get("push") or info.get("archived") or info.get("disabled"):
            raise ValueError("GitHub did not confirm write access to this repository.")
        state["repo"]=repo
        state.pop("plan",None)
        session[STATE]=state
        return {"connected":True,"login":state["login"],"repo":repo}
    if action=="prepare":
        repo=repository_name(payload.get("repo"))
        if state.get("repo","").lower()!=repo.lower():
            raise ValueError("Select this repository in the connection first.")
        path,base=payload.get("path"),payload.get("base")
        if not regular_path(path) or not isinstance(base,str) or not SHA.fullmatch(base):
            raise ValueError("Choose a pinned regular source file.")
        if not re.search(r"\.(py|mjs|js|jsx|ts|tsx|html|css|md|txt|json)$",path,re.I):
            raise ValueError("Only ordinary source and text files can be changed.")
        root="/repos/"+repo
        info=call(root,token=token)
        if info.get("private") or not info.get("permissions",{}).get("push") or info.get("archived"):
            raise ValueError("Repository permission has changed.")
        branch=info["default_branch"]
        head=call(root+"/commits/"+quote(branch,safe=""),token=token)
        if head.get("sha")!=base:
            raise ValueError("Default branch changed. Inspect the repository again.")
        tree=head.get("commit",{}).get("tree",{}).get("sha","")
        if not SHA.fullmatch(tree):
            raise ValueError("Unable to verify repository tree.")
        listing=call(root+"/git/trees/"+tree+"?recursive=1",token=token)
        entry=next((v for v in listing.get("tree",[]) if v.get("path")==path),None)
        if not entry or entry.get("type")!="blob" or entry.get("mode") not in ("100644","100755") or not SHA.fullmatch(entry.get("sha","")):
            raise ValueError("Only existing regular files at the pinned commit are supported.")
        item=call(root+"/contents/"+quote(path,safe="/")+"?ref="+base,token=token)
        if item.get("type")!="file" or item.get("encoding")!="base64" or item.get("sha")!=entry["sha"] or item.get("size",250001)>250000:
            raise ValueError("The existing file must be a regular text file under 250 kB.")
        original=base64.b64decode(item["content"].replace("\n",""),validate=True).decode("utf-8")
        revised=payload.get("revised")
        review=prepare_source_change({"path":path,"original":original,"revised":revised})
        plan_id=secrets.token_hex(16)
        state["plan"]={"id":plan_id,"repo":repo,"path":path,"base":base,"branch":branch,"blob":entry["sha"],"revised":revised,"expires":now()+600}
        session[STATE]=state
        return {"plan_id":plan_id,"repo":repo,"path":path,"base":base,"patch":review["patch"],"check":review["check"]}
    if action=="publish":
        plan=state.get("plan")
        if payload.get("approve") is not True or not plan or payload.get("plan_id")!=plan["id"] or plan["expires"]<=now() or state.get("repo")!=plan["repo"]:
            raise ValueError("An unexpired reviewed change and explicit approval are required.")
        # Consume approval before external writes; do not silently retry.
        state.pop("plan",None)
        session[STATE]=state
        root="/repos/"+plan["repo"]
        head=call(root+"/commits/"+quote(plan["branch"],safe=""),token=token)
        if head.get("sha")!=plan["base"]:
            raise ValueError("Base changed after review. Prepare again.")
        branch="al-ilm/review-"+secrets.token_hex(8)
        call(root+"/git/refs",token=token,method="POST",payload={"ref":"refs/heads/"+branch,"sha":plan["base"]})
        try:
            out=call(root+"/contents/"+quote(plan["path"],safe="/"),token=token,method="PUT",payload={"message":"Al-Ilm: update "+plan["path"],"content":base64.b64encode(plan["revised"].encode()).decode(),"sha":plan["blob"],"branch":branch})
            commit=out.get("commit",{}).get("sha","")
            if not SHA.fullmatch(commit):
                raise ValueError("GitHub did not confirm a commit.")
        except ValueError:
            raise ValueError("Review branch may exist, but the commit was not confirmed. Check GitHub: "+branch) from None
        try:
            pr=call(root+"/pulls",token=token,method="POST",payload={"title":"Al-Ilm: update "+plan["path"],"head":branch,"base":plan["branch"],"draft":True,"body":"User-approved source change. Review and run behavioral tests before merging."})
            number=pr.get("number")
            if type(number) is not int or number<1:
                raise ValueError("Pull request not confirmed.")
            return {"published":True,"commit":commit,"branch":branch,"url":"https://github.com/"+plan["repo"]+"/pull/"+str(number)}
        except ValueError as exc:
            return {"published":True,"commit":commit,"branch":branch,"url":"https://github.com/"+plan["repo"]+"/compare/"+quote(plan["branch"],safe="")+"..."+quote(branch,safe="/"),"warning":"Commit confirmed; draft pull request not confirmed. "+str(exc)+" Open the comparison on GitHub to review and create a pull request."}
    raise ValueError("Unsupported connection action.")


def repository_choices(token,call=github_request):
    """Only list repos actually granted to this GitHub App user, never public search results."""
    choices={}
    limited=False
    remaining_requests=6
    for page in range(1,3):
        if remaining_requests<=0:
            limited=True
            break
        remaining_requests-=1
        out=call("/user/installations?per_page=100&page="+str(page),token=token)
        installs=out.get("installations",[])
        if not isinstance(installs,list):
            raise ValueError("GitHub returned an invalid installation list.")
        for installation in installs[:20]:
            iid=installation.get("id")
            permissions=installation.get("permissions",{})
            if type(iid) is not int or iid<1 or installation.get("suspended_at") or permissions.get("contents")!="write" or permissions.get("pull_requests")!="write":
                continue
            for rp in range(1,4):
                if remaining_requests<=0:
                    limited=True
                    break
                remaining_requests-=1
                data=call("/user/installations/"+str(iid)+"/repositories?per_page=100&page="+str(rp),token=token)
                repos=data.get("repositories",[])
                if not isinstance(repos,list):
                    raise ValueError("GitHub returned an invalid repository list.")
                for item in repos:
                    name=item.get("full_name")
                    try:
                        repository_name(name)
                    except ValueError:
                        continue
                    if item.get("private") or item.get("archived") or item.get("disabled") or not item.get("permissions",{}).get("push"):
                        continue
                    choices[name.lower()]={"name":name,"installation":iid}
                if len(repos)<100:
                    break
                if rp==3:
                    limited=True
            if len(choices)>=300:
                limited=True
                break
        if len(installs)>20:
            limited=True
        if len(installs)<100 or limited:
            break
        if page==2:
            limited=True
    return {"repositories":sorted(choices.values(),key=lambda v:v["name"].lower())[:300],"limited":limited or len(choices)>300}


def complete_connection(session,out,call,now):
    token=out.get("access_token","")
    # Accept GitHub App user tokens, not broad OAuth App tokens or personal access tokens.
    if not isinstance(token,str) or not token.startswith("ghu_"):
        session.pop(STATE,None)
        raise ValueError("Authorization failed or expired. Use a GitHub App, not an OAuth App.")
    user=call("/user",token=token)
    login=user.get("login","")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}",login):
        session.pop(STATE,None)
        raise ValueError("GitHub account could not be verified.")
    session[STATE]={"token":token,"login":login,"expires":now()+max(1,min(28800,int(out.get("expires_in",28800))))}
    return {"connected":True,"login":login,"repo":""}


def accept_web_callback(state,code=None,denied=False,now=time.time):
    """One-time callback handoff; no token exchange in the callback session."""
    if not isinstance(state,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",state):
        return False
    if not denied and (not isinstance(code,str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,200}",code)):
        return False
    with _LOCK:
        entry=_PENDING.get(state)
        if not entry or entry["expires"]<=now() or entry.get("code") or entry.get("denied"):
            return False
        if denied:
            entry["denied"]=True
        else:
            entry["code"]=code
    return True
