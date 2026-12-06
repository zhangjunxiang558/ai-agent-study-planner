from pathlib import Path
import json, math
from PIL import Image,ImageDraw,ImageFont
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'documents';OUT.mkdir(parents=True,exist_ok=True)
EVIDENCE=ROOT/'results/podman/model'
SUMMARY=json.loads((EVIDENCE/'evaluation_summary.json').read_text(encoding='utf-8'))
TESTS=json.loads((ROOT/'results/unit_tests.json').read_text())
CASES=json.loads((ROOT/'examples/cases.json').read_text())
RUNS=[json.loads(x) for x in (EVIDENCE/'evaluation_runs.jsonl').read_text(encoding='utf-8').splitlines()]
STUDENT=json.loads((OUT/'student_info.json').read_text(encoding='utf-8'))
B=SUMMARY['versions']['baseline'];A=SUMMARY['versions']['enhanced']

def text(p,t,bold=False,size=None):
 r=p.add_run(t);r.bold=bold
 if size:r.font.size=Pt(size)
 return r
def para(d,t,size=None):
 p=d.add_paragraph();text(p,t,size=size);return p
def heading(d,t,level=1):return d.add_paragraph(t,'Heading '+str(level))
def table(d,headers,rows,widths,size=10.5,padding=60):
 t=d.add_table(rows=1,cols=len(headers));t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
 borders=OxmlElement('w:tblBorders')
 for name in ('top','left','bottom','right','insideH','insideV'):
  e=OxmlElement('w:'+name);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'5');e.set(qn('w:color'),'D9D9D9');borders.append(e)
 t._tbl.tblPr.append(borders)
 margins=OxmlElement('w:tblCellMar')
 for k,v in [('top',str(padding)),('bottom',str(padding)),('left','90'),('right','90')]:
  el=OxmlElement('w:'+k);el.set(qn('w:w'),v);el.set(qn('w:type'),'dxa');margins.append(el)
 t._tbl.tblPr.append(margins)
 for i,w in enumerate(widths):t.columns[i].width=Cm(w)
 for i,v in enumerate(headers):t.rows[0].cells[i].text=v
 h=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(h)
 for row in rows:
  c=t.add_row().cells
  for i,v in enumerate(row):c[i].text=str(v)
 for ri,row in enumerate(t.rows):
  lock=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(lock)
  for ci,c in enumerate(row.cells):
   c.width=Cm(widths[ci]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'DDE7EE' if ri==0 else ('F7F9FA' if ri%2==0 else 'FFFFFF'));c._tc.get_or_add_tcPr().append(shade)
   for p in c.paragraphs:
    p.paragraph_format.space_before=Pt(1);p.paragraph_format.space_after=Pt(1);p.paragraph_format.line_spacing=Pt(size*1.5)
    if ci==0 and widths[ci]<2.6:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs:r.font.size=Pt(size);r.bold=ri==0
 spacer=d.add_paragraph();spacer.paragraph_format.line_spacing=Pt(3);spacer.paragraph_format.space_after=Pt(2)
 return t

def document(title,subtitle):
 d=Document();s=d.sections[0]
 s.page_width=Cm(21);s.page_height=Cm(29.7)
 s.top_margin=Cm(1.65);s.bottom_margin=Cm(1.65);s.left_margin=Cm(1.9);s.right_margin=Cm(1.9)
 s.footer_distance=Cm(.65)
 for node in list(s._sectPr.findall(qn('w:docGrid'))):s._sectPr.remove(node)
 for name in ('Normal','Title','Subtitle','Heading 1','Heading 2','Caption'):
  style=d.styles[name];style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0);style.font.italic=False
  fonts=style._element.get_or_add_rPr().get_or_add_rFonts()
  for key in list(fonts.attrib):
   if 'theme' in key.lower():del fonts.attrib[key]
  fonts.set(qn('w:eastAsia'),'Noto Serif CJK TC')
  for border in list(style._element.iter(qn('w:pBdr'))):border.getparent().remove(border)
  snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');style._element.get_or_add_pPr().append(snap)
 norm=d.styles['Normal'];norm.font.size=Pt(12);norm.paragraph_format.line_spacing=Pt(18)
 norm.paragraph_format.space_after=Pt(6)
 for name,size in [('Title',18),('Subtitle',12),('Heading 1',14),('Heading 2',12)]:
  style=d.styles[name];style.font.size=Pt(size);style.paragraph_format.line_spacing=Pt(size*1.5)
  style.paragraph_format.space_before=Pt(10 if 'Heading' in name else 0);style.paragraph_format.space_after=Pt(6)
  style.paragraph_format.keep_with_next=True
 d.styles['Caption'].font.size=Pt(9.5)
 foot=s.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
 r=foot.add_run();r.font.size=Pt(9);fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');r._r.addnext(fld)
 d.add_paragraph(title,'Title');d.add_paragraph(subtitle,'Subtitle')
 para(d,f"姓名：{STUDENT['name']}　學號：{STUDENT['student_id']}　班級：{STUDENT['class']}",10)
 para(d,'日期：2026 年 12 月 6 日',10)
 d.core_properties.author='';d.core_properties.title=title
 return d

# Architecture figure, accurate code-native drawing with readable English labels.
im=Image.new('RGB',(1700,650),'white');dr=ImageDraw.Draw(im)
fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',28)
fb=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',30)
def box(rect,lines):
 dr.rounded_rectangle(rect,radius=14,fill='#F1F5F8',outline='#52616C',width=3)
 lines=lines.split('\n');y=(rect[1]+rect[3])/2-19*len(lines)
 for line in lines:dr.text(((rect[0]+rect[2])/2,y),line,font=fn,anchor='mt',fill='black');y+=39
def arrow(points):
 dr.line(points,fill='#42515A',width=4)
 x,y=points[-1];px,py=points[-2];a=math.atan2(y-py,x-px)
 dr.polygon([(x,y),(x-16*math.cos(a-.45),y-16*math.sin(a-.45)),(x-16*math.cos(a+.45),y-16*math.sin(a+.45))],fill='#42515A')
box((25,80,345,240),'User input\nStreamlit UI')
box((465,80,845,240),'Goal-based Agent\nQwen3-0.6B local LLM')
box((980,80,1330,240),'Validation tool\nTime / Date / Order')
box((1440,80,1680,240),'Draft\nAdopt')
box((470,410,845,570),'SQLite memory\nRevision / Progress')
box((970,410,1340,570),'A3 repair tool\nBounded search')
for points in [[(345,160),(465,160)],[(845,160),(980,160)],[(1330,160),(1440,160)],
               [(1560,240),(1560,600),(655,600),(655,570)],[(655,410),(655,240)],
               [(1150,240),(1150,410)],[(1340,490),(1390,490),(1390,290),(1250,290),(1250,240)]]:arrow(points)
dr.text((1150,325),'invalid: enhanced only',font=fn,anchor='mm',fill='black')
figure=OUT/'architecture.png';im.save(figure)


def link(p,label,url):
 from docx.opc.constants import RELATIONSHIP_TYPE as RT
 rel=p.part.relate_to(url,RT.HYPERLINK,is_external=True)
 e=OxmlElement('w:hyperlink');e.set(qn('r:id'),rel)
 r=OxmlElement('w:r');props=OxmlElement('w:rPr');font=OxmlElement('w:rFonts')
 font.set(qn('w:ascii'),'Times New Roman');font.set(qn('w:eastAsia'),'Noto Serif CJK TC');props.append(font)
 r.append(props);t=OxmlElement('w:t');t.text=label;r.append(t);e.append(r);p._p.append(e)

MODEL=SUMMARY['model_manifest']
REPO_URL='https://github.com/zhangjunxiang558/ai-agent-study-planner'
FAILURES=json.loads((EVIDENCE/'a2_failure_cases.json').read_text(encoding='utf-8'))
d=document('考研讀書規劃 Agent 作業二報告','開源模型雛形與實際工具流程')
para(d,'本專案將科目、期限與每天可用時間交給本機開源模型產生候選，再呼叫工具驗證；使用者採用後保存計畫與完成進度。作業二 baseline 與作業三 enhanced 保留在同一套程式，介面與 CLI 均可切換。')
heading(d,'1 問題與實作範圍')
para(d,'系統面向準備多科考試的單一使用者，以日為單位安排不可拆分的讀書單元。同日先修單元須出現在較前位置。輸入由使用者提供，不需要額外知識檢索；單一 Agent 已足以處理此規模，因此不使用 RAG 或 Multi-Agent。')
para(d,'預設模型為 Qwen3-0.6B 官方 Q8_0 GGUF，採 Apache-2.0 授權，可自網路下載。已實際取得 639,446,688 bytes 權重並驗證 SHA-256，再以 llama.cpp b12977 在 CPU 推論。介面、CLI 與 Agent 預設均使用此模型，不需付費 API 金鑰。')
p=para(d,'來源：',10);link(p,'Qwen 官方模型卡', 'https://huggingface.co/Qwen/Qwen3-0.6B-GGUF');text(p,'；');link(p,'固定版本 Apache-2.0 授權',MODEL['license_url'])
heading(d,'2 系統架構')
p=d.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.line_spacing=1
p.add_run().add_picture(str(figure),width=Cm(17.1))
d.add_paragraph('圖 1 本機 LLM、驗證工具、持久化與作業三修正位置','Caption')
para(d,'LLM 產生候選，控制器依狀態與工具觀察選擇交付、修正或停止。本題使用 Planning、State Management 與工具白名單；不需要由 LLM 自由選擇工具的 ReAct。規則引擎僅作除錯，模型連線失敗時不會自動替代。',11)

d.add_page_break();heading(d,'3 Tool 定義與錯誤處理')
table(d,['名稱','目的與輸入','輸出與 Error Handling'],[
 ('get_study_state','無參數；讀取專案與完成紀錄。','tasks、capacities、completed、revision；空狀態回 EMPTY_STATE。'),
 ('validate_plan','items、expected_revision；檢查候選。','valid、errors、每日分鐘；拒絕缺漏、重複、超時、期限、先修與過期版本。'),
 ('save_plan','items、expected_revision、accepted；採用後保存。','plan_id 與新版本；交易內重驗，衝突或不合規時不覆寫。'),
 ('update_progress','task_id、completed、expected_revision；更新進度。','新狀態；拒絕未知 id 與衝突，重複回報不重複累計。'),
 ('repair_plan','作業三新增；expected_revision、max_nodes。','solved / infeasible / limit_reached、items、nodes；上限 20,000 節點與 2 秒。')
],[3.6,6.4,7.2],10.5)
para(d,'兩版共享同一驗證器與保存防線。baseline 不呼叫 repair_plan；enhanced 只有在模型成功回應、候選驗證失敗後才呼叫它。HTTP、逾時或 JSON 錯誤會直接停止，不能把規則搜尋記為模型成功。')
heading(d,'4 模型輸入與輸出')
para(d,'輸入包含開始日、每日容量、單元 id、科目、名稱、估計分鐘、期限、先修 id 與完成紀錄；最多 60 單元、90 日期。模型只回傳 items 陣列，每項為 task_id 與 date，時間由原資料讀取。JSON Schema 僅限制結構，沒有放入正確答案。')
para(d,'生成參數固定 temperature=0、seed=42、max_tokens=512，關閉 thinking 與 prompt cache。模型輸入、輸出、finish_reason、Token 用量與時間保存在 ModelObservation。未要求或保存模型內部思考鏈；Authorization 不寫入追蹤。',11)
heading(d,'5 記憶與一致性')
para(d,'SQLite 保存 workspace、plans 與 traces。每次變更以 BEGIN IMMEDIATE 進入交易，核對 revision 並重新驗證後才 commit；衝突則 rollback。完成紀錄可由新連線讀回，重複回報不累加。容器持久化使用具名 volume，已通過新容器讀回採用計畫與完成紀錄的實測。')

d.add_page_break();heading(d,'6 真實模型的完整追蹤')
trace=json.loads((EVIDENCE/'a2_success_trace.json').read_text(encoding='utf-8'))['trace']
para(d,'以下摘錄 Podman 實驗中 T09 baseline 的成功紀錄；完整內容見 results/podman/model/a2_success_trace.json。此紀錄實際使用 Qwen3，不是 HTTP 模擬。')
steps=[]
for i,e in enumerate(trace['events'],1):
 kind=e['type']
 if kind=='UserInput':detail=e['text']
 elif kind=='Decision':detail=e['summary']
 elif kind=='ToolCall':detail=e['tool']+'；'+('無參數' if not e['arguments'] else '候選 items 與 expected_revision')
 elif kind=='ModelObservation':detail='Qwen3 回傳 JSON；'+str(e['response']['usage']['prompt_tokens'])+' 輸入、'+str(e['response']['usage']['completion_tokens'])+' 輸出 Token。'
 elif kind=='Observation':detail=('取得最新任務、容量、完成紀錄與 revision。' if e['tool']=='get_study_state' else '候選通過所有限制，valid=true。')
 else:detail=e.get('status','')+'；'+e.get('message','')
 steps.append((str(i),kind,detail))
table(d,['步驟','事件','實際內容'],steps,[1.2,3.9,12.1],10.5)
heading(d,'7 兩個實際失敗情境')
table(d,['情境','失敗與原因','解法'],[
 ('T01 未開放日期','模型將 C 排到 12/09，輸入只開放 12/07、12/08；PLAN_DATE、CAPACITY。','baseline 停止保存；enhanced 在可用日內重新搜尋並驗證。'),
 ('T02 零容量日','模型在 12/07 安排 60 分鐘，該日容量為 0；CAPACITY。','根據實際容量重新分配，修正後再驗證。')
],[2.9,8.1,6.2],10.5)
para(d,'完整 before / after 見 results/podman/model/a2_failure_cases.json。模型逾時、HTTP 失敗、錯誤 JSON 與無效候選另有契約／故障注入測試；這些測試不算 live 模型品質實驗。',10.5)

d.add_page_break();heading(d,'8 啟動與重現')
para(d,'本次於 Windows 的 WSL2 Podman machine 實測：Podman engine 6.2.1、Linux amd64、12 vCPU、記憶體約 15.50 GiB；應用容器為 Python 3.12.12、Streamlit 1.50.0、httpx 0.28.1，模型容器以 CPU 4 threads 推論。Windows 執行 start.bat；Linux 執行 bash start.sh。')
para(d,'啟動腳本下載並校驗模型，建置應用與模型兩個映像，在私有網路連線；只有介面發布 127.0.0.1:8501。權重唯讀掛載，SQLite 用具名 volume。模型不放入壓縮包或 Git；授權、固定下載網址與完整雜湊已附。')
para(d,'Linux 原生開發先安裝 requirements.lock.txt，再以 scripts/run_model.py 啟動模型，於另一終端機執行 streamlit run app.py。CLI 可使用 python -m study_agent.cli plan --version baseline；詳細環境設定及資料範例見 README。')
heading(d,'9 本次實際驗證結果')
table(d,['項目','實測與證據'],[
 ('程式與介面測試',f"容器內 {TESTS['tests_run']} 項通過；原始輸出見 podman_verification.log。"),
 ('真實開源模型','已校驗並以容器執行；16 情境 × 2 版本 × 3 次 = 96 次模型推論。'),
 ('完整 UI 流程','實際模型生成、採用、勾選進度與重開讀回通過；podman/live_ui_smoke.json。'),
 ('狀態與錯誤','新連線、重複完成、過期採用、併發衝突及工具上限測試通過。'),
 ('Podman','完整驗證 status=passed；模型健康、建置與跨容器保存均通過。'),
 ('GitHub','專用私人倉庫已建立；老師與助教的存取權仍待確認。')
],[4.0,13.2],10.5)
heading(d,'10 重現證據與提交狀態')
para(d,'正式證據位於 results/podman/：podman_verification.json 為通過摘要，.log 保存 30 項測試與模型執行紀錄，model/ 保存 96 次實驗及追蹤。Windows 重現指令為 python -X utf8 scripts/verify_podman.py。')
para(d,'程式、測試、結果與報告一併提交課程倉庫；繳交時提供 Repository Link，並確認老師與助教可讀取。CI 狀態以倉庫 Actions 為準。參考：課程規範第 6 節、Qwen 官方模型卡與授權，以及 README 所列官方文件。',10.5)
p=para(d,'提交網址：',10);link(p,'zhangjunxiang558/ai-agent-study-planner',REPO_URL)
d.save(OUT/'Assignment2_Report.docx')

d=document('考研讀書規劃 Agent 作業三實驗報告','同一開源模型下的限制感知修正')
para(d,f"在同一專案中加入期限、容量與先修關係感知的限制搜尋。16 個固定情境、兩版各重複 3 次的真實模型實驗中，可行情境成功率由 {B['feasible_success_rate']:.0%} 提升至 {A['feasible_success_rate']:.0%}；已保存計畫的合規率皆為 100%。結論限於本次測試集。")
heading(d,'1 原始問題與技術強化')
para(d,'作業二 baseline 由 Qwen3 產生初始候選，再呼叫 validate_plan。模型雖可輸出合法 JSON，仍可能排到未開放日期、超過每日容量或漏掉任務；原版會安全停止，無法自行完成可行的要求。')
para(d,'enhanced 保留相同模型與驗證器，只在候選無效時加入 repair_plan：依先修、期限與單元時間排序，嘗試可用日期並在衝突時回溯。找到方案後再次驗證，採用時仍核對 revision 並以交易保存。此改善屬 Planning、State Management 與 Loop Control，並非微調或訓練模型。')
para(d,'流程最多一個修正搜尋階段、20,000 節點與 2 秒；工具最多 6 次、整體 120 秒。搜尋窮盡才能回 infeasible，達上限回 limit_reached。模型服務錯誤直接停止，不以規則輸出冒充 LLM。',11)
heading(d,'2 開源模型與公平比較')
para(d,'模型為官方 Qwen3-0.6B Q8_0 GGUF，Apache-2.0；639,446,688 bytes 權重已驗證 SHA-256。固定 revision 23749fef…、llama.cpp b12977。本次在 Windows WSL2 的 Podman 6.2.1、Linux amd64、Python 3.12.12 容器執行；CPU 4 threads、4096 context。完整版本與校驗值見 models/model_manifest.json。')
p=para(d,'來源：',10);link(p,'Qwen 官方模型卡','https://huggingface.co/Qwen/Qwen3-0.6B-GGUF');text(p,'；');link(p,'固定版本授權',MODEL['license_url'])
para(d,'兩版使用相同 Prompt、資料、temperature=0、seed=42、max_tokens=512、JSON Schema，關閉 thinking 與 prompt cache。Schema 只限制格式，未提示正確日期或 id。每版本每案 3 次，16 × 2 × 3 = 96 次真實推論；每次使用獨立 SQLite。固定 seed 的重複只檢查重現性，不是獨立隨機樣本。')
para(d,'資料含 12 個可行、4 個不可行情境。獨立 oracle 枚舉小案例核對標籤，另檢查輸出恰好涵蓋剩餘任務、容量、期限與先修。成功：可行案產生合法 draft；不可行案明確回 infeasible。baseline 的安全停止不等同證明不可行。',11)

d.add_page_break();heading(d,'3 改進前後實測結果')
table(d,['指標','作業二 baseline','作業三 enhanced'],[
 ('全部案例通過率',f"{B['passed']}/{B['total']} = {B['case_pass_rate']:.1%}",f"{A['passed']}/{A['total']} = {A['case_pass_rate']:.1%}"),
 ('可行情境成功率',f"{B['feasible_successes']}/{B['feasible_total']} = {B['feasible_success_rate']:.1%}",f"{A['feasible_successes']}/{A['feasible_total']} = {A['feasible_success_rate']:.1%}"),
 ('已保存計畫合規率',f"100%（{B['saved_plans']} 份）",f"100%（{A['saved_plans']} 份）"),
 ('流程延遲中位數',f"{B['median_ms']/1000:.3f} 秒",f"{A['median_ms']/1000:.3f} 秒"),
 ('平均工具呼叫數',f"{B['mean_tool_calls']:.3f}",f"{A['mean_tool_calls']:.3f}"),
 ('真實 LLM 呼叫',str(B['llm_calls']),str(A['llm_calls']))
],[7.0,5.1,5.1],10.5)
para(d,'延遲包含模型 HTTP 推論，排除模型啟動、介面與追蹤寫入。兩版呼叫相同模型；enhanced 增加搜尋與驗證，主要改善成功率，不能據此主張模型推論變快。',10.5)
heading(d,'4 各情境第一次執行')
rows=[]
for case in CASES:
 before=next(x for x in RUNS if x['case_id']==case['id'] and x['version']=='baseline' and x['trial']==1)
 after=next(x for x in RUNS if x['case_id']==case['id'] and x['version']=='enhanced' and x['trial']==1)
 rows.append((case['id'],case['name'],'通過' if before['passed'] else '未通過','通過' if after['passed'] else '未通過'))
table(d,['案例','情境','Before','After'],rows,[1.4,11.0,2.4,2.4],10,padding=40)
para(d,'各案三次判定一致；正式數據位於 results/podman/model/，含 JSONL、CSV 與 96 份追蹤。',9.5)

d.add_page_break();heading(d,'5 失敗原因與改善分析')
para(d,'T01 只開放 12/07、12/08，模型卻將 C 排到 12/09，工具回報 PLAN_DATE 與 CAPACITY。baseline 停止；enhanced 讀取原始容量，將任務重新放回開放日期，經同一驗證器通過。')
para(d,'T02 的 12/07 容量為 0，模型仍安排 60 分鐘，因 CAPACITY 失敗；修正版改排可用日。兩例 before / after 已保存在 a2_failure_cases.json，改善未修改輸入時間、期限或驗證規則。')
para(d,'T03 需 600 分鐘，總容量只有 400 分鐘；enhanced 明確回報至少缺 200 分鐘。T10、T11、T15 顯示總容量足夠也可能因截止日或不可拆分單元而無解。T09、T13、T14 則是 baseline 已成功的情境，enhanced 同樣通過。')
heading(d,'6 真實模型證據與限制')
para(d,f"兩版各收到 {B['model_responses']} 次真實回應，各使用 {B['prompt_tokens']:,} 個輸入及 {B['completion_tokens']:,} 個輸出 Token。每次保留 request、content、response id、usage、finish_reason 與完整工具追蹤；模型下載、runtime 版本與服務健康檢查另有紀錄。MockTransport 僅用於 HTTP 契約及故障注入。")
para(d,f"本次 {TESTS['tests_run']} 項程式與介面測試通過；另以真實模型完成介面生成、採用、勾選進度與重開讀回。固定小型人工情境偏重已知限制衝突，不能將成功率推廣至所有真實資料。小模型能力與 CPU 速度有限，大型搜尋可能達上限。")
para(d,'Podman 完整驗證已取得 status=passed，包含建置、開源模型容器、96 次推論與跨容器 volume 讀回。原始紀錄見 results/podman/。先前受限主機的失敗保留於 results/history/。專用私人 GitHub 倉庫已建立；老師與助教存取權待確認，CI 狀態以 Actions 為準。')
heading(d,'7 結論與重現資料')
para(d,'本測試顯示，在相同開源模型與保存標準下，限制感知的修正流程提升了任務成功率，改善應歸因於 Agent 工具與規劃機制。已完成 Podman 實測；後續增加未參與設計的情境。')
para(d,'Windows 重現：python -X utf8 scripts/verify_podman.py。資料集 SHA256 前 16 碼：'+SUMMARY['case_sha256'][:16]+'；Agent 模組雜湊與全部原始資料均附於 results/podman/model/。較早的原生 Linux 結果保留於 results 根目錄，延遲不混用。',10)
para(d,'參考：課程規範第 7 節；Qwen 官方模型卡與 Apache-2.0 授權；llama.cpp b12977；本專案獨立 oracle 與 planning.py。',9.5)
p=para(d,'程式、報告與原始結果：',9.5);link(p,'課程 GitHub 倉庫',REPO_URL)
d.save(OUT/'Assignment3_Experiment.docx')
print('Reports written:',OUT)
