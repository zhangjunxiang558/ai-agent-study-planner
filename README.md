# 考研讀書規劃與進度追蹤 Agent

同一個專案包含作業二的可執行雛形，以及作業三的功能強化版本。輸入科目、單元、期限與每天可用時間，Agent 會提出計畫、呼叫驗證工具、保存採用的安排，並持續記錄完成進度。

**作業預設使用可下載的開源模型 Qwen3-0.6B（官方 Q8_0 GGUF，Apache-2.0）**，透過本機 llama.cpp 推論，不需要付費 API。介面、CLI 與 Agent 類別的預設值都是此模型；「規則排程（除錯）」明確保留為開發用途。模型無法連線時會回報失敗，沒有改用規則引擎冒充模型。

模型下載、校驗、啟動、實際回應與 Token 計數均有留存。壓縮包不含約 610 MiB 的模型權重；初次啟動會從官方固定版本下載並驗證 SHA-256。

## 目前驗證狀態

- 2026-12-06 已在 Windows WSL2 的 Podman machine 完成完整驗證，`results/podman/podman_verification.json` 為 `status=passed`；全部 17 個步驟回傳 0。
- 容器內 30 項程式與介面測試通過；新容器能讀回採用計畫與完成紀錄，真實模型 UI 也通過生成、採用、勾選與重開讀回。原始輸出見 `results/podman/podman_verification.log` 與 `live_ui_smoke.json`。
- 正式實驗在應用與模型容器內完成：16 個固定情境、兩個版本、各重複 3 次，共 96 次真實推論。原版通過 9/48、改進版 48/48；可行情境成功率為 9/36（25%）及 36/36（100%）。原始資料見 `results/podman/model/`。
- 已逐次重算指標，核對 96 個不同 response id、成對相同的模型輸入、獨立 oracle、資料集與 Agent 模組雜湊。檢查結果見 `results/podman/evidence_audit.json`；重查可執行 `python -X utf8 scripts/audit_submission.py`，無須重新推論。
- 課程專用私人倉庫：[zhangjunxiang558/ai-agent-study-planner](https://github.com/zhangjunxiang558/ai-agent-study-planner)。程式、報告與測試證據一併放在此倉庫；老師與助教存取權仍待確認。`.github/workflows/verify.yml` 提供程式與真正 Podman 的 CI，執行狀態以 Actions 為準。
- [GitHub Actions 第 1 次完整驗證](https://github.com/zhangjunxiang558/ai-agent-study-planner/actions/runs/47666161416) 已通過，tests 與 podman 兩個 job 均成功。檢測版本為 `3d12eb0193938de1ee05202043f49dfb0bbc48fe`，紀錄見 `results/github_actions.json`。本次後續提交僅補成功證據，報告仍採 Windows 容器實驗數字。
- 較早的原生 Linux 模型實驗仍保留於 `results/` 根目錄；本次報告全部使用 `results/podman/model/` 的容器結果，兩種環境的延遲不混用。受限開發主機的 Podman 失敗留於 `results/history/restricted_host_podman/`。離線 MockTransport 僅用於契約與故障注入測試。

## 最快開始

### Windows 使用 Podman

1. 安裝並開啟 [Podman Desktop](https://podman-desktop.io/downloads)，確認 Podman machine 已啟動。
2. 安裝 [Python 3.12](https://www.python.org/downloads/) 並加入 PATH；在此資料夾開啟命令提示字元，執行 `start.bat`。第一次需要網路下載模型與建置映像。
3. 瀏覽器開啟 <http://localhost:8501>，按「生成讀書計畫」，再按「採用這份計畫」。

若 machine 尚未建立，依序執行 `podman machine init`、`podman machine start`。若已建立，只啟動既有 machine。本次 Windows 部署、採用計畫、勾選進度及網頁重新整理後保留紀錄均已由使用者實際操作確認；完整自動驗證另附原始紀錄。

Linux x86_64 可執行 `bash start.sh`。目前提供的 llama.cpp 預編譯執行器為 x86_64，Windows 需使用 x86_64 Podman machine；ARM / Apple Silicon 未驗證。建議 Podman machine 至少配置 4 GB 記憶體。

### 不使用容器的開發方式

此方式已在 Linux x86_64 實測，方便開發，**不能取代課程要求的 Podman 部署**。安裝套件後，先在一個終端機執行 `python scripts/run_model.py` 下載並啟動模型，再於另一個終端機啟動 Streamlit。原生 Windows 請使用上面的 Podman 方式。

```bash
python -m venv .venv
```

Windows：

```bat
.venv\Scripts\python -m pip install -r requirements.lock.txt
.venv\Scripts\python -m streamlit run app.py
```

Linux 或 macOS：

```bash
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m streamlit run app.py
```

## 作業二與作業三的差異

| 項目 | 作業二 baseline | 作業三 enhanced |
|---|---|---|
| 初始候選計畫 | 真實 Qwen3-0.6B JSON 輸出 | 相同模型、Prompt、seed 與參數 |
| 硬性限制驗證 | 有 | 相同驗證器 |
| 驗證失敗 | 回報失敗，保留原計畫 | 根據錯誤啟動限制搜尋，重新驗證 |
| 重新安排 | 重新讀取狀態後排程 | 同時考慮期限、時間與先修關係 |
| 搜尋上限 | 不適用 | 最多 20,000 節點、2 秒 |
| 工具與整體上限 | 最多 6 次工具、120 秒 | 相同 |
| 無法完成任務 | 不寫入 | 區分證明不可行與搜尋達上限 |

Streamlit 側欄可切換版本。CLI 以 `--version baseline` 或 `--version enhanced` 切換；沒有把作業二程式覆蓋掉。

## Agent 架構與判斷

```mermaid
flowchart TD
    U[使用者與 Streamlit] --> A[Goal Based Controller]
    A --> P[Qwen3 本機模型候選計畫]
    P --> V[validate_plan]
    V -->|通過| D[候選計畫]
    V -->|失敗且為作業三| R[repair_plan 限制搜尋]
    R --> V
    D -->|使用者採用| S[save_plan 交易與版本檢查]
    S --> DB[(SQLite 持久化狀態)]
    DB --> A
```

這是結合開源 LLM、Planning、工具與 State Management 的 Agent。LLM 產生候選，控制器依工具觀察決定交付、修正或停止。工具選擇採明確的控制流程；本題不需要由 LLM 自由選擇工具的 ReAct。所有規劃資料已由使用者提供，因此不使用 RAG；單一 Agent 足以處理此規模，故不使用 Multi-Agent。

## 操作方式

- 「讀書計畫」：生成候選計畫，檢查後採用；尚未採用的計畫不會改動正式計畫。
- 「完成進度」：勾選完成狀態。再次生成時只安排剩餘單元。
- 「執行紀錄」：查看並下載 UserInput、Decision、ToolCall、Observation、Final。
- 側欄「編輯科目與可用時間」：修改 JSON 後按更新，建立新的專案狀態。這個操作會取消目前採用計畫的連結；歷史計畫仍保留。
- 同一天依表格順序執行。先修單元可在同一天較前的位置完成，不要求相隔整天。
- 每個單元目前不可拆分。大單元若放不進任何一天，請先拆小；系統不會自動修改單元時間或期限。

## 輸入資料格式

`examples/demo.json` 是固定 2026-12-07 起的重現資料；介面首次啟動則以台北當天建立示範。實驗資料日期固定，與執行當天無關。

```json
{
  "name": "我的考研計畫",
  "start_date": "2026-12-07",
  "capacities": {"2026-12-07": 120, "2026-12-08": 60},
  "tasks": [
    {"id": "os-1", "subject": "作業系統", "title": "Process 複習",
     "minutes": 60, "deadline": "2026-12-08", "prerequisites": []}
  ],
  "completed": []
}
```

最多 60 單元、90 個日期。每日容量為 0 至 1440 分鐘；單元時間為 1 至 1440 分鐘。id 唯一，先修關係不可循環；缺少必填欄位時拒絕更新。

## Tool 定義

| 名稱 | 目的與輸入 | 輸出 | Error Handling |
|---|---|---|---|
| get_study_state | 讀取最新資料，無參數 | 科目、完成紀錄、容量、revision | 空狀態回 EMPTY_STATE，停止流程 |
| validate_plan | items、expected_revision | valid、errors、每日分鐘與涵蓋率 | 拒絕重複、遺漏、超時、期限、先修順序、未知 id 與版本衝突 |
| save_plan | items、expected_revision、accepted=true | plan_id、新 revision | 採用後仍在同一交易中重驗；失敗不覆寫舊計畫 |
| update_progress | task_id、completed、expected_revision | 新狀態與完成率 | 未知 id、版本衝突；重複回報不重複累加 |
| repair_plan | expected_revision、max_nodes | solved / infeasible / limit_reached、items、搜尋節點數 | 作業三新增；限制 20,000 節點與 2 秒，未搜完不可宣稱無解 |

工具只能從白名單選取。LLM 只提出 task_id 與 date；單元時間永遠由資料庫讀取，不接受模型改寫。

## CLI 與重現

命令先在專案根目錄執行。Windows CMD 用 `set PYTHONPATH=src`；PowerShell 用 `$env:PYTHONPATH='src'`；Linux 用 `export PYTHONPATH=src`。

```bash
python -m study_agent.cli seed --file examples/demo.json
python -m study_agent.cli plan --version baseline --output results/baseline_demo.json
python -m study_agent.cli plan --version enhanced --save --output results/enhanced_demo.json
python -m study_agent.cli complete os-1
python -m study_agent.cli state
python scripts/record_test_results.py
python scripts/evaluate.py --managed --repeat 3 --ui-smoke --output results/reproduction
```

預期：enhanced 的示範輸出 `status=draft`，加上 `--save` 後包含 `saved.plan_id`；進度回報後 `completed` 含 `os-1`。第一次 seed 會建立資料；若已有資料，須明確使用 `seed --replace` 才取代。

### Podman 自動驗證

```bash
python -X utf8 scripts/verify_podman.py
```

腳本先檢查 Podman，再建置應用、執行離線程式與 UI 測試、驗證跨容器狀態讀回，最後啟動開源模型容器，執行 96 次真實推論與實際模型 UI 流程。結果在 `results/podman/`，必須 `status=passed` 才算完整通過。`--offline` 僅檢查基礎設施，狀態為 `passed_offline_only`，不能當作完整模型驗證。只清理本次建立的測試 volume 與 network。`Checking live_model_benchmark` 階段會擷取輸出，數分鐘沒有新文字是預期行為。

本次正式環境：Podman engine 6.2.1、Linux amd64、WSL2 kernel 6.18.58.1、12 vCPU、15.50 GiB machine 記憶體，應用容器 Python 3.12.12。模型使用 CPU 4 threads、4096 context。環境資訊從原始 Podman log 讀取，見 `results/podman/evidence_audit.json`。

`start.bat` / `start.sh` 會在私有網路中啟動應用與模型兩個容器，模型沒有公開主機 port；應用只發布 `127.0.0.1:8501`。SQLite 使用 `study-agent-data` 具名 volume。模型權重由唯讀掛載提供，不放入 Git 或應用映像。

## 開源模型與重現參數

| 欄位 | 固定值 |
|---|---|
| 官方來源 | [Qwen/Qwen3-0.6B-GGUF](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) |
| 授權 | [Apache-2.0](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/blob/23749fefcc72300e3a2ad315e1317431b06b590a/LICENSE)，原文在 `models/licenses/` |
| Revision | `23749fefcc72300e3a2ad315e1317431b06b590a` |
| 權重 | `Qwen3-0.6B-Q8_0.gguf`，639,446,688 bytes |
| 權重 SHA-256 | `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` |
| 推論 | llama.cpp b12977，CPU；MIT 授權附於 `models/licenses/` |
| 生成 | temperature=0、seed=42、max_tokens=512、enable_thinking=false、cache_prompt=false |
| 結構限制 | JSON Schema 只限制輸出格式；未提供任務 id / 日期答案選項 |
| 正式容器實驗 | 4 threads、4096 context、parallel=1；較早原生 Linux 為 8 threads，延遲不混用 |

Linux x86_64 可用一個命令下載模型、校驗、暫時啟動服務、完成實驗與 UI 測試，結束後自動停止模型：

```bash
python scripts/evaluate.py --managed --repeat 3 --ui-smoke --output results/reproduction
```

若已啟動模型服務，可改用 `--base-url http://127.0.0.1:8080/v1` 並省略 `--managed`。單獨下載用 `python scripts/download_model.py`。來源與參數完整列於 `models/model_manifest.json`，每次實驗保留全部逐次追蹤。

模型回應必須是 `{"items":[{"task_id":"os-1","date":"2026-12-07"}]}`。合法 JSON 仍可能違反容量、日期或先修限制，由驗證工具檢查；enhanced 可再啟動限制搜尋。改善歸因於 Agent 的修正流程，不是模型訓練或模型本身能力增加。

其他相容模型服務可選側欄「其他 LLM 服務」，設定 `LLM_BASE_URL`（含 `/v1`）、`LLM_MODEL`、`LLM_API_KEY`。這是開發擴充，不屬於本次固定模型實驗。遠端服務使用 HTTPS；金鑰不記錄於追蹤，不提交 `.env`。30 秒逾時、HTTP 或 JSON 格式錯誤均安全停止。

## 實驗解讀

兩版共用完全相同的模型、輸入、參數、驗證與保存規則；只在 enhanced 增加限制搜尋。16 個情境包含 12 個可行及 4 個不可行。可行情境須交付通過獨立 oracle 的 draft；不可行情境須明確回報 infeasible。安全停止不等於證明不可行。

三次重複採固定 seed，僅作重現檢查，不是三個獨立隨機樣本，也不代表一般使用者資料均有相同比例的改善。延遲包含真實模型 HTTP 推論，不含模型啟動、介面渲染與追蹤寫入。完整數字見實驗報告與 `results/podman/model/evaluation_summary.json`；中位數為原版 2.122 秒、改進版 2.081 秒。這個小幅差異不作為效能提升的結論；本次改善是合法任務完成率。舊規則實驗在 `results/rule_archive/`。

## 提交前需要完成

1. 技術與 Podman 驗證已通過，兩份報告已填張竣翔、411285012、資工四；下載更新後的版本繳交。
2. 繳交上方課程 GitHub Repository Link，並確認私人倉庫已授權老師、助教讀取。程式、報告、資料集與證據應一併保留。
3. GitHub Actions 執行狀態以倉庫 Actions 為準；目前的 Windows Podman 通過證據可獨立核對。

## 常見問題

- **8501 被占用或 container name 已存在**：先停止你之前啟動的 study-agent；也可選不同主機 port。不要刪除資料 volume。
- **podman info 失敗**：先確認 Podman machine 正在執行、WSL 與虛擬化功能可用；受限主機可能缺少 cgroup。Windows 的 WSL 若過舊，可先執行 `wsl --update`。
- **Windows 拉取映像長時間停在 Copying blob**：本次實測是在停止 machine 後啟用 [WSL user-mode networking](https://docs.podman.io/en/latest/markdown/podman-machine-set.1.html#user-mode-networking) 再啟動而恢復。依序執行 `podman machine stop podman-machine-default`、`podman machine set --user-mode-networking=true podman-machine-default`、`podman machine start podman-machine-default`，每行分開送出。這會調整共用 WSL 網路；若名稱不同，使用自己的 machine 名稱。
- **關閉程式後進度消失**：確認仍使用同一個 `study-agent-data:/app/data` 掛載；只刪容器不會刪除具名 volume。
- **VERSION_CONFLICT**：進度或專案資料已改變，重新生成候選計畫；不強制覆寫。
- **總時間夠卻排不完**：可能是個別期限、先修順序或單元不可拆分造成；看錯誤訊息並調整輸入。
- **LLM_UNAVAILABLE / LLM_TIMEOUT**：確認模型容器啟動、網路與記憶體；原生開發先執行 `scripts/run_model.py`。選「規則排程（除錯）」可檢查介面，但不算開源模型執行證據。

## 檔案對照

作業二報告見 `documents/Assignment2_Report.pdf`；作業三 3 頁實驗報告見 `documents/Assignment3_Experiment.pdf`。相同內容也有可編輯 Word 版本。`documents/Submission_Checklist.md` 將每個評分要求對應到程式與實際證據。程式與測試結果必須一起提交。

## 技術來源

- [Qwen 官方模型與下載](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)
- [llama.cpp 固定執行器 b12977](https://github.com/ggml-org/llama.cpp/releases/tag/b12977)
- [Podman build](https://docs.podman.io/en/latest/markdown/podman-build.1.html)
- [Podman run](https://docs.podman.io/en/latest/markdown/podman-run.1.html)
- [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
- [Python sqlite3](https://docs.python.org/3/library/sqlite3.html)
