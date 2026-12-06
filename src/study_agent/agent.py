"""Goal-based controller with visible decisions, real tools and bounded repair."""
from __future__ import annotations

from datetime import datetime, timezone
import time
from uuid import uuid4

from .domain import DomainError, validate_plan
from .planning import constraint_search
from .providers import OpenModelProvider


class Trace:
    def __init__(self, version, provider, *, max_tools=6, timeout_seconds=120):
        self.started = time.monotonic()
        self.max_tools = max_tools
        self.timeout_seconds = timeout_seconds
        self.data = {'run_id':uuid4().hex,'version':version,'provider':provider,'events':[],
                     'tool_calls':0,'llm_calls':0,'created_at':datetime.now(timezone.utc).isoformat()}

    def add(self, kind, **payload):
        self.data['events'].append({'type':kind,'elapsed_ms':round((time.monotonic()-self.started)*1000,3),**payload})

    def check(self):
        if time.monotonic()-self.started >= self.timeout_seconds:
            raise DomainError('RUN_TIMEOUT','流程已達時間上限；原計畫未變動。')


class Tools:
    names = ('get_study_state','validate_plan','repair_plan','save_plan','update_progress')

    def __init__(self, store, trace):
        self.store, self.trace = store, trace

    def call(self, name, **args):
        self.trace.check()
        if name not in self.names:
            raise DomainError('UNKNOWN_TOOL','不允許的工具。')
        if self.trace.data['tool_calls'] >= self.trace.max_tools:
            raise DomainError('TOOL_LIMIT','工具呼叫達到上限，流程停止。')
        self.trace.data['tool_calls'] += 1
        self.trace.add('ToolCall',tool=name,arguments=args)
        try:
            if name == 'get_study_state':
                result = self.store.get_state()
            elif name == 'validate_plan':
                state = self.store.get_state()
                self.store._check_revision(state,args['expected_revision'])
                result = validate_plan(state,args['items'])
            elif name == 'repair_plan':
                state = self.store.get_state()
                self.store._check_revision(state,args['expected_revision'])
                result = constraint_search(state,max_nodes=min(args.get('max_nodes',20000),20000),
                                           timeout_seconds=min(2,max(.001,self.trace.timeout_seconds-(time.monotonic()-self.trace.started))))
            elif name == 'save_plan':
                if args.get('accepted') is not True:
                    raise DomainError('ADOPTION_REQUIRED','請先採用這份候選計畫。')
                result = self.store.save_plan(args['items'],args['expected_revision'])
            else:
                result = self.store.update_progress(args['task_id'],args['completed'],args['expected_revision'])
        except DomainError as exc:
            self.trace.add('Observation',tool=name,ok=False,error={'code':exc.code,'message':str(exc)})
            raise
        self.trace.add('Observation',tool=name,ok=True,result=result)
        return result


class StudyAgent:
    def __init__(self, store, *, version='enhanced', provider=None, max_tools=6, search_nodes=20000, timeout_seconds=120):
        if version not in ('baseline','enhanced'):
            raise ValueError('version must be baseline or enhanced')
        if not 1 <= max_tools <= 6 or not 1 <= search_nodes <= 20000 or not 0 < timeout_seconds <= 120:
            raise ValueError('invalid execution bounds')
        self.store, self.version, self.provider = store, version, provider or OpenModelProvider()
        self.max_tools, self.search_nodes, self.timeout_seconds = max_tools, search_nodes, timeout_seconds

    def run(self, instruction='請安排剩餘讀書單元，符合所有限制。'):
        trace = Trace(self.version,self.provider.name,max_tools=self.max_tools,timeout_seconds=self.timeout_seconds)
        tools = Tools(self.store,trace)
        trace.add('UserInput',text=str(instruction)[:2000])
        result = {'status':'failed','items':[],'revision':None,'provider':self.provider.name,'version':self.version}
        try:
            trace.add('Decision',summary='先讀取最新科目、時間容量與完成紀錄。')
            state = tools.call('get_study_state')
            result['revision'] = state['revision']
            trace.add('Decision',summary='依目前輸入產生候選計畫，再用工具檢查。')
            trace.check()
            if self.provider.is_llm:
                trace.data['llm_calls'] += 1
            try:
                items = self.provider.propose(state,instruction)
            except DomainError as exc:
                # A service/configuration error is not a successful local-model run.
                if getattr(self.provider,'last_exchange',None):
                    trace.add('ModelObservation',**self.provider.last_exchange)
                trace.add('ProviderError',code=exc.code,message=str(exc))
                raise
            if getattr(self.provider,'last_exchange',None):
                trace.add('ModelObservation',**self.provider.last_exchange)
            if getattr(self.provider,'metadata',None):
                trace.data['model_manifest']=self.provider.metadata
            trace.check()
            check = tools.call('validate_plan',items=items,expected_revision=state['revision'])
            if check['valid']:
                result.update(status='draft',items=items,message='候選計畫已通過檢查，採用後才會保存。',validation=check)
            elif self.version == 'baseline':
                result.update(status='failed',message='初次排程未通過檢查；作業二版本停止並保留舊計畫。',validation=check)
            else:
                trace.add('Decision',summary='候選計畫違反限制，啟用期限與先修關係感知的搜尋工具。',
                          feedback=check['errors'])
                repair = tools.call('repair_plan',expected_revision=state['revision'],max_nodes=self.search_nodes)
                result['search_nodes'] = repair['nodes']
                if repair['status'] == 'solved':
                    final_check = tools.call('validate_plan',items=repair['items'],expected_revision=state['revision'])
                    if not final_check['valid']:
                        raise DomainError('REPAIR_INVALID','修正結果仍未通過檢查；停止保存。')
                    result.update(status='draft',items=repair['items'],message=repair['reason'],validation=final_check)
                else:
                    result.update(status=repair['status'],message=repair['reason'],validation=check)
                    if 'gap_minutes' in repair:
                        result['gap_minutes'] = repair['gap_minutes']
        except DomainError as exc:
            result.update(status='limit_reached' if exc.code in ('RUN_TIMEOUT','TOOL_LIMIT') else 'failed',
                          message=str(exc),error_code=exc.code)
        except Exception:
            # Technical exception details belong in local diagnostics, never in prompts or output.
            result.update(status='failed',message='執行發生錯誤，原計畫未變動。',error_code='INTERNAL_ERROR')
        trace.add('Decision',summary=('驗證已通過，交付候選計畫並等待採用。' if result['status']=='draft'
                  else '依工具觀察停止本次流程，保留原計畫。'),status=result['status'])
        trace.add('Final',status=result['status'],message=result.get('message',''))
        trace.data['duration_ms'] = round((time.monotonic()-trace.started)*1000,3)
        trace.data['status'] = result['status']
        result['trace'] = trace.data
        try:
            self.store.save_trace(trace.data)
        except Exception:
            result['trace_storage_warning'] = '本次追蹤無法寫入資料庫；仍可下載回應中的紀錄。'
        return result
