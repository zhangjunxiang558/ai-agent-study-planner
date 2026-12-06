"""Reproducible command-line entry points used by demos, tests and Podman."""
import argparse
import json
from pathlib import Path
from .agent import StudyAgent
from .demo import demo_project
from .providers import LLMProvider, RuleProvider, OpenModelProvider
from .storage import Store


def main():
    p=argparse.ArgumentParser(description='考研讀書規劃 Agent')
    p.add_argument('--db',default='data/study.sqlite3')
    sub=p.add_subparsers(dest='command',required=True)
    seed=sub.add_parser('seed');seed.add_argument('--file');seed.add_argument('--replace',action='store_true')
    run=sub.add_parser('plan');run.add_argument('--version',choices=['baseline','enhanced'],default='enhanced')
    run.add_argument('--provider',choices=['open-model','rule','llm'],default='open-model');run.add_argument('--output')
    run.add_argument('--save',action='store_true',help='採用通過檢查的計畫')
    sub.add_parser('state')
    done=sub.add_parser('complete');done.add_argument('task_id');done.add_argument('--undo',action='store_true')
    args=p.parse_args();store=Store(args.db)
    if args.command=='seed':
        try:state=store.get_state()
        except ValueError:state=None
        if state and not args.replace:p.error('已有資料；若要取代，明確使用 --replace。')
        raw=json.loads(Path(args.file).read_text(encoding='utf-8')) if args.file else demo_project()
        result=store.replace_project(raw,expected_revision=state['revision'] if state else None)
    elif args.command=='state':result=store.get_state()
    elif args.command=='complete':
        result=store.update_progress(args.task_id,not args.undo,store.get_state()['revision'])
    else:
        provider={'open-model':OpenModelProvider,'llm':LLMProvider,'rule':RuleProvider}[args.provider]()
        result=StudyAgent(store,version=args.version,provider=provider).run()
        if args.save and result['status']=='draft':
            result['saved']=store.save_plan(result['items'],result['revision'])
        if args.output:
            target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
