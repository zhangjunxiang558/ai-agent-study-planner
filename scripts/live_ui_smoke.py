"""Actual default-model UI flow, distinct from offline AppTest unit tests."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]

def run(output,base_url):
    receipt={'tested_at_utc':datetime.now(timezone.utc).isoformat(),'provider':'open-model','status':'failed'}
    try:
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{
                'DB_PATH':str(Path(temp)/'ui.sqlite3'),'LLM_BASE_URL':base_url}):
            app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=60).run()
            assert not app.exception
            assert app.selectbox(key='provider').value=='開源模型 Qwen3-0.6B'
            app.button(key='generate').click().run()
            assert not app.exception and app.success
            result=app.session_state['last_result']
            assert result['provider']=='open-model' and result['trace']['llm_calls']==1
            assert any(e['type']=='ModelObservation' for e in result['trace']['events'])
            app.button(key='adopt').click().run()
            assert not app.exception
            app.checkbox(key='done_os-1').check().run()
            assert not app.exception and app.metric[0].value=='1 / 7'
            restarted=AppTest.from_file(str(ROOT/'app.py'),default_timeout=60).run()
            assert not restarted.exception and restarted.metric[0].value=='1 / 7'
            receipt.update(status='passed',generation_status=result['status'],llm_calls=1,
                           adopted=True,progress_after_restart='1 / 7',trace=result['trace'])
    except Exception as exc:
        receipt['error']=str(exc)
        raise
    finally:
        Path(output).write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Live open-model UI smoke: passed',flush=True)
    return receipt

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'results/live_ui_smoke.json'))
    p.add_argument('--base-url',default='http://study-agent-model:8080/v1');args=p.parse_args()
    run(args.output,args.base_url)
