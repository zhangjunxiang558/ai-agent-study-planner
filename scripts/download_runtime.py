"""Download the pinned official Linux x86_64 llama.cpp release; no build required."""
import hashlib
import json
from pathlib import Path
import platform
import tarfile
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
URL='https://github.com/ggml-org/llama.cpp/releases/download/b12977/llama-b12977-bin-ubuntu-x64.tar.gz'
SHA256='59087e9af2e630a53bc41949c297b69a34d8c2b5aa6b60e1aa1fe11804d0a76b'

def download():
    if platform.system()!='Linux' or platform.machine() not in ('x86_64','AMD64'):
        raise RuntimeError('Native helper supports Linux x86_64. On Windows use start.bat / Podman.')
    directory=ROOT/'runtime';directory.mkdir(exist_ok=True)
    archive=directory/'llama-b12977-bin-ubuntu-x64.tar.gz'
    if not archive.exists():
        part=archive.with_suffix('.part')
        with urllib.request.urlopen(URL,timeout=60) as source,part.open('wb') as target:
            while chunk:=source.read(4*1024*1024):target.write(chunk)
        part.replace(archive)
    with archive.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
    if digest!=SHA256:raise ValueError('Runtime archive SHA-256 mismatch. Refusing to execute it.')
    with tarfile.open(archive) as source:source.extractall(directory,filter='data')
    binary=directory/'llama-b12977/llama-server'
    if not binary.is_file():raise RuntimeError('llama-server not found in verified archive')
    (directory/'runtime_download.json').write_text(json.dumps({'url':URL,'sha256':digest,'verified':True},indent=2))
    return binary

if __name__=='__main__':print(download())
