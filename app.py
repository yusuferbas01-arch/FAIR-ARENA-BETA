import json, os, random, secrets, sqlite3, time, uuid
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB = os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "fair_arena.db"))
os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)

ACTIONS = {"strike", "guard", "feint"}
BEATS = {"strike": "feint", "feint": "guard", "guard": "strike"}

def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, code TEXT UNIQUE, state TEXT NOT NULL, updated REAL NOT NULL)")

def load_game(db, game_id):
    row = db.execute("SELECT * FROM games WHERE id=?", (game_id,)).fetchone()
    if not row:
        return None
    return row, json.loads(row["state"])

def save_game(db, game_id, state):
    db.execute("UPDATE games SET state=?, updated=? WHERE id=?", (json.dumps(state), time.time(), game_id))

def public_state(state, player_id):
    opponent = next((p for p in state["players"] if p != player_id), None)
    return {
        "game_id": state["id"], "code": state["code"], "mode": state["mode"],
        "you": player_id, "players": len(state["players"]), "ready": len(state["players"]) == 2,
        "round": state["round"], "scores": state["scores"], "names": state["names"],
        "your_choice": state["choices"].get(player_id),
        "waiting": state["mode"] == "online" and len(state["players"]) < 2,
        "opponent_played": bool(opponent and opponent in state["choices"]),
        "last_result": state.get("last_result"), "winner": state.get("winner")
    }

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/healthz")
def health():
    return jsonify(ok=True, game="FAIR ARENA", version="0.1")

@app.post("/api/start")
def start():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "ai")
    if mode not in ("ai", "online"):
        return jsonify(error="Geçersiz mod."), 400
    player = uuid.uuid4().hex[:12]
    game_id = uuid.uuid4().hex
    code = str(secrets.randbelow(900000) + 100000) if mode == "online" else None
    name = str(data.get("name", "Oyuncu"))[:18] or "Oyuncu"
    state = {"id": game_id, "code": code, "mode": mode, "players": [player],
             "names": {player: name}, "scores": {player: 0}, "round": 1,
             "choices": {}, "last_result": None, "winner": None}
    if mode == "ai":
        bot = "ARENA-AI"
        state["players"].append(bot)
        state["names"][bot] = bot
        state["scores"][bot] = 0
    with connect() as db:
        db.execute("INSERT INTO games VALUES(?,?,?,?)", (game_id, code, json.dumps(state), time.time()))
    return jsonify(**public_state(state, player))

@app.post("/api/join")
def join():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code", "")).strip()
    name = str(data.get("name", "Oyuncu"))[:18] or "Oyuncu"
    player = uuid.uuid4().hex[:12]
    with connect() as db:
        row = db.execute("SELECT * FROM games WHERE code=?", (code,)).fetchone()
        if not row:
            return jsonify(error="Oda bulunamadı."), 404
        state = json.loads(row["state"])
        if state["mode"] != "online" or len(state["players"]) >= 2 or state["winner"]:
            return jsonify(error="Oda dolu veya kapalı."), 409
        state["players"].append(player)
        state["names"][player] = name
        state["scores"][player] = 0
        save_game(db, state["id"], state)
    return jsonify(**public_state(state, player))

@app.get("/api/state/<game_id>")
def state_api(game_id):
    player = request.args.get("player", "")
    with connect() as db:
        found = load_game(db, game_id)
        if not found:
            return jsonify(error="Oyun bulunamadı."), 404
        _, state = found
        if player not in state["players"]:
            return jsonify(error="Oyuncu doğrulanamadı."), 403
        return jsonify(**public_state(state, player))

@app.post("/api/action")
def action():
    data = request.get_json(silent=True) or {}
    game_id, player, choice = data.get("game_id"), data.get("player"), data.get("action")
    if choice not in ACTIONS:
        return jsonify(error="Hamle geçersiz."), 400
    with connect() as db:
        found = load_game(db, game_id or "")
        if not found:
            return jsonify(error="Oyun bulunamadı."), 404
        _, state = found
        if player not in state["players"] or state["winner"]:
            return jsonify(error="Bu hamle yapılamıyor."), 409
        if state["mode"] == "online" and len(state["players"]) < 2:
            return jsonify(error="Rakibin odaya katılması bekleniyor."), 409
        if player in state["choices"]:
            return jsonify(error="Bu tur hamleni zaten yaptın."), 409
        state["choices"][player] = choice
        if state["mode"] == "ai":
            bot = state["players"][1]
            state["choices"][bot] = random.choice(list(ACTIONS))
        if len(state["choices"]) == 2:
            p1, p2 = state["players"]
            c1, c2 = state["choices"][p1], state["choices"][p2]
            if c1 == c2:
                result = "Berabere"
            elif BEATS[c1] == c2:
                state["scores"][p1] += 1
                result = state["names"][p1] + " bu turu kazandı"
            else:
                state["scores"][p2] += 1
                result = state["names"][p2] + " bu turu kazandı"
            state["last_result"] = {"text": result, "choices": [c1, c2],
                                    "names": [state["names"][p1], state["names"][p2]]}
            if max(state["scores"].values()) >= 5:
                state["winner"] = max(state["scores"], key=state["scores"].get)
            state["round"] += 1
            state["choices"] = {}
        save_game(db, game_id, state)
        return jsonify(**public_state(state, player))

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)))
