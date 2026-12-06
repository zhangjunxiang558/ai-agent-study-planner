# 實驗與部署證據

兩份更新報告使用 `podman/model/` 的正式容器實驗。所有原始結果均保留原檔；只有 `evidence_audit.json` 與 `requirements_audit.json` 是事後核對產生的摘要。

| 位置 | 來源與用途 |
|---|---|
| podman/podman_verification.json、.log | 使用者在 Windows WSL2 Podman 執行 verify_podman.py，2026-12-06 22:49 台北時間開始，完整通過。log 含環境、30 項測試、建置與模型輸出。 |
| podman/model/ | 同次容器內正式實驗，16 案、兩版、各 3 次，96 份追蹤；約 22:53 台北時間完成。 |
| podman/live_ui_smoke.json | 同次容器內真實模型 UI 的生成、採用、勾選與重開讀回。 |
| podman/evidence_audit.json | audit_podman_evidence.py 從原始追蹤重算並核對的摘要，非新推論。 |
| manual_ui/trace-672f558e.json | 使用者以瀏覽器實際操作網站下載的追蹤，模型漏項及超時後修正成功；不列入 96 次正式實驗。 |
| 根目錄 evaluation_*、traces/、model_*、live_ui_smoke.json | 較早原生 Linux 的真實模型開發驗證，8 threads；與容器正式實驗的延遲分開。 |
| history/restricted_host_podman/ | 較早受限開發主機缺少 cgroup 的失敗紀錄，作歷史保留。 |
| rule_archive/ | 規則引擎除錯實驗，不是開源模型品質證據。 |

本次使用者上傳的 results.zip 原始 SHA-256：

`41bafe4b04e8c89137069b2d9fc0c069c1fa575d13161fa79f7b4dcc264321e7`

來源 ZIP 中 `results/podman/` 的 106 個檔案已逐一核對原始 bytes 後複製；後續增加的 audit 摘要另計。Agent 8 個模組與資料集雜湊均與容器實驗相符。

重查所有證據（不重新推論）：`python -X utf8 scripts/audit_submission.py`。GitHub 提交與老師存取權未確認前，all_teacher_requirements_completed 保持 false。
