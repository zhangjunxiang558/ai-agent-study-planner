"""Real Podman verification, including local open-model inference and persistence."""
from datetime import datetime,timezone
import argparse,json
from pathlib import Path
import shutil,subprocess,sys,time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]

def verify(output,executable='podman',offline=False):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    receipt={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'status':'not_verified',
             'scope':'offline infrastructure only' if offline else 'Podman app + open model + persistence','steps':[]}
    exe=shutil.which(executable) if not Path(executable).is_absolute() else executable
    log=[];suffix=uuid4().hex[:10];volume='study-agent-verify-'+suffix
    network='study-agent-verify-net-'+suffix;model='study-agent-verify-model-'+suffix
    created=False;network_created=False;model_started=False
    def call(label,args,parse=False,timeout=600):
        print('Checking '+label,flush=True)
        proc=subprocess.run([exe]+args,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        log.extend([f'## {label}\n',proc.stdout,proc.stderr])
        receipt['steps'].append({'name':label,'returncode':proc.returncode})
        if proc.returncode:raise RuntimeError(label+' failed')
        return json.loads(proc.stdout) if parse else proc.stdout
    try:
        if not exe:raise RuntimeError('Podman is not installed on this host')
        call('podman_info',['info','--format','json'],parse=True,timeout=30)
        call('build_app',['build','-t','study-agent:verify','.'])
        call('unit_and_ui_tests',['run','--rm','study-agent:verify','python','-m','unittest','discover','-s','tests','-v'])
        call('volume_create',['volume','create',volume]);created=True
        base=['run','--rm','-v',volume+':/app/data','study-agent:verify','python','-m','study_agent.cli']
        call('seed',base+['seed'],parse=True)
        saved=call('offline_persistence_plan',base+['plan','--provider','rule','--save'],parse=True)
        assert saved['status']=='draft' and 'saved' in saved
        changed=call('complete',base+['complete','os-1'],parse=True)
        readback=call('new_container_readback',base+['state'],parse=True)
        assert readback['completed']==changed['completed'] and 'os-1' in readback['completed']
        assert readback['active_plan_id']==saved['saved']['plan_id']
        receipt['persistence_verified']=True
        if not offline:
            from download_model import download
            _,receipt['download']=download()
            call('build_model',['build','-f','Containerfile.model','-t','study-agent-model:verify','.'])
            call('network_create',['network','create',network]);network_created=True
            call('start_model',['run','--rm','-d','--name',model,'--network',network,'--network-alias','study-agent-model',
                               '-v',str(ROOT/'models')+':/models:ro,Z','study-agent-model:verify']);model_started=True
            ready=False
            for _ in range(120):
                probe=subprocess.run([exe,'exec',model,'python','-c',
                    "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=2)"],capture_output=True)
                if probe.returncode==0:ready=True;break
                time.sleep(1)
            if not ready:raise RuntimeError('Model health check failed')
            receipt['model_health_passed']=True
            common=['run','--rm','--network',network,'-e','LLM_BASE_URL=http://study-agent-model:8080/v1',
                    '-v',str(output)+':/app/results:Z','study-agent:verify','python']
            call('live_model_benchmark',common+['scripts/evaluate.py','--provider','open-model',
                 '--base-url','http://study-agent-model:8080/v1','--output','/app/results/model','--repeat','3'],timeout=3600)
            summary=json.loads((output/'model/evaluation_summary.json').read_text())
            assert all(v['model_responses']==48 for v in summary['versions'].values())
            call('live_model_ui',common+['scripts/live_ui_smoke.py','--output','/app/results/live_ui_smoke.json'],timeout=180)
            receipt['live_model_verified']=True
        receipt['status']='passed_offline_only' if offline else 'passed'
    except Exception as exc:
        receipt['status']='failed';receipt['error']=str(exc)
        print('Podman verification failed:',exc,file=sys.stderr)
    finally:
        if model_started:
            try:
                call('model_logs',['logs',model],timeout=30)
                call('stop_model',['stop',model],timeout=30)
            except Exception:receipt['cleanup_model_warning']=model
        if network_created:
            try:call('remove_test_network',['network','rm',network],timeout=30)
            except Exception:receipt['cleanup_network_warning']=network
        if created:
            try:call('remove_test_volume',['volume','rm',volume],timeout=30)
            except Exception:receipt['cleanup_volume_warning']=volume
        (output/'podman_verification.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
        (output/'podman_verification.log').write_text(''.join(log),encoding='utf-8')
    print(json.dumps(receipt,ensure_ascii=False,indent=2))
    return receipt['status'] in ('passed','passed_offline_only')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'results/podman'))
    p.add_argument('--podman',default='podman');p.add_argument('--offline',action='store_true')
    args=p.parse_args();sys.exit(0 if verify(args.output,args.podman,args.offline) else 1)
