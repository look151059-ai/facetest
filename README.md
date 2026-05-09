# Face Age Verify

可執行的本機人臉年齡判定網頁（Flask + OpenCV）。

## 統一跨電腦執行方式（建議）

1. 安裝 Python 3.12 或以上（並加入 PATH）
2. 在專案目錄執行：

```bat
run_app.bat
```

`run_app.bat` 會自動：
- 建立專案內 `.venv`
- 安裝 `requirements.txt`（核心依賴）
- 使用 `.venv` 啟動 `app.py`

這樣每台電腦都用同一套專案內環境，不會再混用不同 Python。

## 可選模型依賴

若你要啟用進階年齡/人臉後端（DeepFace、face_recognition）：

```bat
.venv\Scripts\python -m pip install -r requirements-optional.txt
```

## 啟動後網址

- http://127.0.0.1:5000
- http://localhost:5000

## 自訂你的模型檔

已提供插件介面：`custom_age_estimator.py`

設定環境變數後啟動即可切換：

```bat
set AGE_ESTIMATOR_PLUGIN=custom_age_estimator:CustomAgeEstimator
run_app.bat
```
