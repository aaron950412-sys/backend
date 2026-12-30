# 個人飲食與熱量管理系統（後端）

FastAPI + SQLAlchemy + MySQL。前端在另一個 `frontend` 儲存庫 (Vue 3)。

## 功能

- 註冊、登入、登出（密碼以 bcrypt 雜湊儲存）
- 個人資料與目標：以 Mifflin-St Jeor 公式估算每日建議熱量與三大營養素目標
- 食物分類搜尋、自訂食物
- 飲食紀錄新增、修改、刪除；每日熱量收支與超標提醒
- 體重紀錄
- 分析報表（趨勢、達標天數、前期比較）與 PDF 匯出

## 環境需求

Python 3.12 以上、MySQL 8。

## 啟動方式

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # 然後編輯 .env 填入資料庫設定
.venv\Scripts\python.exe setup_db.py    # 建立資料庫
.venv\Scripts\python.exe seed.py        # 建立資料表並匯入食物資料
.venv\Scripts\python.exe -m uvicorn main:app --reload
```

API 文件：<http://127.0.0.1:8000/docs>

接著啟動前端，開啟 <http://127.0.0.1:5173>。

## 測試

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
```

測試使用記憶體中的 SQLite，不會動到 MySQL 資料。

## 計算規則

| 項目 | 規則 |
|---|---|
| 活動係數 | 1.2 / 1.375 / 1.55 / 1.725 / 1.9 |
| 目標調整 | 減脂 −500、維持 0、增肌 +300 大卡 |
| 每日最低 | 女 1200、男 1500 大卡 |
| 營養素比例 | 蛋白質 20%、脂肪 30%、碳水化合物 50% |
| 達標 | 當日攝取量在建議熱量 ±10% 以內 |

適用對象為 18 歲以上。所有數值為估算，不能取代醫師或營養師的建議。

## 資料來源

- `data/foods_fda.csv`：衛生福利部食品藥物管理署「[食品營養成分資料庫](https://data.fda.gov.tw/)」開放資料，每 100g，查核日期 2026-12-30。
- `data/foods.csv`：常見份量的餐點與飲料，為估計值（待查證）。
- `fonts/`：Noto Sans TC，SIL Open Font License 1.1（見 `fonts/OFL.txt`）。
