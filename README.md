# FAIR ARENA BETA 0.3
Mobil uyumlu Flask taktik arena prototipi.
- Hibrit tur bazlı karar ve karşı hamle sistemi.
- CSS ile çizilmiş izometrik hissiyatlı arena ve savaşçılar.
- 11 hamle: hızlı/ağır saldırı, sahte hamle, parry, sıyrılma, kalkan, ateş, buz, yıldırım, zehir, gölge.
- AI'ya karşı 1'e 1; online 1'e 1, 2'ye 2 takım ve 4 kişilik turnuva odaları.
- Oda koduyla katılım, ilk 5 puan kazanır.
## Çalıştırma
pip install -r requirements.txt
python app.py
## Abasthan
Build: pip install -r requirements.txt
Start: python app.py
PORT ortam değişkeni kullanılır. Kalıcı SQLite için DATABASE_PATH değerini kalıcı diske yönlendirin.
Bu beta 3D motor kullanmaz; arena görselleri CSS ile çizilir.