# 聖靈大戰

Flask 後端 + 純 HTML/JS 前端的卡牌對戰遊戲，內建排行榜。

## 專案結構
```
├── app.py            # Flask 後端 (靜態檔 + 排行榜 API)
├── static/index.html # 遊戲前端
├── requirements.txt
├── render.yaml       # Render Blueprint
└── Procfile
```

## 本機執行
```bash
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                 # 開啟 http://localhost:5000
```

## 部署到 Render
1. 推送到 GitHub。
2. Render → New → Blueprint (或 Web Service) → 選此 repo。
   - Blueprint：自動讀取 `render.yaml`
   - 手動：Build `pip install -r requirements.txt`，Start `gunicorn app:app --bind 0.0.0.0:$PORT`
3. 部署完成後即可使用 `https://<服務名>.onrender.com`。

> 注意：Render 免費方案的磁碟是暫存的，服務重啟/重新部署後 `scores.db` 會被清空。
> 若要永久保存排行榜，請掛載 Persistent Disk (付費) 並設定環境變數 `DB_PATH=/var/data/scores.db`，或改用 Render Postgres。
