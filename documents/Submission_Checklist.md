# 作業二與作業三提交對照

| 老師要求 | 對應檔案 | 目前狀態 |
|---|---|---|
| 同一專案延續開發 | baseline / enhanced、app.py、cli.py | 兩版均保留 |
| 可執行 Agent、使用者輸入與狀態 | app.py、src/study_agent | 程式與 UI 測試通過 |
| 作業三使用可下載開源模型 | models/model_manifest.json、models/licenses/ | 官方 Qwen3-0.6B、Apache-2.0，已下載與校驗 |
| 實際模型推論 | results/podman/model/、podman_verification.json | 容器內 96 次真實推論，含輸入輸出、Token 與時間 |
| Tool 名稱、目的、輸入、輸出與錯誤處理 | README、agent.py、storage.py | 已定義並實作 5 個工具 |
| 完整決策、工具、觀察與 Final | results/podman/model/a2_success_trace.json | T09 baseline 真實模型成功追蹤 |
| 至少兩個失敗情境與改善 | results/podman/model/a2_failure_cases.json | T01 未開放日期、T02 零容量日，含 before / after |
| 作業三功能強化 | repair_plan、planning.py | 限制搜尋、回溯、重新驗證與執行上限 |
| 至少 10 個案例 | examples/cases.json | 16 個；12 可行、4 不可行 |
| 改進前後公平實驗 | results/podman/model/evaluation_runs.jsonl、csv、evaluation_summary.json | 同模型、Prompt、seed、Schema；2 版本各重複 3 次 |
| 實驗報告與結論 | documents/Assignment3_Experiment.docx、pdf | 3 頁；含結果、原因、限制與來源 |
| 真實模型 UI 流程 | results/podman/live_ui_smoke.json | 容器內生成、採用、進度回報與重開讀回通過 |
| README 與環境 | README、requirements.lock.txt、start.bat、start.sh | 固定下載、校驗與啟動腳本已提供 |
| Podman 部署與證據 | results/podman/podman_verification.json、.log | Windows WSL2 實測 status=passed；17 步驟皆成功 |
| 證據與數字一致性 | results/podman/evidence_audit.json | 96 次原始追蹤、雜湊、相同輸入及指標重算通過 |
| 報告身分資料 | documents/student_info.json、兩份報告 | 張竣翔、411285012、資工四，已填入 |
| GitHub Repository Link 與存取權 | https://github.com/zhangjunxiang558/ai-agent-study-planner | 專用私人倉庫已建立；老師／助教存取權待確認，CI 以 Actions 為準 |

開源模型、程式、正式實驗與 Podman 成功證據均已完成；GitHub 專用私人倉庫已建立，最後仍須確認老師／助教存取權。CI 不當作現有本機實測證據。

模型權重不隨 ZIP 或 Git 提交，初次啟動由固定官方網址下載並驗證完整 SHA-256。較早的原生 Linux 推論保留於 results 根目錄；舊的規則實驗位於 results/rule_archive，兩者皆不與本次正式容器數字混用。
