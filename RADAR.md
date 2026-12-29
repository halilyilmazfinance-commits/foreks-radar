# İşlem Radarı • Çalıştırma ve denetim

Bot Telegram sinyali üretir. Hesapta emir açmaz. Ürün başına 1 referans lot ve fiyat adımına aşağı yuvarlanan yaklaşık ±500 USD brüt mesafe kullanılır. Referanslar market.py içindedir. Komisyon, kayma, spread ve döviz kuru sonucu değiştirebilir. BIST hisselerinde yüksek hedef mesafesi veya sıfırın altında kalan fiyatlar nedeniyle uygun ürün sayısı düşük kalabilir.

## Seçim

- Günlük üst sınır Türkiye saatiyle 20. Altın 3, gümüş 2, WTI 1, büyük pariteler 3, Nasdaq ve DAX birer, Nasdaq hisseleri 2, BIST 100 hisseleri 4, kripto 1, diğer 2. Yetersiz gruptan kontenjan taşınmaz.
- Hedef döngü 150 saniye. İki turda bir tüm listeler üzerinde 15 dakikalık ön tarama yapılır. Açık seanslar, veri erişimi, süre bütçesi ve GitHub görev sırası gerçekleşen hızı sınırlar. Ek grafiklerde ürünler dönüşümlü incelenir.
- 20 ayrı üründen güncel, puanlanmış kurulum aranır. Şartlı plan sayılmaz. Karşılaştırma evrenine araştırma amaçlı EMA devam senaryoları, kotası dolmuş ürünler ve 70 altı puanlar da girebilir. Yayın listesi bunlardan ayrı oluşturulur. Uygun ürün başına en iyi tek aday son kontrole girer. Her turda en fazla bir sinyal gönderilir.
- Önceki puan ve 70 eşiği korunur. Hedefin 20, 60 ve 120 günlük tipik hareketle uyumu, stop mesafesi, güçlü bariyer, anormal hareket, hacim ve işlem maliyeti denetlenir. Geçmiş eksikse ölçülemeyen etken puan kazandırmaz. NASDAQ ve DAX için yakın zamanlı ve yakın fiyatlı endeks CFD spreadi yalnızca maliyet tahmininde kullanılır. Fiyat ve mumlar nakit endekse aittir.
- Aynı üründe açık işlem tekrarlanmaz. TP sonrası ilk sinyalden en az bir saat, diğer durumlarda iki saat, SL sonrasında kapanıştan en az üç saat beklenir. Hisselerde aynı yönde ikinci slot için en az 50 ortak getiri ve 0,4 altında mutlak korelasyon aranır.
- Haber bağlamı ve türev ölçümleri erişimle sınırlıdır. KAP ve OPEC haberleri dizin üzerinden izlenir. Yabancı akışı, jeopolitik gelişmeler ve sanayi talebi için başlıklar yalnızca bağlam sağlar. Kripto fonlaması ve açık pozisyon Binance, seçili tasfiye örnekleri OKX, BTC payı CoinGecko kaynağından alınır. Veriler piyasanın tamamını temsil etmez.

## Gizli rapor

Güncel depo kopyasında radar.env ile RADAR_TOKEN değerini yerel ortamda sağladıktan sonra python panel6.py çalıştırılır. Terminaldeki geçici yerel adres tarayıcıda açılır. Adres her açılışta yenilenir. Veriler radar.enc içinde şifreli saklanır, panel bellekte oluşturulur. Anahtarı, adresi ve açık raporu paylaşmayın. Yönetici raporu işlem grubuna gönderilmez.

## Ölçüm

annual.enc şifreli geçmiş karşılaştırmadır. annual.py dizin bitiş sonuç komutu ile yeniden hesaplanabilir. Dizin her sembol için uzantısız, zaman sıralı JSON dizileri içerir. Her satır UTC saniye, açılış, yüksek, düşük, kapanış, hacim içerir. Bitiş tarihi 2026-12-29 hariçtir. Veri Yahoo Finance 2 yıllık saatlik grafiklerinden alınmıştır. İleriye bakmadan kapanan 150 bar ve geçmiş dönüşüm kurları kullanılır. Son %40 ayrı gösterilir. Güncel sembol seçimi geçmiş üyeliği yansıtmayabilir. Altın ve gümüş için tam yıllık saatlik seri yoktur.

Karşılaştırma yalnızca H1 teknik alt kümesini, 12 saatlik vade ve modellenmiş maliyeti kapsar. Geçmiş anlık haber, gerçek spread, alt zaman dilimi teyitleri, tam yayın sıralaması veya portföy kotaları yeniden oluşturulmaz. Aynı mumda iki seviyenin görülmesi ve seans boşlukları belirsiz sayılır. Bütün deneyler, mevcut puan ve alternatif puan birbiriyle örtüşebilir. Sonuçları toplamayın. Yeni modelin yayın yetkisi yoktur. 500 fiyatlanmış sanal işlem, 30 günlük canlı gözlem, pozitif ortalama ve en az 1,30 kâr faktörü gözden geçirilmeden geçiş önerilmez.

## İşletim

python -m unittest ile çevrimdışı kontrolleri çalıştırın. scan_loop.sh aynı işte iki ardışık çalışma hatasının ardından teslim veya durum değişikliği olmadığında doğrulanmış önceki kodu geçici dizinde test edip kullanır. Ana dal ve şifreli kayıt geri sarılmaz. İlk kurulum veya test aşamasında durma bu korumanın dışındadır. Belirsiz Telegram teslimi otomatik tekrarlanmaz.
