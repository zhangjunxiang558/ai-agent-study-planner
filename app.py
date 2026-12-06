from __future__ import annotations
import json
import os
from pathlib import Path
import sys
from zoneinfo import ZoneInfo
from datetime import datetime

sys.path.insert(0,str(Path(__file__).parent/'src'))
import streamlit as st
from study_agent.agent import StudyAgent, Tools, Trace
from study_agent.demo import demo_project
from study_agent.domain import DomainError
from study_agent.providers import LLMProvider, RuleProvider, OpenModelProvider
from study_agent.storage import Store

st.set_page_config(page_title='考研讀書 Agent',page_icon='📚',layout='wide')
st.markdown('''<style>
.block-container{padding-top:2.1rem;max-width:1180px}
h1{letter-spacing:-.04em}div[data-testid="stMetric"]{background:#f5f7fa;padding:18px;border-radius:12px}
button[kind="primary"]{border-radius:8px}main{background:#fff}
</style>''',unsafe_allow_html=True)
st.caption('AI AGENT 課程專案')
st.title('每天知道下一步讀什麼')
st.write('依照你的時間與進度安排任務。完成一項，就記下一項成長。')
db=os.getenv('DB_PATH',str(Path(__file__).parent/'data/study.sqlite3'))
store=Store(db)
try:state=store.get_state()
except DomainError:
    state=store.replace_project(demo_project(datetime.now(ZoneInfo('Asia/Taipei')).date()))

with st.sidebar:
    st.header('安排方式')
    label=st.selectbox('Agent 版本',['作業三：檢查後自動修正','作業二：基礎排程'],key='version')
    version='enhanced' if label.startswith('作業三') else 'baseline'
    source=st.selectbox('候選計畫來源',['開源模型 Qwen3-0.6B','規則排程（除錯）','其他 LLM 服務'],key='provider')
    st.caption('作業預設使用已下載的 Qwen3 模型，不需付費 API 金鑰。')
    st.divider()
    with st.expander('編輯科目與可用時間'):
        project={k:state[k] for k in ('name','start_date','capacities','tasks','completed')}
        text=st.text_area('專案 JSON',json.dumps(project,ensure_ascii=False,indent=2),height=330,key=f"project_json_{state['revision']}")
        if st.button('更新專案資料',key='update_project'):
            try:
                store.replace_project(json.loads(text),state['revision'])
                st.session_state.pop('draft',None)
                st.rerun()
            except (ValueError,DomainError) as exc:st.error(str(exc))
    st.download_button('下載專案資料',json.dumps(project,ensure_ascii=False,indent=2),'study-project.json','application/json')

metrics=state['progress']
c1,c2,c3=st.columns(3)
c1.metric('已完成單元',f"{metrics['completed']} / {metrics['total']}")
c2.metric('完成率',f"{metrics['unit_percent']}%")
c3.metric('剩餘估計時間',f"{metrics['remaining_minutes']} 分鐘")
st.progress(metrics['unit_percent']/100)
plan_tab,progress_tab,trace_tab=st.tabs(['讀書計畫','完成進度','執行紀錄'])

def display_items(items):
    tasks={t['id']:t for t in state['tasks']}
    rows=[{'日期':x['date'],'科目':tasks[x['task_id']]['subject'],'任務':tasks[x['task_id']]['title'],
           '估計分鐘':tasks[x['task_id']]['minutes'],'狀態':'完成' if x['task_id'] in state['completed'] else '待完成'} for x in items]
    if rows:st.dataframe(rows,hide_index=True,width='stretch')
    else:st.info('所有單元已完成。')

with plan_tab:
    st.subheader('安排剩餘任務')
    st.caption('依資料中的開始日與各單元期限排程；已完成的單元會保留紀錄。')
    if st.button('生成讀書計畫',type='primary',key='generate'):
        provider=OpenModelProvider() if source.startswith('開源模型') else (LLMProvider() if source=='其他 LLM 服務' else RuleProvider())
        with st.spinner('讀取進度並檢查安排…'):
            result=StudyAgent(store,version=version,provider=provider).run()
        st.session_state['last_result']=result
        st.session_state['draft']=result if result['status']=='draft' else None
    result=st.session_state.get('last_result')
    draft=st.session_state.get('draft')
    if result:
        if result['status']=='draft':st.success(result['message'])
        elif result['status']=='infeasible':st.warning(result['message'])
        else:st.error(result['message'])
    if draft:
        display_items(draft['items'])
        if draft['revision']!=state['revision']:
            st.warning('進度已更新，請重新生成計畫。')
        if st.button('採用這份計畫',key='adopt',disabled=draft['revision']!=state['revision']):
            trace=Trace('adoption','user')
            trace.add('UserInput',text='採用候選計畫')
            try:
                Tools(store,trace).call('save_plan',items=draft['items'],expected_revision=draft['revision'],accepted=True)
                trace.add('Final',status='saved')
                store.save_trace(trace.data)
                st.session_state['draft']=None
                st.session_state['last_result']=None
                st.session_state['notice']='計畫已保存。'
                st.rerun()
            except DomainError as exc:st.error(str(exc))
    if 'notice' in st.session_state:st.success(st.session_state.pop('notice'))
    active=store.get_active_plan()
    if active:
        st.subheader('目前採用的計畫')
        display_items(active['items'])

with progress_tab:
    st.subheader('做完一項，勾選一項')
    st.caption('勾選會保存；修改後可回到讀書計畫重新安排剩餘任務。')
    for task in state['tasks']:
        checked=task['id'] in state['completed']
        value=st.checkbox(f"{task['subject']}　{task['title']}（{task['minutes']} 分鐘）",value=checked,key='done_'+task['id'])
        if value!=checked:
            trace=Trace('progress','user');trace.add('UserInput',task_id=task['id'],completed=value)
            try:
                Tools(store,trace).call('update_progress',task_id=task['id'],completed=value,expected_revision=state['revision'])
                trace.add('Final',status='updated');store.save_trace(trace.data)
                st.rerun()
            except DomainError as exc:st.error(str(exc))
    st.caption(f"按估計分鐘加權的完成率：{metrics['minute_percent']}%。完成率表示任務紀錄，不代表考試分數。")

with trace_tab:
    st.subheader('這次如何完成安排')
    traces=store.latest_traces()
    if not traces:st.info('生成計畫後，這裡會顯示決策摘要與工具結果。')
    for i,trace in enumerate(traces):
        with st.expander(f"{trace.get('version','')} / {trace.get('status','操作')} / {trace['run_id'][:8]}",expanded=i==0):
            st.json(trace,expanded=False)
            st.download_button('下載完整追蹤',json.dumps(trace,ensure_ascii=False,indent=2),f"trace-{trace['run_id'][:8]}.json",key='trace_'+trace['run_id'])
