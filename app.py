import json,os,random,secrets,sqlite3,time,uuid
from flask import Flask,jsonify,render_template,request
app=Flask(__name__)
DB=os.environ.get("DATABASE_PATH",os.path.join(app.instance_path,"fair_arena.db"))
os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
ACTIONS={"quick":"Hızlı saldırı","heavy":"Ağır saldırı","feint":"Sahte hamle","parry":"Parry","dodge":"Sıyrılma","guard":"Kalkan","fire":"Ateş","ice":"Buz","lightning":"Yıldırım","poison":"Zehir","shadow":"Gölge"}
COUNTERS={"quick":["parry","heavy","shadow"],"heavy":["dodge","feint","quick"],"feint":["guard","parry"],"parry":["quick","heavy"],"dodge":["heavy","lightning"],"guard":["quick","fire"],"fire":["ice","dodge"],"ice":["lightning","quick"],"lightning":["guard","fire"],"poison":["guard","parry"],"shadow":["quick","poison"]}
MODES={"duel":("1'e 1 düello",2),"team":("Takım savaşı 2'ye 2",4),"tournament":("4 oyunculu turnuva",4)}
def con():
 d=sqlite3.connect(DB,timeout=15);d.row_factory=sqlite3.Row;return d
def init():
 with con() as d:d.execute("CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,code TEXT UNIQUE,state TEXT NOT NULL,updated REAL NOT NULL)")
def save(d,s):d.execute("UPDATE games SET state=?,updated=? WHERE id=?",(json.dumps(s),time.time(),s["id"]))
def pub(s,p):
 return {"game_id":s["id"],"code":s["code"],"mode":s["mode"],"match_type":s["match_type"],"match_label":MODES[s["match_type"]][0],"capacity":s["capacity"],"you":p,"players":len(s["players"]),"ready":len(s["players"])==s["capacity"],"round":s["round"],"scores":s["scores"],"names":{x["id"]:x["name"] for x in s["players"]},"sides":{x["id"]:x["side"] for x in s["players"]},"side":next(x["side"] for x in s["players"] if x["id"]==p),"your_choice":s["choices"].get(p),"waiting":s["mode"]=="online" and len(s["players"])<s["capacity"],"last_result":s.get("last_result"),"winner":s.get("winner"),"team_scores":s["team_scores"]}
def finish(s):
 ch=s["choices"];pl=s["players"];w=[]
 if s["match_type"]=="team":
  for a in pl:
   for b in pl:
    if a["side"]!=b["side"] and a["id"] in ch and b["id"] in ch and ch[b["id"]] in COUNTERS.get(ch[a["id"]],[]):
     s["team_scores"][str(a["side"])]+=1;w.append(a["name"]+" karşı hamle yaptı");break
   if w:break
  if max(s["team_scores"].values())>=5:s["winner"]="Mavi takım" if s["team_scores"]["0"]>s["team_scores"]["1"] else "Kızıl takım"
 elif s["match_type"]=="tournament":
  for i,a in enumerate(pl):
   b=pl[(i+1)%len(pl)]
   if ch[b["id"]] in COUNTERS.get(ch[a["id"]],[]):
    s["scores"][a["id"]]+=1;w.append(a["name"]+" eşleşmeyi kazandı")
  leaders=[p for p in pl if s["scores"][p["id"]]>=5]
  if leaders:s["winner"]=leaders[0]["name"]
 else:
  a,b=pl[0],pl[1];ca,cb=ch[a["id"]],ch[b["id"]]
  if cb in COUNTERS.get(ca,[]):s["scores"][a["id"]]+=1;w.append(a["name"]+" karşı hamleyle kazandı")
  elif ca in COUNTERS.get(cb,[]):s["scores"][b["id"]]+=1;w.append(b["name"]+" karşı hamleyle kazandı")
  else:w.append("Hamleler birbirini etkisiz bıraktı")
  leaders=[p for p in pl if s["scores"][p["id"]]>=5]
  if leaders:s["winner"]=leaders[0]["name"]
 s["last_result"]={"text":" · ".join(w) or "Tur tamamlandı","choices":ch.copy(),"labels":{k:ACTIONS[v] for k,v in ch.items()}}
 s["round"]+=1;s["choices"]={}
@app.get("/")
def home():return render_template("index.html")
@app.get("/healthz")
def health():return jsonify(ok=True,game="FAIR ARENA",version="0.3.0")
@app.post("/api/start")
def start():
 x=request.get_json(silent=True) or {};mode=x.get("mode","ai");mt=x.get("match_type","duel")
 if mode not in ("ai","online") or mt not in MODES:return jsonify(error="Geçersiz mod."),400
 if mode=="ai" and mt!="duel":return jsonify(error="AI şimdilik 1'e 1 düelloda kullanılabilir."),400
 p=uuid.uuid4().hex[:12];gid=uuid.uuid4().hex;code=str(secrets.randbelow(900000)+100000) if mode=="online" else None
 players=[{"id":p,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":0}];scores={p:0}
 if mode=="ai":players.append({"id":"ARENA-AI","name":"ARENA-AI","side":1});scores["ARENA-AI"]=0
 s={"id":gid,"code":code,"mode":mode,"match_type":mt,"capacity":MODES[mt][1],"players":players,"scores":scores,"team_scores":{"0":0,"1":0},"round":1,"choices":{},"last_result":None,"winner":None}
 with con() as d:d.execute("INSERT INTO games VALUES(?,?,?,?)",(gid,code,json.dumps(s),time.time()))
 return jsonify(**pub(s,p))
@app.post("/api/join")
def join():
 x=request.get_json(silent=True) or {};code=str(x.get("code","")).strip();p=uuid.uuid4().hex[:12]
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE code=?",(code,)).fetchone()
  if not r:return jsonify(error="Oda bulunamadı."),404
  s=json.loads(r["state"])
  if len(s["players"])>=s["capacity"] or s["winner"]:return jsonify(error="Oda dolu veya kapalı."),409
  side=len(s["players"])%2 if s["match_type"]=="team" else 0
  s["players"].append({"id":p,"name":str(x.get("name","Oyuncu"))[:18] or "Oyuncu","side":side});s["scores"][p]=0;save(d,s)
 return jsonify(**pub(s,p))
@app.get("/api/state/<gid>")
def state(gid):
 p=request.args.get("player","")
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE id=?",(gid,)).fetchone()
  if not r:return jsonify(error="Oyun bulunamadı."),404
  s=json.loads(r["state"])
  if p not in [x["id"] for x in s["players"]]:return jsonify(error="Oyuncu doğrulanamadı."),403
  return jsonify(**pub(s,p))
@app.post("/api/action")
def action():
 x=request.get_json(silent=True) or {};gid=x.get("game_id");p=x.get("player");a=x.get("action")
 if a not in ACTIONS:return jsonify(error="Hamle geçersiz."),400
 with con() as d:
  r=d.execute("SELECT * FROM games WHERE id=?",(gid or "",)).fetchone()
  if not r:return jsonify(error="Oyun bulunamadı."),404
  s=json.loads(r["state"])
  if p not in [z["id"] for z in s["players"]] or s["winner"]:return jsonify(error="Hamle yapılamıyor."),409
  if s["mode"]=="online" and len(s["players"])<s["capacity"]:return jsonify(error="Oyuncuların katılması bekleniyor."),409
  if p in s["choices"]:return jsonify(error="Hamleni zaten yaptın."),409
  s["choices"][p]=a
  if s["mode"]=="ai":s["choices"]["ARENA-AI"]=random.choice(list(ACTIONS))
  if len(s["choices"])==s["capacity"]:finish(s)
  save(d,s)
 return jsonify(**pub(s,p))
init()
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5001)))
