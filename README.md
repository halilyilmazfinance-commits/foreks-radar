# Foreks Radar

Telegram için otomatik piyasa senaryoları. Aracı kurum terminaline bağlanmaz, emir vermez. İlk aşama yalnız Telegram içindir. Kâr veya günlük sinyal garantisi yoktur.

![Örnek veri](ornek.png)

## Çalışma

GitHub Actions, standart Ubuntu çalıştırıcısında yaklaşık 10 dakikada bir kısa tarama başlatır. Zamanlama yoğunluğa göre gecikebilir. Actions → Foreks Radar → Run workflow ile elle de çalıştırılabilir. Durdurmak için Disable workflow seçin. Hesap anahtarı ve hedef yalnızca RADAR_TOKEN ve RADAR_CHAT depo sırlarına yazılır. Herkese açık dosyalara eklemeyin. Şifreli radar.enc, örnekleri ve son sinyalleri saklar. Bot anahtarını değiştirmeden önce durum dosyasını yeni anahtarla yeniden şifreleyin. Çözme başarısız olursa sistem boş kayıtla devam etmez.

Yerel deneme için Python 3.12, pip install -r requirements.txt, python -m unittest ve python radar.py kullanılır. Deneme tek taramadır. Aynı hedefi iki yerden çalıştırmayın. Bot ayarlarında ikinci aşama kapalıdır.

## Fiyat ve zaman

- Gold API üzerinden XAU, XAG, XPD ve XPT için gözlenen spot fiyatlar birikir. Kısa vadede en az 100 farklı tamamlanmış 15 dakikalık mum gerekir. Aradaki fiyat hareketleri kaçabilir. Uzun vadelerde yeterli tarihçe olmadan sinyal verilmez.
- Diğer ürünler dönüşümlü olarak Yahoo Finance grafik akışından izlenir. Veri sağlayıcı erişimi ve yayın hakları kullanıcı tarafından kontrol edilmelidir. CL=F, BZ=F ve NG=F gibi semboller vadeli kontrat referanslarıdır. Endeks ve hisse listeleri sabittir. Fiyatlar işlem yapılabilir kotasyon garantisi taşımaz. Gecikmesi 5 dakikayı aşan fiyatla yeni sinyal açılmaz. Bazı piyasalar sürekli gecikmeli olduğu için hiç sinyal üretmeyebilir.
- 1 örnek lot, gerçek aracı kurum sözleşmesi değildir. Çarpan ve veri kaynağı ilk mesajda gösterilir. FX 100.000 birim, altın 100 ons, gümüş 5.000 ons, petrol 1.000 varil, hisse 100 adet. Ayrıntı market.py içindedir. Model giriş kurunu sabit tutar. Spread, komisyon, kayma ve swap hariçtir.
- En az iki güncel haber akışı ve ilgili başlık kontrolü, EMA 20/50, 20 mumluk kırılım, RSI, ATR ve varsa hacim değerlendirilir. Hacim yoksa katsayı nötrdür. 500 USD brüt hedef ve risk, ATR sınırına uydurulur. Bu nedenle tutarlar çok farklı olabilir.
- Kısa 1–12 saat (13), orta 1–5 gün (5), uzun 1–4 hafta veya 3 ya da 6 takvim ayı (toplam 2). Türkiye günü başına en fazla 20 yeni sinyal. En az 20 dakika ara verilir.
- Sadece TP yanıtlanır. SL, belirsiz ve süresi dolan sonuçlar sessizdir. Her iki seviyeye tek mumda dokunulmuşsa kazanç yazılmaz. Örneklenen fiyatlar ve eksik mumlar nedeniyle sonuçlar gerçek işlem performansı değildir. Teslimi doğrulanamayan kayıt yeni gönderimleri durdurur.

Yatırım tavsiyesi değildir.
