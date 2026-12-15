"""聖靈大戰 - Flask 後端
- 提供遊戲前端 (static/index.html)
- 提供排行榜 API：GET/POST /api/scores
- 提供健康檢查：GET /healthz
"""
import os
import sqlite3
import time
from collections import defaultdict, deque

from flask import Flask, g, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "scores.db"))

app = Flask(__name__, static_folder="static", static_url_path="/static")

# ---------- 資料庫 ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                score INTEGER NOT NULL,
                victory INTEGER NOT NULL,
                stage INTEGER NOT NULL,
                growth_value INTEGER NOT NULL,
                hearts INTEGER NOT NULL,
                faction TEXT,
                abilities TEXT,
                created_at INTEGER NOT NULL
            )
            """
        )
        db.execute("CREATE INDEX IF NOT EXISTS idx_scores_score ON scores(score DESC)")


init_db()

# ---------- 簡易防刷 (每個 IP 每分鐘最多 5 次上傳) ----------
_hits = defaultdict(deque)
RATE_LIMIT, RATE_WINDOW = 5, 60


def rate_limited(ip: str) -> bool:
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


def client_ip() -> str:
    # Render 會在反向代理後面，真實 IP 在 X-Forwarded-For
    fwd = request.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[0].strip() if fwd else (request.remote_addr or "unknown")


def clamp(value, low, high):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = low
    return max(low, min(high, value))


def calc_score(victory: bool, stage: int, growth: int, hearts: int) -> int:
    """分數由伺服器計算：通關加成 + 關卡進度 + 成長值 + 剩餘愛心"""
    return (3000 if victory else 0) + stage * 100 + growth * 10 + hearts * 200


# ---------- 路由 ----------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/healthz")
def healthz():
    return jsonify(status="ok")


@app.get("/api/scores")
def list_scores():
    limit = clamp(request.args.get("limit", 10), 1, 50)
    rows = get_db().execute(
        "SELECT name, score, victory, stage, growth_value FROM scores "
        "ORDER BY score DESC, created_at ASC LIMIT ?",
        (limit,),
    ).fetchall()
    return jsonify(scores=[dict(r) | {"victory": bool(r["victory"])} for r in rows])


@app.post("/api/scores")
def submit_score():
    if rate_limited(client_ip()):
        return jsonify(error="上傳太頻繁，請稍後再試"), 429

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:12]
    if not name:
        return jsonify(error="請輸入暱稱"), 400

    victory = bool(data.get("victory"))
    stage = clamp(data.get("stage"), 1, 15)
    growth = clamp(data.get("growth_value"), 0, 999)
    hearts = clamp(data.get("hearts"), 0, 3)
    faction = str(data.get("faction", ""))[:4]
    abilities = data.get("abilities") if isinstance(data.get("abilities"), list) else []
    abilities = ",".join(str(a)[:4] for a in abilities[:13])

    score = calc_score(victory, stage, growth, hearts)

    db = get_db()
    db.execute(
        "INSERT INTO scores (name, score, victory, stage, growth_value, hearts, "
        "faction, abilities, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (name, score, int(victory), stage, growth, hearts, faction, abilities, int(time.time())),
    )
    db.commit()
    rank = db.execute("SELECT COUNT(*) FROM scores WHERE score > ?", (score,)).fetchone()[0] + 1
    return jsonify(ok=True, score=score, rank=rank), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
