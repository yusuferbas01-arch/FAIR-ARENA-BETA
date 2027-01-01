# FAIR ARENA – Adaptive Mind Combat
Mobil uyumlu Flask tabanlı rekabetçi anime arena prototipi.
## Savaş sistemi
- Aynı anda gizli plan seçimi; rakibin hamlesi gizli kalır.
- Görünür telegraph ipuçları: duruş, element enerjisi ve hazırlık hareketi.
- Ayrı karşılık penceresi: savuştur, kaçın, karşı saldırı, büyü boz veya darbeyi karşıla.
- Hamle/reaksiyon eşleşmeleri, element avantajları, mana ve dayanıklılık yönetimi.
- 1v1 AI ve online; 2v2 ve 4 kişilik turnuva odaları.
- Sonuçlar iki tarafın plan ve karşılıklarının birlikte çözülmesiyle hesaplanır.
## Çalıştırma
pip install -r requirements.txt
python app.py
## Abasthan
Build: pip install -r requirements.txt
Start: python app.py
Kalıcı SQLite için DATABASE_PATH değerini kalıcı diske yönlendirin.
## Sınırlar
Bu sürüm gerçek 3D değildir; mevcut CSS arena görsellerini kullanır. Gerçek zamanlı fizik/konum hareketi, GLB karakter modelleri ve gelişmiş animasyonlar sonraki motor aşamasıdır. Online savaş fazları polling ile senkronize edilir; production anti-cheat/auth henüz yoktur.
