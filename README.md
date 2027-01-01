# FAIR ARENA — Adaptive Mind Combat

Mobil uyumlu Flask + Three.js tabanlı fantastik arena prototipi. Projenin hedefi; gizli plan, blöf, telegraph, karşı hamle ve eş zamanlı çözümlemeyi animasyonlu 3D savaş alanıyla birleştirmektir.

## Mevcut oyun akışı
1. Oyuncular aynı anda gizli saldırı, savunma veya büyü planı seçer.
2. Rakibe planın kendisi değil, yanıltıcı olabilen bir hazırlık/telegraph ipucu gösterilir.
3. Karşılık penceresinde oyuncu savuşturma, kaçınma, karşı saldırı, büyü bozma veya darbeyi karşılama seçer.
4. Sunucu iki tarafın plan ve karşılıklarını birlikte değerlendirir.
5. Mana, dayanıklılık ve içgörü güncellenir; tekrar eden hamleler okunabilir hâle gelir.

## Oyun modları
- 1v1: Yapay zekâya karşı veya çevrim içi oda koduyla.
- 2v2: Takımların toplam taktik gücü tur başına bir kez karşılaştırılır; aynı oyuncu bir turda birden fazla skor üretemez.
- 4 oyunculu serbest turnuva: Her tur en yüksek taktik gücü alan oyuncu puan kazanır; beş puana ilk ulaşan maçı kazanır.

## Savaş seçenekleri
- Planlar: hızlı saldırı, ağır saldırı, sahte hamle, savuşturma, sıyrılma, kalkan, ateş, buz, yıldırım, zehir, gölge.
- Karşılıklar: savuştur, kaçın, karşı saldırı, büyü boz, darbeyi karşıla.
- Kaynaklar: mana, dayanıklılık, içgörü.
- Plan ve karşılık aşamaları için süre sınırı vardır; süresi dolan oyuncu güvenli varsayılan savunmaya geçer.

## Görsel motor
- Three.js WebGL sahnesi ve GLB karakter varlıkları.
- GLTFLoader ile rigged modeller, AnimationMixer ile animasyon klipleri ve efektler.
- Model dosyaları: `static/models/KnightCaptain.glb`, `static/models/Priestess.glb`.
- Üçüncü taraf modellerin lisans bilgisi `static/models/ASSET_LICENSE.txt` dosyasındadır.
- Gerçekçi/anime kalitesinde özgün karakter üretimi ve daha kapsamlı animasyonlar sonraki içerik aşamasıdır.

## Çalıştırma
```bash
pip install -r requirements.txt
python app.py
```

## Abasthan
- Build: `pip install -r requirements.txt`
- Start: `python app.py`
- Kalıcı SQLite verisi için `DATABASE_PATH` ortam değişkenini kalıcı diske yönlendirin.
- Sağlık kontrolü: `/healthz`

## Henüz tamamlanmayanlar
- Gerçek karakter sınıfları, yetenek ağaçları, pasif beceriler ve taktik kart desteleri.
- Can/hasar, durum etkileri, bekleme süreleri ve konum/mesafe kuralları.
- Daha gelişmiş, oyuncu alışkanlıklarını modelleyen yapay zekâ.
- Hesap, kimlik doğrulama, eşleştirme, bağlantı kopmasından geri dönme ve üretim seviyesinde anti-cheat.
- Ek karakterler, arena çeşitleri, kaliteli özel animasyonlar ve mobil performans optimizasyonu.

Bu sürüm stratejik çekirdeğin prototipidir; tam teşekküllü çevrim içi oyun veya bitmiş 3D ürün olarak değerlendirilmemelidir.
