import json,os,random,secrets,sqlite3,time,uuid
from flask import Flask,jsonify,render_template,request
app=Flask(__name__)
DB=os.environ.get("DATABASE_PATH",os.path.join(app.instance_path,"fair_arena.db"))
os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
ACTIONS={"quick":"Hızlı saldırı","heavy":"Ağır saldırı","feint":"Sahte hamle","parry":"Parry","dodge":"Sıyrılma","guard":"Kalkan","fire":"Ateş","ice":"Buz","lightning":"Yıldırım","poison":"Zehir","shadow":"Gölge"}
REACTIONS={"parry":"Savuştur","dodge":"Kaçın","counter":"Karşı saldırı","ward":"Büyü boz","brace":"Darbeyi karşıla"}
MODES={"duel":("1'e 1 düello",2),"team":("Takım savaşı 2'ye 2",4),"tournament":("4 oyunculu turnuva",4)}
COUNTERS={"quick":{"parry":2,"dodge":-1},"heavy":{"dodge":2,"counter":1},"feint":{"brace":2,"parry":-1},"parry":{"quick":2,"heavy":-1},"dodge":{"heavy":2,"lightning":-1},"guard":{"quick":1,"fire":-1},"fire":{"ice":2,"dodge":-1},"ice":{"lightning":1,"quick":-1},"lightning":{"guard":2,"dodge":1},"poison":{"brace":1,"ward":2},"shadow":{"quick":1,"ward":2}}
TELEGRAPHS={"quick":"Hızlı bir hamle için öne eğiliyor","heavy":"Silahını güçlü bir vuruş için kaldırıyor","feint":"Dikkatini dağıtacak bir hareket yapıyor","parry":"Savunma pozisyonu alıyor","dodge":"Ağırlığını yana veriyor","guard":"Kalkanını hazırlıyor","fire":"Avuçlarında sıcak bir ışık beliriyor","ice":"Etrafında soğuk bir sis oluşuyor","lightning":"Silahında elektrik kıvılcımları beliriyor","poison":"Zehirli bir aura yükseliyor","shadow":"Etrafındaki gölgeler yoğunlaşıyor"}
def con():
 d=sqlite3.connect(DB,timeout=15);d.row_factory=sqlite3.Row;return d
def init():
 with con() as d:d.execute("CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,code TEXT UNIQUE,state TEXT NOT NULL,updated REAL NOT NULL)")
def save(d,s):d.execute("UPDATE games SET state=?,updated=? WHERE id=?",(json.dumps(s),time.time(),s["id"]))
def public(s,p):
 own=next(x for x in s["players"] if x["id"]==p);op=[x for x in s["players"] if x["id"]!=p]
 revealed=s.get("last_result") or {}
 return {"game_id":s["id"],"code":s["code"],"mode":s["mode"],"match_type":s["match_type"],"match_label":MODES[s["match_type"]][0],"capacity":s["capacity"],"you":p,"players":len(s["players"]),"ready":len(s["players"])==s["capacity"],"round":s["round"],"scores":s["scores"],"names":{x["id"]:x["name"] for x in s["players"]},"sides":{x["id"]:x["side"] for x in s["players"]},"side":own["side"],"phase":s["phase"],"your_plan":s["plans"].get(p),"your_reaction":s["reactions"].get(p),"telegraphs":{k:v for k,v in s["telegraphs"].items() if k!=p},"opponents":[{"id":x["id"],"name":x["name"],"side":x["side"]} for x in op],"waiting":s["mode"]=="online" and len(s["players"])<s["capacity"],"last_result":revealed,"winner":s.get("winner"),"team_scores":s["team_scores"],"resources":s["resources"].get(p,{"mana":100,"stamina":100}),"deadline":s.get("deadline")}
def resolve(s):
 outcomes=[];players=s["players"]
 for a in players:
  for b in players:
   if a["side"]==b["side"] or a["id"] not in s["plans"] or b["id"] not in s["plans"]:continue
   aa,bb=s["plans"][a["id"]],s["plans"][b["id"]]
   ra=s["reactions"].get(a["id"],"brace");rb=s["reactions"].get(b["id"],"brace")
   va=COUNTERS.get(aa,{}).get(rb,0);vb=COUNTERS.get(bb,{}).get(ra,0)
   # elemental matchups and resource-aware damage
   if aa=="fire" and bb=="ice":va+=1
   if bb=="fire" and aa=="ice":vb+=1
   if aa=="poison":va+=1
   if bb=="poison":vb+=1
   if aa=="heavy" and s["resources"][a["id"]]["stamina"]<20:va-=1
   if bb=="heavy" and s["resources"][b["id"]]["stamina"]<20:vb-=1
   if va>vb:outcomes.append({"winner":a["id"],"loser":b["id"],"text":a["name"]+" doğru karşılığı buldu"})
   elif vb>va:outcomes.append({"winner":b["id"],"loser":a["id"],"text":b["name"]+" rakibinin açığını yakaladı"})
   else:outcomes.append({"winner":None,"loser":None,"text":"Hamleler çarpıştı; net üstünlük yok"})
 for p in players:
  plan=s["plans"].get(p["id"],"guard");res=s["resources"][p["id"]]
  cost={"heavy":24,"fire":22,"ice":18,"lightning":20,"poison":16,"shadow":18}.get(plan,8)
  res["mana"]=min(100,res["mana"]+12-(cost if plan in ("fire","ice","lightning","poison","shadow") else 0))
  res["stamina"]=min(100,res["stamina"]+15-(cost if plan in ("quick","heavy") else 0))
  res["mana"]=max(0,res["mana"]);res["stamina"]=max(0,res["stamina"])
 s["last_result"]={"round":s["round"],"outcomes":outcomes,"plans":s["plans"].copy(),"reactions":s["reactions"].copy(),"labels":{k:ACTIONS[v] for k,v in s["plans"].items()},"text":" · ".join(o["text"] for o in outcomes) or "Tur tamamlandı"}
 for o in outcomes:
  if o["winner"]:s["scores"][o["winner"]]+=1
 if s["match_type"]=="team":
  for p in players:
   s["team_scores"][str(p["side"])]=sum(s["scores"][x["id"]] for x in players if x["side"]==p["side"])
  if max(s["team_scores"].values())>=5:s["winner"]="Mavi takım" if s["team_scores"]["0"]>s["team_scores"]["1"] else "Kızıl takım"
 else:
  leaders=[p for p in players if s["scores"][p["id"]]>=5]
  if leaders:s["winner"]=leaders[0]["name"]
 s["round"]+=1;s["plans"]={};s["reactions"]={};s["telegraphs"]={};s["phase"]="plan";s["deadline"]=time.time()+20
def advance(s):
 if s["phase"]=="plan" and len(s["plans"])==s["capacity"]:
  s["phase"]="react";s["deadline"]=time.time()+8
 elif s["phase"]=="react" and (len(s["reactions"])==s["capacity"] or time.time()>s["deadline"]):
  for p in s["players"]:s["reactions"].setdefault(p["id"],"brace")
  resolve(s)
def find(gid):
 with con() as d:return d.execute("SELECT * FROM games WHERE id=?",(gid or "",)).fetchone()
@app.get("/")
def home():return render_template("index.html")
@app.get("/healthz")
def health():return jsonify(ok=True,game="FAIR ARENA",version="1.0.0-adaptive-combat")
@app.post("/api/start")
def start():
 x=request.get_json(silent=True) or {};mode=x.get("mode","ai");mt=x.get("match_type","duel")
 if mode not in ("ai","online") or mt not in MODES:return jsonify(error="Geçersiz mod."),400
 if mode=="ai" and mt!="duel":return jsonify(error="AI şimdilik 1'e 1 düelloda kullanılabilir."),400
 p=uuid.uuid4().hex[:12];gid=uuid.uuid4().hex;code=str(secrets.randbelow(900000)+100000) if mode=="online" else None
 players=[{"id":p,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":0}]
 if mode=="ai":players.append({"id":"ARENA-AI","name":"ARENA-AI","side":1})
 s={"id":gid,"code":code,"mode":mode,"match_type":mt,"capacity":MODES[mt][1],"players":players,"scores":{z["id"]:0 for z in players},"team_scores":{"0":0,"1":0},"resources":{z["id"]:{"mana":100,"stamina":100} for z in players},"round":1,"plans":{},"reactions":{},"telegraphs":{},"phase":"plan","deadline":time.time()+20,"last_result":None,"winner":None}
 with con() as d:d.execute("INSERT INTO games VALUES(?,?,?,?)",(gid,code,json.dumps(s),time.time()))
 return jsonify(**public(s,p))
@app.post("/api/join")
def join():
 x=request.get_json(silent=True) or {};p=uuid.uuid4().hex[:12]
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE code=?",(str(x.get("code","")).strip(),)).fetchone()
  if not r:return jsonify(error="Oda bulunamadı."),404
  s=json.loads(r["state"])
  if len(s["players"])>=s["capacity"] or s["winner"]:return jsonify(error="Oda dolu veya kapalı."),409
  side=len(s["players"])%2 if s["match_type"]=="team" else 0
  z={"id":p,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":side};s["players"].append(z);s["scores"][p]=0;s["resources"][p]={"mana":100,"stamina":100};save(d,s)
 return jsonify(**public(s,p))
@app.get("/api/state/<gid>")
def state(gid):
 p=request.args.get("player","")
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE id=?",(gid,)).fetchone()
  if not r:return jsonify(error="Oyun bulunamadı."),404
  s=json.loads(r["state"])
  if p not in [x["id"] for x in s["players"]]:return jsonify(error="Oyuncu doğrulanamadı."),403
  advance(s);save(d,s);return jsonify(**public(s,p))
@app.post("/api/action")
def action():
 x=request.get_json(silent=True) or {};p=x.get("player");a=x.get("action");gid=x.get("game_id");kind=x.get("kind","plan")
 if kind not in ("plan","react") or (a not in ACTIONS if kind=="plan" else a not in REACTIONS):return jsonify(error="Hamle geçersiz."),400
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE id=?",(gid or "",)).fetchone()
  if not r:return jsonify(error="Oyun bulunamadı."),404
  s=json.loads(r["state"]);advance(s)
  if p not in [z["id"] for z in s["players"]] or s["winner"]:return jsonify(error="Hamle yapılamıyor."),409
  if s["mode"]=="online" and len(s["players"])<s["capacity"]:return jsonify(error="Oyuncuların katılması bekleniyor."),409
  if kind=="plan":
   if s["phase"]!="plan" or p in s["plans"]:return jsonify(error="Karar penceresi kapalı veya kararın alındı."),409
   cost={"fire":22,"ice":18,"lightning":20,"poison":16,"shadow":18}.get(a,0)
   if s["resources"][p]["mana"]<cost:return jsonify(error="Mana yetersiz. Başka hamle seç."),409
   s["plans"][p]=a;s["telegraphs"][p]=TELEGRAPHS[a]
   if s["mode"]=="ai":
    ai="ARENA-AI";s["plans"][ai]=random.choice(list(ACTIONS));s["telegraphs"][ai]=TELEGRAPHS[s["plans"][ai]]
    s["phase"]="react";s["deadline"]=time.time()+8
   advance(s)
  else:
   if s["phase"]!="react" or p in s["reactions"]:return jsonify(error="Karşılık penceresi kapalı veya kararın alındı."),409
   s["reactions"][p]=a
   if s["mode"]=="ai":s["reactions"]["ARENA-AI"]=random.choice(list(REACTIONS))
   advance(s)
  save(d,s);return jsonify(**public(s,p))
init()
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5001)))
