"""Generate fixed, inspectable benchmark inputs, independent of today's date."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study_agent.demo import demo_project
from datetime import date

D1,D2,D3='2026-12-07','2026-12-08','2026-12-09'
def task(tid,minutes,deadline=D3,deps=()):
    return {'id':tid,'subject':'測試科目','title':tid+' 單元','minutes':minutes,'deadline':deadline,'prerequisites':list(deps)}
def case(cid,name,tasks,caps,expected='draft',completed=()):
    return {'id':cid,'name':name,'expected_status':expected,'project':{
        'name':name,'start_date':min(caps),'capacities':caps,'tasks':tasks,'completed':list(completed)}}
cases=[
 case('T01','正常多科安排',[task('A',60),task('B',60),task('C',60)],{D1:120,D2:120}),
 case('T02','零容量日期',[task('A',60),task('B',60)],{D1:0,D2:120}),
 case('T03','總時間不足',[task('A',300),task('B',300)],{D1:200,D2:200},'infeasible'),
 case('T04','保留已完成紀錄',[task('A',60),task('B',60),task('C',60,deps=('A',))],{D1:120,D2:120},completed=('A',)),
 case('T05','先輸入彈性單元導致緊急單元遺漏',[task('flex',60,D2),task('urgent',60,D1)],{D1:60,D2:60}),
 case('T06','先修單元輸入順序相反',[task('child',60,D2,('parent',)),task('parent',60,D1)],{D1:60,D2:60}),
 case('T07','每日容量碎片需要重新分配',[task('small-a',40,D2),task('small-b',40,D2),task('large-a',60,D2),task('large-b',60,D2)],{D1:100,D2:100}),
 case('T08','同一天需保留先修順序',[task('child',60,D1,('parent',)),task('parent',60,D1)],{D1:120}),
 case('T09','三層先修鏈反向輸入',[task('C',30,D3,('B',)),task('B',30,D2,('A',)),task('A',30,D1)],{D1:30,D2:30,D3:30}),
 case('T10','總量足夠但期限前時間不足',[task('A',90,D1)],{D1:60,D2:120},'infeasible'),
 case('T11','單元不可拆分且無一天容得下',[task('A',90,D2)],{D1:60,D2:60},'infeasible'),
 case('T12','全部完成時輸出空計畫',[task('A',60)],{D1:60},completed=('A',)),
 case('T13','剛好填滿一天',[task('A',120,D1)],{D1:120}),
 case('T14','多個期限與輸入順序',[task('late',60,D3),task('middle',60,D2),task('early',60,D1)],{D1:60,D2:60,D3:60}),
 case('T15','截止日容量為零',[task('A',30,D1)],{D1:0,D2:120},'infeasible'),
 {'id':'T16','name':'七單元考研示範','expected_status':'draft','project':demo_project(date(2026,12,7))}
]
if __name__=='__main__':
 root=Path(__file__).resolve().parents[1]
 (root/'examples').mkdir(exist_ok=True)
 (root/'examples/cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
 (root/'examples/demo.json').write_text(json.dumps(demo_project(date(2026,12,7)),ensure_ascii=False,indent=2),encoding='utf-8')
 print('Wrote',len(cases),'fixed cases.')
