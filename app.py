import json, os, random, secrets, sqlite3, time, uuid
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB = os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "fair_arena.db"))
os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)

ACTIONS = {
    "quick":"Hızlı saldırı", "heavy":"Ağır saldırı", "feint":"Sahte hamle",
    "parry":"Parry", "dodge":"Sıyrılma", "guard":"Kalkan",
    "fire":"Ateş", "ice":"Buz", "lightning":"Yıldırım",
    "poison":"Zehir", "shadow":"Gölge"
}
REACTIONS = {"parry":"Savuştur", "dodge":"Kaçın", "counter":"Karşı saldırı", "ward":"Büyü boz", "brace":"Darbeyi karşıla"}
MODES = {"duel":("1'e 1 düello",2), "team":("Takım savaşı 2'ye 2",4), "tournament":("4 oyunculu serbest turnuva",4)}
COUNTERS = {
    "quick":{"parry":2,"dodge":-1}, "heavy":{"dodge":2,"counter":1},
    "feint":{"brace":2,"parry":-1}, "parry":{"quick":2,"heavy":-1},
    "dodge":{"heavy":2,"lightning":-1}, "guard":{"quick":1,"fire":-1},
    "fire":{"ice":2,"dodge":-1}, "ice":{"lightning":1,"quick":-1},
    "lightning":{"guard":2,"dodge":1}, "poison":{"brace":1,"ward":2},
    "shadow":{"quick":1,"ward":2}
}
BASE = {"quick":2,"heavy":4,"feint":1,"parry":1,"dodge":1,"guard":1,"fire":3,"ice":2,"lightning":3,"poison":2,"shadow":3}
MANA_COST = {"fire":22,"ice":18,"lightning":20,"poison":16,"shadow":18}
STAMINA_COST = {"quick":8,"heavy":24,"feint":10}
TELEGRAPHS = {
    "quick":"Silahı kısa bir an öne kayıyor; hız mı, tuzak mı?",
    "heavy":"Ağırlık merkezini değiştiriyor; güçlü bir hamle hazırlıyor olabilir.",
    "feint":"Bakışları ve omuzları farklı yönleri işaret ediyor.",
    "parry":"Savunma çizgisini daraltıyor; karşılık kolluyor.",
    "dodge":"Bir ayağı zeminden hafifçe ayrılıyor; konum değiştirebilir.",
    "guard":"Savunma alanında enerji yoğunlaşıyor.",
    "fire":"Havada ani bir ısı dalgası beliriyor.",
    "ice":"Zeminde ince bir kırağı yayılıyor.",
    "lightning":"Metal yüzeylerde kısa elektrik atlamaları görülüyor.",
    "poison":"Karakterin çevresinde belirsiz bir sis dolaşıyor.",
    "shadow":"Işık kısa süreliğine bükülüyor; gerçek konumu belirsiz."
}

def con():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    return db

def init():
    with con() as db:
        db.execute("CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,code TEXT UNIQUE,state TEXT NOT NULL,updated REAL NOT NULL)")

def save(db, state):
    db.execute("UPDATE games SET state=?,updated=? WHERE id=?", (json.dumps(state), time.time(), state["id"]))

def public(s, pid):
    own = next(p for p in s["players"] if p["id"] == pid)
    opponents = [p for p in s["players"] if p["id"] != pid]
    return {
        "game_id":s["id"], "code":s["code"], "mode":s["mode"], "match_type":s["match_type"],
        "match_label":MODES[s["match_type"]][0], "capacity":s["capacity"], "you":pid,
        "players":len(s["players"]), "ready":len(s["players"]) == s["capacity"],
        "round":s["round"], "scores":s["scores"], "names":{p["id"]:p["name"] for p in s["players"]},
        "sides":{p["id"]:p["side"] for p in s["players"]}, "side":own["side"],
        "phase":s["phase"], "your_plan":s["plans"].get(pid), "your_reaction":s["reactions"].get(pid),
        "telegraphs":{k:v for k,v in s["telegraphs"].items() if k != pid},
        "opponents":[{"id":p["id"],"name":p["name"],"side":p["side"]} for p in opponents],
        "waiting":s["mode"] == "online" and len(s["players"]) < s["capacity"],
        "last_result":s.get("last_result"), "winner":s.get("winner"), "team_scores":s["team_scores"],
        "resources":s["resources"].get(pid,{"mana":100,"stamina":100}),
        "insight":s.get("insight",{}).get(pid,0), "deadline":s.get("deadline"),
        "phase_seconds":max(0, int(s.get("deadline",time.time())-time.time()))
    }

def _power(s, pid):
    plan = s["plans"].get(pid, "guard")
    reaction = s["reactions"].get(pid, "brace")
    value = BASE.get(plan,1) + COUNTERS.get(plan,{}).get(reaction,0)
    if plan == "feint" and reaction in ("parry","brace"):
        value += 2
    if plan == "shadow" and reaction == "counter":
        value += 2
    if plan == "fire" and reaction == "ward":
        value -= 2
    if s["resources"][pid]["stamina"] < 15:
        value -= 2
    history = s.setdefault("history",{}).setdefault(pid,[])
    if len(history) >= 2 and history[-1] == history[-2] == plan:
        value -= 1
    return value

def _finish_player_round(s, pid, plan, won):
    resource = s["resources"][pid]
    resource["mana"] = min(100, resource["mana"] + 14)
    resource["stamina"] = min(100, resource["stamina"] + 16)
    history = s.setdefault("history",{}).setdefault(pid,[])
    history.append(plan)
    s["history"][pid] = history[-5:]
    s.setdefault("insight",{})[pid] = min(5, s.get("insight",{}).get(pid,0) + (1 if won else 0))

def resolve(s):
    players = s["players"]
    powers = {p["id"]:_power(s,p["id"]) for p in players}
    outcomes = []
    won_ids = set()

    if s["match_type"] == "team":
        totals = {0:0,1:0}
        for p in players:
            totals[p["side"]] += powers[p["id"]]
        if totals[0] > totals[1]:
            winning_side = 0
        elif totals[1] > totals[0]:
            winning_side = 1
        else:
            winning_side = None
        if winning_side is not None:
            s["team_scores"][str(winning_side)] += 1
            won_ids.update(p["id"] for p in players if p["side"] == winning_side)
        outcomes.append({
            "winner":"Mavi takım" if winning_side == 0 else "Kızıl takım" if winning_side == 1 else None,
            "loser":"Kızıl takım" if winning_side == 0 else "Mavi takım" if winning_side == 1 else None,
            "text":("Mavi takım turu kazandı" if winning_side == 0 else "Kızıl takım turu kazandı" if winning_side == 1 else "Takımlar eşit güçte kaldı"),
            "edge":abs(totals[0]-totals[1]), "team_totals":totals
        })
        if max(s["team_scores"].values()) >= 5:
            s["winner"] = "Mavi takım" if s["team_scores"]["0"] > s["team_scores"]["1"] else "Kızıl takım"

    elif s["match_type"] == "tournament":
        ranked = sorted(players, key=lambda p:(powers[p["id"]], random.random()), reverse=True)
        top = powers[ranked[0]["id"]]
        tied = [p for p in ranked if powers[p["id"]] == top]
        champion = random.choice(tied)
        won_ids.add(champion["id"])
        s["scores"][champion["id"]] += 1
        outcomes.append({"winner":champion["id"],"loser":None,"text":champion["name"]+" bu turun lideri oldu","edge":top})
        leaders = [p for p in players if s["scores"][p["id"]] >= 5]
        if leaders:
            s["winner"] = max(leaders, key=lambda p:s["scores"][p["id"]])["name"]

    else:
        a,b = players[0],players[1]
        aid,bid = a["id"],b["id"]
        pa,pb = powers[aid],powers[bid]
        if pa > pb:
            won_ids.add(aid); s["scores"][aid] += 1
            outcomes.append({"winner":aid,"loser":bid,"text":a["name"]+" rakibinin niyetini çözdü","edge":pa-pb})
        elif pb > pa:
            won_ids.add(bid); s["scores"][bid] += 1
            outcomes.append({"winner":bid,"loser":aid,"text":b["name"]+" rakibinin açığını yakaladı","edge":pb-pa})
        else:
            outcomes.append({"winner":None,"loser":None,"text":"İki plan da birbirini okudu; üstünlük kurulamadı","edge":0})
        leaders = [p for p in players if s["scores"][p["id"]] >= 5]
        if leaders:
            s["winner"] = leaders[0]["name"]

    for p in players:
        pid = p["id"]
        _finish_player_round(s,pid,s["plans"].get(pid,"guard"),pid in won_ids)

    s["last_result"] = {
        "round":s["round"], "outcomes":outcomes, "plans":s["plans"].copy(),
        "reactions":s["reactions"].copy(), "labels":{k:ACTIONS[v] for k,v in s["plans"].items()},
        "text":" · ".join(o["text"] for o in outcomes) or "Tur tamamlandı"
    }
    s["round"] += 1
    s["plans"] = {}; s["reactions"] = {}; s["telegraphs"] = {}
    s["phase"] = "plan"
    s["deadline"] = time.time() + 20

def advance(s):
    if s.get("winner") or (s["mode"] == "online" and len(s["players"]) < s["capacity"]):
        return
    now = time.time()
    if s["phase"] == "plan":
        if len(s["plans"]) == s["capacity"]:
            s["phase"] = "react"
            s["deadline"] = now + 8
        elif now > s["deadline"]:
            for p in s["players"]:
                if p["id"] not in s["plans"]:
                    s["plans"][p["id"]] = "guard"
                    s["telegraphs"][p["id"]] = "Süre doldu; savunma pozisyonu aldı."
            s["phase"] = "react"
            s["deadline"] = now + 8
    if s["phase"] == "react" and (len(s["reactions"]) == s["capacity"] or now > s["deadline"]):
        for p in s["players"]:
            s["reactions"].setdefault(p["id"],"brace")
        resolve(s)

def find(gid):
    with con() as db:
        return db.execute("SELECT * FROM games WHERE id=?", (gid or "",)).fetchone()

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/healthz")
def health():
    return jsonify(ok=True, game="FAIR ARENA", version="1.1.0-strategy-core")

@app.post("/api/start")
def start():
    x = request.get_json(silent=True) or {}
    mode, mt = x.get("mode","ai"), x.get("match_type","duel")
    if mode not in ("ai","online") or mt not in MODES:
        return jsonify(error="Geçersiz mod."),400
    if mode == "ai" and mt != "duel":
        return jsonify(error="AI şu anda yalnızca 1'e 1 düelloda kullanılabilir."),400
    pid, gid = uuid.uuid4().hex[:12], uuid.uuid4().hex
    code = str(secrets.randbelow(900000)+100000) if mode == "online" else None
    players = [{"id":pid,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":0}]
    if mode == "ai":
        players.append({"id":"ARENA-AI","name":"ARENA-AI","side":1})
    state = {
        "id":gid,"code":code,"mode":mode,"match_type":mt,"capacity":MODES[mt][1],
        "players":players,"scores":{p["id"]:0 for p in players},"team_scores":{"0":0,"1":0},
        "resources":{p["id"]:{"mana":100,"stamina":100} for p in players},
        "round":1,"plans":{},"reactions":{},"telegraphs":{},"phase":"plan",
        "deadline":time.time()+20,"last_result":None,"winner":None,"history":{},"insight":{}
    }
    with con() as db:
        db.execute("INSERT INTO games VALUES(?,?,?,?)",(gid,code,json.dumps(state),time.time()))
    return jsonify(**public(state,pid))

@app.post("/api/join")
def join():
    x = request.get_json(silent=True) or {}
    pid = uuid.uuid4().hex[:12]
    with con() as db:
        row = db.execute("SELECT * FROM games WHERE code=?",(str(x.get("code","")).strip(),)).fetchone()
        if not row:
            return jsonify(error="Oda bulunamadı."),404
        s = json.loads(row["state"])
        if len(s["players"]) >= s["capacity"] or s["winner"]:
            return jsonify(error="Oda dolu veya kapalı."),409
        if s["match_type"] == "team":
            side = len(s["players"]) % 2
        elif s["match_type"] == "tournament":
            side = len(s["players"])
        else:
            side = 1
        player = {"id":pid,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":side}
        s["players"].append(player)
        s["scores"][pid] = 0
        s["resources"][pid] = {"mana":100,"stamina":100}
        save(db,s)
    return jsonify(**public(s,pid))

@app.get("/api/state/<gid>")
def state(gid):
    pid = request.args.get("player","")
    with con() as db:
        row = db.execute("SELECT * FROM games WHERE id=?",(gid,)).fetchone()
        if not row:
            return jsonify(error="Oyun bulunamadı."),404
        s = json.loads(row["state"])
        if pid not in [p["id"] for p in s["players"]]:
            return jsonify(error="Oyuncu doğrulanamadı."),403
        advance(s); save(db,s)
        return jsonify(**public(s,pid))

@app.post("/api/action")
def action():
    x = request.get_json(silent=True) or {}
    pid, act, gid, kind = x.get("player"), x.get("action"), x.get("game_id"), x.get("kind","plan")
    if kind not in ("plan","react") or (act not in ACTIONS if kind == "plan" else act not in REACTIONS):
        return jsonify(error="Hamle geçersiz."),400
    with con() as db:
        row = db.execute("SELECT * FROM games WHERE id=?",(gid or "",)).fetchone()
        if not row:
            return jsonify(error="Oyun bulunamadı."),404
        s = json.loads(row["state"])
        advance(s)
        if pid not in [p["id"] for p in s["players"]] or s["winner"]:
            return jsonify(error="Hamle yapılamıyor."),409
        if s["mode"] == "online" and len(s["players"]) < s["capacity"]:
            return jsonify(error="Oyuncuların katılması bekleniyor."),409
        if kind == "plan":
            if s["phase"] != "plan" or pid in s["plans"]:
                return jsonify(error="Karar penceresi kapalı veya kararın alındı."),409
            mana = MANA_COST.get(act,0); stamina = STAMINA_COST.get(act,0)
            if s["resources"][pid]["mana"] < mana:
                return jsonify(error="Mana yetersiz. Başka hamle seç."),409
            if s["resources"][pid]["stamina"] < stamina:
                return jsonify(error="Dayanıklılık yetersiz. Daha hafif bir hamle seç."),409
            s["resources"][pid]["mana"] -= mana
            s["resources"][pid]["stamina"] -= stamina
            s["plans"][pid] = act
            s["telegraphs"][pid] = TELEGRAPHS[act]
            if s["mode"] == "ai":
                ai = "ARENA-AI"
                history = s.setdefault("history",{}).setdefault(pid,[])
                last = history[-1] if history else None
                counter_plan = {"quick":"heavy","heavy":"dodge","fire":"ice","ice":"lightning","lightning":"guard","poison":"ice","shadow":"feint","guard":"feint","feint":"quick","parry":"heavy","dodge":"lightning"}
                candidate = counter_plan.get(act,"quick")
                choices = [candidate,candidate,"feint","shadow","parry","lightning"]
                if last == act:
                    choices.extend(["dodge","counter"])
                ai_plan = random.choice([v for v in choices if v in ACTIONS])
                ai_mana = MANA_COST.get(ai_plan,0)
                ai_stamina = STAMINA_COST.get(ai_plan,0)
                if s["resources"][ai]["mana"] < ai_mana or s["resources"][ai]["stamina"] < ai_stamina:
                    ai_plan = "quick"
                    ai_mana = 0
                    ai_stamina = STAMINA_COST["quick"]
                s["resources"][ai]["mana"] -= ai_mana
                s["resources"][ai]["stamina"] = max(0,s["resources"][ai]["stamina"]-ai_stamina)
                s["plans"][ai] = ai_plan
                s["telegraphs"][ai] = TELEGRAPHS[ai_plan]
                s["phase"] = "react"; s["deadline"] = time.time()+8
            advance(s)
        else:
            if s["phase"] != "react" or pid in s["reactions"]:
                return jsonify(error="Karşılık penceresi kapalı veya kararın alındı."),409
            s["reactions"][pid] = act
            if s["mode"] == "ai":
                human = s["plans"].get(pid,"quick")
                best = {"quick":"parry","heavy":"dodge","feint":"brace","fire":"ward","ice":"counter","lightning":"dodge","poison":"ward","shadow":"ward","guard":"counter","parry":"counter","dodge":"brace"}.get(human,"brace")
                s["reactions"]["ARENA-AI"] = best if random.random() < .68 else random.choice(list(REACTIONS))
            advance(s)
        save(db,s)
        return jsonify(**public(s,pid))

init()
if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5001)))
