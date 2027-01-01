# FAIR ARENA BETA 0.1

Hafif, mobil uyumlu Flask oyunu. Ağır görsel dosyaları veya JavaScript kütüphaneleri kullanmaz.

## Çalıştırma
`pip install -r requirements.txt`
`python app.py`

Varsayılan adres: `http://127.0.0.1:5001`

## Modlar
- AI: Sunucu tarafında rastgele hamle yapan rakip.
- Online: 6 haneli oda koduyla iki oyunculu, tur bazlı maç.

## Dağıtım
Build: `pip install -r requirements.txt`
Start: `python app.py`
Port: `PORT` ortam değişkeni; varsayılan 5001.
Kalıcı SQLite kayıtları için `DATABASE_PATH` değişkenini kalıcı diskteki bir dosyaya yönlendirin.
