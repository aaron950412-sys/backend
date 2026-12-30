# 個人飲食與熱量管理系統（後端）

FastAPI + SQLAlchemy + MySQL。前端在另一個 `frontend` 儲存庫 (Vue 3)。

## 功能

- 註冊、登入、登出（密碼以 bcrypt 雜湊儲存）
- 個人資料與目標：以 Mifflin-St Jeor 公式估算每日建議熱量與三大營養素目標
- 食物分類搜尋；自訂食物可新增、修改、刪除
- 飲食紀錄新增、修改、刪除；每日熱量收支與超標提醒
- 體重紀錄（最新體重會同步到個人資料並重算建議熱量）
- 同一個 Email 密碼錯 5 次後，暫停登入 15 分鐘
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

## 部署到系上 Container

前端要監聽 `0.0.0.0:3000`，後端 `0.0.0.0:8000`。兩個儲存庫放在 `/workspace/backend`、`/workspace/frontend`，
虛擬環境放在 `/workspace/venv`，並在 `backend/.env` 填入系上提供的資料庫設定。

```bash
cd /workspace && python3 -m venv venv
cd /workspace/backend
../venv/bin/pip install -r requirements.txt
../venv/bin/python seed.py
nohup ../venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 > ../backend.log 2>&1 &

cd /workspace/frontend
npm ci
nohup npm run dev -- --host 0.0.0.0 --port 3000 --strictPort > ../frontend.log 2>&1 &
```

容器重新啟動後，兩個服務要再啟動一次。

## 示範帳號

```bash
python demo.py demo@example.com <密碼>
```

建立一個有最近 7 天飲食和體重資料的帳號；帳號已存在時不會覆蓋。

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
