import json,os,random,secrets,sqlite3,time,uuid
from flask import Flask,jsonify,render_template,request
app=Flask(__name__)
DB=os.environ.get("DATABASE_PATH",os.path.join(app.instance_path,"fair_arena.db"))
os.makedirs(os.path.dirname(DB) or ".",exist_ok=True)
ACTIONS={"quick":"Hızlı saldırı","heavy":"Ağır saldırı","feint":"Sahte hamle","parry":"Parry","dodge":"Sıyrılma","guard":"Kalkan","fire":"Ateş","ice":"Buz","lightning":"Yıldırım","poison":"Zehir","shadow":"Gölge"}
REACTIONS={"parry":"Savuştur","dodge":"Kaçın","counter":"Karşı saldırı","ward":"Büyü boz","brace":"Darbeyi karşıla"}
MODES={"duel":("1'e 1 düello",2),"team":("Takım savaşı 2'ye 2",4),"tournament":("4 oyunculu turnuva",4)}
COUNTERS={"quick":{"parry":2,"dodge":-1},"heavy":{"dodge":2,"counter":1},"feint":{"brace":2,"parry":-1},"parry":{"quick":2,"heavy":-1},"dodge":{"heavy":2,"lightning":-1},"guard":{"quick":1,"fire":-1},"fire":{"ice":2,"dodge":-1},"ice":{"lightning":1,"quick":-1},"lightning":{"guard":2,"dodge":1},"poison":{"brace":1,"ward":2},"shadow":{"quick":1,"ward":2}}
TELEGRAPHS={"quick":"Silahı kısa bir an öne kayıyor; hız mı, tuzak mı?","heavy":"Ağırlık merkezini değiştiriyor; güçlü bir hamle hazırlıyor olabilir.","feint":"Bakışları ve omuzları farklı yönleri işaret ediyor.","parry":"Savunma çizgisini daraltıyor; karşılık kolluyor.","dodge":"Bir ayağı zeminden hafifçe ayrılıyor; konum değiştirebilir.","guard":"Savunma alanında enerji yoğunlaşıyor.","fire":"Havada ani bir ısı dalgası beliriyor.","ice":"Zeminde ince bir kırağı yayılıyor.","lightning":"Metal yüzeylerde kısa elektrik atlamaları görülüyor.","poison":"Karakterin çevresinde belirsiz bir sis dolaşıyor.","shadow":"Işık kısa süreliğine bükülüyor; gerçek konumu belirsiz."}
def con():
 d=sqlite3.connect(DB,timeout=15);d.row_factory=sqlite3.Row;return d
def init():
 with con() as d:d.execute("CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,code TEXT UNIQUE,state TEXT NOT NULL,updated REAL NOT NULL)")
def save(d,s):d.execute("UPDATE games SET state=?,updated=? WHERE id=?",(json.dumps(s),time.time(),s["id"]))
def public(s,p):
 own=next(x for x in s["players"] if x["id"]==p);op=[x for x in s["players"] if x["id"]!=p]
 return {"game_id":s["id"],"code":s["code"],"mode":s["mode"],"match_type":s["match_type"],"match_label":MODES[s["match_type"]][0],"capacity":s["capacity"],"you":p,"players":len(s["players"]),"ready":len(s["players"])==s["capacity"],"round":s["round"],"scores":s["scores"],"names":{x["id"]:x["name"] for x in s["players"]},"sides":{x["id"]:x["side"] for x in s["players"]},"side":own["side"],"phase":s["phase"],"your_plan":s["plans"].get(p),"your_reaction":s["reactions"].get(p),"telegraphs":{k:v for k,v in s["telegraphs"].items() if k!=p},"opponents":[{"id":x["id"],"name":x["name"],"side":x["side"]} for x in op],"waiting":s["mode"]=="online" and len(s["players"])<s["capacity"],"last_result":s.get("last_result"),"winner":s.get("winner"),"team_scores":s["team_scores"],"resources":s["resources"].get(p,{"mana":100,"stamina":100}),"insight":s.get("insight",{}).get(p,0),"deadline":s.get("deadline")}
def resolve(s):
 outcomes=[];players=s["players"]
 for a in players:
  for b in players:
   if a["side"]==b["side"] or a["id"] not in s["plans"] or b["id"] not in s["plans"]:continue
   aid,bid=a["id"],b["id"];aa,bb=s["plans"][aid],s["plans"][bid]
   ra=s["reactions"].get(aid,"brace");rb=s["reactions"].get(bid,"brace")
   # Read, bait and counter: the reaction is judged against the opponent's revealed intent.
   va=COUNTERS.get(aa,{}).get(rb,0);vb=COUNTERS.get(bb,{}).get(ra,0)
   base={"quick":2,"heavy":4,"feint":1,"parry":1,"dodge":1,"guard":1,"fire":3,"ice":2,"lightning":3,"poison":2,"shadow":3}
   va+=base.get(aa,1);vb+=base.get(bb,1)
   if aa=="feint" and rb in ("parry","brace"):va+=2
   if bb=="feint" and ra in ("parry","brace"):vb+=2
   if aa=="shadow" and rb=="counter":va+=2
   if bb=="shadow" and ra=="counter":vb+=2
   if aa=="ice" and bb=="lightning":va+=1
   if bb=="ice" and aa=="lightning":vb+=1
   if aa=="fire" and rb=="ward":va-=2
   if bb=="fire" and ra=="ward":vb-=2
   if s["resources"][aid]["stamina"]<15:va-=2
   if s["resources"][bid]["stamina"]<15:vb-=2
   # Repeated patterns become readable. The insight meter rewards varied play.
   hist=s.setdefault("history",{})
   ah=hist.setdefault(aid,[]);bh=hist.setdefault(bid,[])
   if len(ah)>=2 and ah[-1]==aa and ah[-2]==aa:vb+=1
   if len(bh)>=2 and bh[-1]==bb and bh[-2]==bb:va+=1
   if va>vb:outcomes.append({"winner":aid,"loser":bid,"text":a["name"]+" rakibinin niyetini çözdü","edge":va-vb})
   elif vb>va:outcomes.append({"winner":bid,"loser":aid,"text":b["name"]+" rakibinin açığını yakaladı","edge":vb-va})
   else:outcomes.append({"winner":None,"loser":None,"text":"İki plan da birbirini okudu; üstünlük kurulamadı","edge":0})
 for p in players:
  pid=p["id"];plan=s["plans"].get(pid,"guard");res=s["resources"][pid]
  mana_cost={"fire":22,"ice":18,"lightning":20,"poison":16,"shadow":18}.get(plan,0)
  stamina_cost={"quick":8,"heavy":24,"feint":10,"counter":12}.get(plan,0)
  res["mana"]=max(0,min(100,res["mana"]+14))
  res["stamina"]=max(0,min(100,res["stamina"]+16))
  s.setdefault("history",{}).setdefault(pid,[]).append(plan)
  s["history"][pid]=s["history"][pid][-5:]
  s.setdefault("insight",{})[pid]=min(5,s.get("insight",{}).get(pid,0)+(1 if any(o["winner"]==pid for o in outcomes) else 0))
 s["last_result"]={"round":s["round"],"outcomes":outcomes,"plans":s["plans"].copy(),"reactions":s["reactions"].copy(),"labels":{k:ACTIONS[v] for k,v in s["plans"].items()},"text":" · ".join(o["text"] for o in outcomes) or "Tur tamamlandı"}
 for o in outcomes:
  if o["winner"]:s["scores"][o["winner"]]+=1
 if s["match_type"]=="team":
  for p in players:s["team_scores"][str(p["side"])]=sum(s["scores"][x["id"]] for x in players if x["side"]==p["side"])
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
 s={"id":gid,"code":code,"mode":mode,"match_type":mt,"capacity":MODES[mt][1],"players":players,"scores":{z["id"]:0 for z in players},"team_scores":{"0":0,"1":0},"resources":{z["id"]:{"mana":100,"stamina":100} for z in players},"round":1,"plans":{},"reactions":{},"telegraphs":{},"phase":"plan","deadline":time.time()+20,"last_result":None,"winner":None,"history":{},"insight":{}}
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
   stamina_cost={"quick":8,"heavy":24,"feint":10}.get(a,0)
   if s["resources"][p]["mana"]<cost:return jsonify(error="Mana yetersiz. Başka hamle seç."),409
   if s["resources"][p]["stamina"]<stamina_cost:return jsonify(error="Dayanıklılık yetersiz. Daha hafif bir hamle seç."),409
   s["resources"][p]["mana"]-=cost;s["resources"][p]["stamina"]-=stamina_cost
   s["plans"][p]=a;s["telegraphs"][p]=TELEGRAPHS[a]
   if s["mode"]=="ai":
    ai="ARENA-AI";hist=s.setdefault("history",{}).setdefault(p,[]);last=hist[-1] if hist else None
    counters={"quick":"heavy","heavy":"dodge","fire":"ice","ice":"lightning","lightning":"guard","poison":"ice","shadow":"feint","guard":"feint","feint":"quick","parry":"heavy","dodge":"lightning"}
    candidates=[counters.get(last,"quick"),"feint","shadow","parry","lightning"]
    s["plans"][ai]=random.choice(candidates);s["telegraphs"][ai]=TELEGRAPHS[s["plans"][ai]]
    s["phase"]="react";s["deadline"]=time.time()+8
   advance(s)
  else:
   if s["phase"]!="react" or p in s["reactions"]:return jsonify(error="Karşılık penceresi kapalı veya kararın alındı."),409
   s["reactions"][p]=a
   if s["mode"]=="ai":
    human=s["plans"].get(p,"quick");best={"quick":"parry","heavy":"dodge","feint":"brace","fire":"ward","ice":"counter","lightning":"dodge","poison":"ward","shadow":"ward","guard":"counter","parry":"counter","dodge":"brace"}.get(human,"brace")
    s["reactions"]["ARENA-AI"]=best if random.random()<0.72 else random.choice(list(REACTIONS))
   advance(s)
  save(d,s);return jsonify(**public(s,p))
init()
if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5001)))
