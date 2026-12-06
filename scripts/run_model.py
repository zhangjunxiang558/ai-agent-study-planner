"""Start the verified native Linux model server until Ctrl+C (developer use)."""
import argparse
import time
from pathlib import Path
from download_model import download as download_model
from download_runtime import download as download_runtime
from local_model import local_server

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model-path');p.add_argument('--server-path')
    p.add_argument('--port',type=int,default=8080);args=p.parse_args()
    model=Path(args.model_path) if args.model_path else download_model()[0]
    server=Path(args.server_path) if args.server_path else download_runtime()
    try:
        with local_server(server,model,ROOT/'results/local_runtime',args.port) as url:
            print('Open model ready: '+url,flush=True)
            while True:time.sleep(1)
    except KeyboardInterrupt:pass
