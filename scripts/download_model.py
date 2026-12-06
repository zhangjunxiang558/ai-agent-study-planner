"""Download the pinned official open model and verify its size and SHA-256."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]


def download(directory=None):
    manifest=json.loads((ROOT/'models/model_manifest.json').read_text(encoding='utf-8'))
    directory=Path(directory) if directory else ROOT/'models'
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/manifest['filename']
    fetched=False
    if not path.exists():
        partial=directory/(manifest['filename']+'.part')
        with urllib.request.urlopen(manifest['download_url'],timeout=60) as response,partial.open('wb') as target:
            received=0
            while chunk:=response.read(4*1024*1024):
                target.write(chunk);received+=len(chunk)
                if received%(100*1024*1024)<4*1024*1024:
                    print(f'Downloaded {received/1024/1024:.0f} MiB',flush=True)
        with partial.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
        if partial.stat().st_size!=manifest['size_bytes'] or digest!=manifest['sha256']:
            raise ValueError('Downloaded weights failed size/SHA-256 verification; partial file retained for inspection.')
        partial.replace(path);fetched=True
    with path.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
    if path.stat().st_size!=manifest['size_bytes'] or digest!=manifest['sha256']:
        raise ValueError('Existing model file does not match the pinned official model. Refusing to use it.')
    license_directory=ROOT/'models/licenses';license_directory.mkdir(exist_ok=True)
    base=f"https://huggingface.co/{manifest['repository']}/resolve/{manifest['revision']}/"
    for source_name,target_name in [('LICENSE','Qwen3_LICENSE.txt'),('README.md','Qwen3_MODEL_CARD.md')]:
        target=license_directory/target_name
        if not target.exists():
            with urllib.request.urlopen(base+source_name,timeout=30) as response:target.write_bytes(response.read())
    receipt={'downloaded_at_utc':datetime.now(timezone.utc).isoformat(),'repository':manifest['repository'],
             'revision':manifest['revision'],'filename':manifest['filename'],'size_bytes':path.stat().st_size,
             'sha256':digest,'verified':True,'downloaded_this_run':fetched,'license':manifest['license'],
             'download_url':manifest['download_url']}
    (directory/'download_receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt,indent=2),flush=True)
    return path,receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--directory');args=parser.parse_args()
    download(args.directory)
