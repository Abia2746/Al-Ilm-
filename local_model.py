"""Optional local GGUF execution and constrained output schemas."""
import json
import os
from pathlib import Path
import subprocess
import threading

slots=threading.BoundedSemaphore(1)
STR={'type':'string'}


def record(**fields):
    return {'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}


def array(item):
    return {'type':'array','items':item,'minItems':1,'maxItems':8}


FINDINGS=record(findings=array(record(claim=STR,source={'type':'integer'},quote=STR)))
APP=record(title=STR,sections=array(record(kind={'enum':['checklist','recall','notes']},title=STR,items=array(record(label=STR,detail=STR)))))
REPLACEMENT=record(replacement=STR)
CARDS=record(blocks=array(record(type={'const':'recall'},question=STR,answer=STR)))


def configured():
    values=os.getenv('ALILM_GGUF','').split(os.pathsep)
    files=[Path(v) for v in values if v]
    if any(not f.is_file() for f in files):raise ValueError('Configured GGUF file is unavailable.')
    return sorted(files,key=lambda f:f.stat().st_size)


def run(messages,mode,schema=None,name=None):
    files=configured()
    if not files:raise ValueError('No configured GGUF models.')
    level=['Instant','Medium','High','Extra High'].index(mode)
    file=files[round(level*(len(files)-1)/3)]
    if name:
        file=next((f for f in files if f.name==name),file)
    if not slots.acquire(timeout=5):raise ValueError('Local model is busy. Try again after the current response.')
    try:
        proc=subprocess.run(['node',str(Path(__file__).with_name('gguf.mjs'))],input=json.dumps({
            'messages':messages,'mode':mode,'modelPath':str(file.resolve()),'schema':schema}),
            text=True,capture_output=True,timeout=240,check=True)
        return json.loads(proc.stdout)
    finally:slots.release()
