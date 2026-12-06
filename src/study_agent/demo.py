from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def demo_project(start=None):
    start = start or datetime.now(ZoneInfo('Asia/Taipei')).date()
    days = [(start+timedelta(days=i)).isoformat() for i in range(7)]
    return {'name':'考研讀書規劃示範','start_date':days[0],
            'capacities':{d:(0 if i==3 else 120) for i,d in enumerate(days)},
            'tasks':[
                {'id':'os-1','subject':'作業系統','title':'Process 與 Thread 複習','minutes':60,'deadline':days[2]},
                {'id':'algo-2','subject':'演算法','title':'遞迴式練習','minutes':90,'deadline':days[3],'prerequisites':['algo-1']},
                {'id':'la-1','subject':'線性代數','title':'最小平方計算題','minutes':90,'deadline':days[4]},
                {'id':'algo-1','subject':'演算法','title':'遞迴式觀念複習','minutes':60,'deadline':days[2]},
                {'id':'ds-1','subject':'資料結構','title':'Stack 與 Queue 手寫','minutes':60,'deadline':days[5]},
                {'id':'co-1','subject':'計算機組織','title':'MIPS 資料流複習','minutes':90,'deadline':days[6]},
                {'id':'os-2','subject':'作業系統','title':'Scheduling 練習','minutes':60,'deadline':days[6],'prerequisites':['os-1']}
            ],'completed':[]}
