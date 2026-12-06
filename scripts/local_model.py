"""Manage the pinned local llama.cpp server for real inference experiments."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import time
import httpx

ROOT=Path(__file__).resolve().parents[1]

@contextmanager
def local_server(server,model,output,port=8080,threads=8):
    manifest=json.loads((ROOT/'models/model_manifest.json').read_text(encoding='utf-8'))
    model=Path(model).resolve();server=Path(server).resolve()
    with model.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
    if model.stat().st_size!=manifest['size_bytes'] or digest!=manifest['sha256']:
        raise ValueError('Model size / SHA-256 does not match the pinned manifest.')
    version=subprocess.check_output([str(server),'--version'],text=True,stderr=subprocess.STDOUT).strip()
    if '12977' not in version or '1579b0254' not in version:
        raise ValueError('Use the pinned llama.cpp b12977 runtime.')
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    command=[str(server),'-m',str(model),'--host','127.0.0.1','--port',str(port),
             '-t',str(threads),'-c','4096','--parallel','1','--jinja',
             '--chat-template-kwargs','{"enable_thinking":false}','--alias',manifest['server_alias']]
    receipt={'status':'starting','model_sha256':digest,'model_size_bytes':model.stat().st_size,
             'runtime_version_output':version,'command':command,'threads':threads,'context_size':4096}
    process=None
    with (output/'llama_server.log').open('w',encoding='utf-8') as log:
        try:
            process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
            with httpx.Client(trust_env=False) as client:
                for _ in range(240):
                    if process.poll() is not None:raise RuntimeError('Model server exited; see llama_server.log.')
                    try:
                        response=client.get(f'http://127.0.0.1:{port}/health',timeout=1)
                        if response.status_code==200:
                            receipt.update(status='ready',health=response.json(),models=client.get(
                                f'http://127.0.0.1:{port}/v1/models',timeout=5).json())
                            break
                    except httpx.HTTPError:pass
                    time.sleep(.5)
                else:raise RuntimeError('Model server did not become ready within 120 seconds.')
            (output/'model_runtime.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
            yield f'http://127.0.0.1:{port}/v1'
        except Exception as exc:
            receipt.update(status='failed',error=str(exc))
            (output/'model_runtime.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
            raise
        finally:
            if process is not None:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()
