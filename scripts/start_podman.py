"""Run the app and the pinned open model on a private Podman network (x86_64)."""
from pathlib import Path
import subprocess
import time
from uuid import uuid4
from download_model import download

ROOT=Path(__file__).resolve().parents[1]

def run(*args,**kwargs):
    return subprocess.run(['podman',*args],cwd=ROOT,check=True,**kwargs)

def wait_ready(name):
    code="import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=2)"
    for _ in range(120):
        proc=subprocess.run(['podman','exec',name,'python','-c',code],capture_output=True)
        if proc.returncode==0:return
        time.sleep(1)
    raise RuntimeError('Model health check failed. Inspect: podman logs '+name)

def main():
    run('info',stdout=subprocess.DEVNULL)
    download()
    run('build','-t','study-agent:local','.')
    run('build','-f','Containerfile.model','-t','study-agent-model:local','.')
    run('volume','create','study-agent-data',stdout=subprocess.DEVNULL)
    suffix=uuid4().hex[:8];network='study-agent-net-'+suffix;model='study-agent-model-'+suffix
    network_created=False;model_started=False
    try:
        run('network','create',network,stdout=subprocess.DEVNULL);network_created=True
        run('run','--rm','-d','--name',model,'--network',network,'--network-alias','study-agent-model',
            '-v',str((ROOT/'models').resolve())+':/models:ro,Z','study-agent-model:local')
        model_started=True;wait_ready(model)
        print('Open http://localhost:8501 . Press Ctrl+C to stop. Your saved progress is retained.',flush=True)
        run('run','--rm','--name','study-agent','--network',network,'-p','127.0.0.1:8501:8501',
            '-v','study-agent-data:/app/data','-e','LLM_BASE_URL=http://study-agent-model:8080/v1','study-agent:local')
    finally:
        if model_started:subprocess.run(['podman','stop',model],check=False,stdout=subprocess.DEVNULL)
        if network_created:subprocess.run(['podman','network','rm',network],check=False,stdout=subprocess.DEVNULL)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
