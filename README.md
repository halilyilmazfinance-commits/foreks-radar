# Foreks Radar

MT5 terminalinden fiyat okuyan, sinyal senaryolarını Telegram’a ileten bağımsız Windows uygulaması. Gerçek emir açmaz. İlk aşamada yalnız Telegram kullanılır. Ücretli veri API’si, dil modeli veya GitHub Actions çalıştırmaz. İşlem başarısı doğrulanmadı.

![Yapay veriden oluşturulmuş örnek](ornek.png)

## Kurulum

1. GitHub’da **Code → Download ZIP** ile indirin. Arşivi yazma izniniz olan ayrı bir klasöre çıkarın. Windows x64, Python 3.12 x64 (py başlatıcısıyla) ve MT5 Terminal gereklidir. Terminalde USD bazlı demo hesabını açın. Otomatik işlem izni gerekmez. Terminal, PC ve internet sürekli açık kalmalıdır. Bilgisayar kapalıyken çalışması için ayrı Windows sunucusu gerekir.
2. **kur.cmd** sanal ortam kurar, testleri çalıştırır ve yerel radar.env dosyasını açar. Telegram’da @BotFather üzerinden yeni bot oluşturun. Kanalda gönderi izni verin veya gruba ekleyin. RADAR_TOKEN alanına bu botun anahtarını, RADAR_CHAT alanına @kanaladi ya da sayısal sohbet kimliğini girin. Sırları, radar.env ve kayıt dosyalarını paylaşmayın. Terminal sayısı birden fazlaysa RADAR_MT5 alanına terminal64.exe tam yolunu yazın.
3. MT5 Piyasa Gözlemi’ndeki sembol adları farklıysa RADAR_SYMBOLS satırını gerçek adlarla düzenleyin. Örnek eşleştirme aşağıda. Her ürünü aynı dayanak ve sözleşme ile eşleştirin. Ürünler terminalinize bağlıdır. Hisse listeleri sabit örnek havuzlardır. Güncel endeks üyeliğini ve veri yayın hakkını ayrıca kontrol edin.

       RADAR_SYMBOLS={"WTI":"USOIL","BRENT":"UKOIL","NASDAQ":"US100","DAX":"GER40","NATGAS":"XNGUSD","XAUUSD":"XAUUSD.a"}

4. **deneme.cmd** mesaj göndermeden gerçek akışta tarar. Uygun ilk fırsatta preview.png ve demo.json oluşur. Piyasa kapalıysa veya şartlar sağlanmazsa bekler. Telegram için ilk denemeyi özel bir test kanalında yapın. Ctrl+C ile kapatıp **canli.cmd** çalıştırın. Bu mod mesajları otomatik gönderir. İki mod aynı anda çalışmaz. Kapatıp yeniden açarken live.json dosyasını koruyun. Kanal, bot veya sunucu değiştirirken açık sinyalleri tamamlayın ve ayrı klasör kullanın.

## Seçim ve izleme

| Vade | Mum | Tahmini süre | Günlük tavan |
|---|---|---|---|
| Kısa | M15 | 1–6 veya 6–12 saat | 13 |
| Orta | H4 | 1–3 veya 3–5 gün | 5 |
| Uzun | D1 | 1–2 veya 2–4 hafta | Ortak 2 |
| Uzun | W1 | 3 takvim ayı | Ortak 2 |
| Uzun | MN1 | 6 takvim ayı | Ortak 2 |

Üç uzun vadenin toplam günlük sınırı ikidir. Haftalık ve aylık analiz için en az 100 kapanmış mum gerekir. Üç ve altı aylık tahminler takvim bazlıdır. Hedef ayda aynı gün yoksa son gün kullanılır.

İlk üç satırdaki süreler hedef uzaklığının ATR’ye oranından türetilen kaba aralıklardır. Takip üst sınırları sırasıyla 12 saat, 5 ve 28 takvim günüdür. Türkiye gününe göre en çok 20 yeni sinyal, aralarında en az 20 dakika. Sonuçlar ayrıca yayınlanır. Tek üründe aynı anda tek senaryo. Dört öncelikli üründe günde en çok dörder, diğerlerinde ikişer. Sınıf çeşitliliğine ek puan verilir. Her sınıfa veya her güne sinyal garantisi yoktur.

- Haber kontrolü 10 dakikada bir Fed, ECB, EIA, Bloomberg HT, Dünya, CNBC ve MarketWatch RSS akışlarını dener. En az iki farklı kaynaktan son 24 saatte güncel başlık yoksa yeni sinyal durur. Ürün ve makro anahtar sözcükleriyle ilgili en yeni başlık, kaynak ve bağlantı paylaşılır. Bazı kritik başlıklardan sonra 30 dakika beklenir. Başlıklar özgün dilindedir. Bu filtre olay takvimi, bağımsız olay teyidi veya kapsamlı şirket değerlemesi sağlamaz.
- Teknik kontrol 3 dakikada bir kapanan mumlarda EMA 20/50, eğim, 20 mumluk kırılım, basit RSI 14, ATR 14 ve göreli tik hacmini inceler. Eski fiyat, geniş spread veya yetersiz geçmişte sinyal atlanır.
- Risk kontrolü MT5 order_calc_profit ile 1 lotun hesap para birimindeki teorik sonucunu hesaplar. 500 USD için gereken mesafe yaklaşık 1,25–4 ATR içine alınır. Stop kırılımın arkasında kalmalıdır. Özellikle hisselerde tutar 500 USD’den çok farklı olabilir. Fiyat boşluğu zararı artırabilir. Gerçek hesap getirisi, komisyon, vergi, swap ve işlem kayması hesaplanmaz.
- Yayın kontrolü skor, tekrar, zaman ve dağılım sınırlarını uygular. Kontroller yerel Python kurallarıdır. Telegram yalnızca doğrulanmış TP için ilk mesaja yanıt verir. SL, belirsiz sonuç ve süre dolumu yerel kayda yazılır. Bu sonuçlar X kanalına da gönderilmez. Paylaşılan TP listesi genel başarı oranını göstermez. Yaklaşık 15 saniyede bir MT5 geçmişi taranır. Alışta bid, satışta ask kullanılır. Kesinti sonrası geçmiş erişilebilir olduğu ölçüde taranır. Verinin eksiksiz olduğu garanti edilmez. Belirsiz teslimde tekrar göndermek yerine yeni yayınlar durur. Botu kapatıp live.json içindeki pending kaydını kanalla karşılaştırın. Gönderildiyse ilgili message veya reply değerini gerçek sayısal mesaj kimliğiyle düzeltin. Gönderilmediyse kaydı yedekleyip yalnız o satıra ait JSON nesnesini kaldırın. Dosya JSON dizisi olarak kalmalıdır.

## İkinci aşama • X

Varsayılan RADAR_STAGE=1 olarak kalsın. İkinci aşama için **başka projelerle ortak olmayan** ücretsiz Buffer organizasyonu, ayrı anahtar ve X kanalı gerekir. Ücretsiz hesap haklarını ve otomatik kredi alımının kapalı olduğunu önceden doğrulayın. RADAR_BUFFER_KEY (assets:write ve posts:write), RADAR_BUFFER_ORG, RADAR_X_CHANNEL değerlerini girip RADAR_STAGE=2 yapın. API kullanım limitleri değişebilir. Telegram tesliminden sonra aynı grafik ve seviyeler Buffer’a iletilir. Uzun haberler zincire bölünür. X TP sonuçları ürün adıyla ayrı gönderidir. Buffer kabulü X yayın teyidi sayılmaz. Başarısız aktarım live.json içinde x_error ile işaretlenir. Canlı X entegrasyonu test edilmedi.

## Doğrulama

Python ortamında python -m unittest -v çalıştırın. Testler sentetik fiyatlar ve sahte servis yanıtları kullanır. Gerçek terminal ve mesaj teslimini, sembol eşlemesini, saatleri ve pozisyon büyüklüğünü demo hesabında kontrol edin. Geçmiş başarı testi veya kâr iddiası yoktur.

[MT5 hesaplama](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py) · [Tik geçmişi](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py) · [Telegram](https://core.telegram.org/bots/api) · [Buffer sınırları](https://developers.buffer.com/guides/api-limits.html)

Yatırım tavsiyesi değildir.
