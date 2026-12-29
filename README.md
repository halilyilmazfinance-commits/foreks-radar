# krncislm
 
[İşlem kuralları, geçmiş test ve geliştirme planı](DEGERLENDIRME.md)

Telegram için otomatik piyasa senaryoları. Aracı kurum terminaline bağlanmaz, emir vermez. İlk aşama yalnız Telegram içindir. Kâr veya günlük sinyal garantisi yoktur.

[BUY ⬆️ örneği](ornek.png) · [SELL ⬇️ örneği](sell.png) — her iki görsel de test verisinden üretilmiştir.

## Haber ve grafik seçimi

78 farklı doğrudan akış ve 43 alan adı sorgusu tanımlıdır. Kritik yayıncılar her turda, diğerleri 4 veya 6 turda bir denenir. Erişilemeyen veya eski bilgi içeren akışlar atlanır. Güncel yayıncı sayısı her turun kaydında bulunur. Haberler ürün ilgisi, tazelik, resmî kaynak ve olay türüne göre sıralanır. İki yayıncı şartı veri akışının geneli içindir. Tekil haberin ikinci bir kaynaktan doğrulandığı anlamına gelmez. Başlıklar yön garantisi vermez.

| Vade | Fiyat grafiği |
|---|---|
| Kısa | Ana pariteler, petrol, ABD hisseleri ve endeksler M15. BIST hisseleri, doğal gaz ve bakır M30. Spot metaller, USDTRY, USDZAR, kakao ve kahve H1 |
| Orta | Hisseler H1, diğerleri H4 |
| Uzun | D1, üç aylık W1, altı aylık MN1 |

Seçim kuralları başlangıç ayarlarıdır. Klasik mumlar, EMA 20/50, RSI 14, ATR 14, 20 mumun destek ve direnci, uygun iki dönüş noktası varsa trend çizgisi, giriş ve hedef bölgeleri gösterilir. Kapanan mumlar kullanılır. Yahoo Finance ikinci bağlantı adresi aynı sağlayıcının yedeğidir. Frankfurter günlük kurları sadece yüksek sapma kontrolüdür. Erişilemediğinde bu ek kontrol atlanır.

## Çalışma

GitHub Actions, standart Ubuntu çalıştırıcısında yaklaşık 10 dakikada bir kısa tarama başlatır. Zamanlama yoğunluğa göre gecikebilir. Actions → Foreks Radar → Run workflow ile elle de çalıştırılabilir. Durdurmak için Disable workflow seçin. Hesap anahtarı ve hedef yalnızca RADAR_TOKEN ve RADAR_CHAT depo sırlarına yazılır. Herkese açık dosyalara eklemeyin. Şifreli radar.enc, örnekleri ve son sinyalleri saklar. Bot anahtarını değiştirmeden önce durum dosyasını yeni anahtarla yeniden şifreleyin. Çözme başarısız olursa sistem boş kayıtla devam etmez.

Yerel deneme için Python 3.12, pip install -r requirements.txt, python -m unittest ve python radar.py kullanılır. Deneme tek taramadır. Aynı hedefi iki yerden çalıştırmayın. Bot ayarlarında ikinci aşama kapalıdır.

## Fiyat ve zaman

- Gold API üzerinden XAU, XAG, XPD ve XPT için gözlenen spot fiyatlar birikir. Kısa vadede en az 100 farklı tamamlanmış saatlik mum gerekir. Aradaki fiyat hareketleri kaçabilir. Uzun vadelerde yeterli tarihçe olmadan sinyal verilmez.
- Diğer ürünler dönüşümlü olarak Yahoo Finance grafik akışından izlenir. Veri sağlayıcı erişimi ve yayın hakları kullanıcı tarafından kontrol edilmelidir. CL=F, BZ=F ve NG=F gibi semboller vadeli kontrat referanslarıdır. Endeks ve hisse listeleri sabittir. Fiyatlar işlem yapılabilir kotasyon garantisi taşımaz. Gecikmesi 5 dakikayı aşan fiyatla yeni sinyal açılmaz. Bazı piyasalar sürekli gecikmeli olduğu için hiç sinyal üretmeyebilir.
- 1 örnek lot, gerçek aracı kurum sözleşmesi değildir. Çarpan ve veri kaynağı ilk mesajda gösterilir. FX 100.000 birim, altın 100 ons, gümüş 5.000 ons, petrol 1.000 varil, hisse 100 adet. Ayrıntı market.py içindedir. Model giriş kurunu sabit tutar. Spread, komisyon, kayma ve swap hariçtir.
- En az iki güncel haber akışı ve ilgili başlık kontrolü, EMA 20/50, 20 mumluk kırılım, RSI, ATR ve varsa hacim değerlendirilir. Hacim yoksa katsayı nötrdür. 500 USD brüt hedef ve risk, ATR sınırına uydurulur. Bu nedenle tutarlar çok farklı olabilir.
- Kısa 1–12 saat (13), orta 1–5 gün (5), uzun 1–4 hafta veya 3 ya da 6 takvim ayı (toplam 2). Türkiye günü başına en fazla 20 yeni sinyal. En az 20 dakika ara verilir.
- Sadece TP yanıtlanır. SL, belirsiz ve süresi dolan sonuçlar sessizdir. Her iki seviyeye tek mumda dokunulmuşsa kazanç yazılmaz. Örneklenen fiyatlar ve eksik mumlar nedeniyle sonuçlar gerçek işlem performansı değildir. Teslimi doğrulanamayan ileti tekrar gönderilmez. Diğer ürünlerin taraması devam eder.

Yatırım tavsiyesi değildir.

## Seans ve sonuç takibi

Yeni yayınlar Türkiye saatiyle hafta sonu durur. Her ürün için açık referans seansı, ilerleyen fiyat zaman damgası ve en fazla 300 saniyelik fiyat aranır. Hisseler ve endeksler için XNYS, XIST, XETR, vadeli ve spot ürünler için CMES veya ICE referans takvimleri kullanılır. Döviz için New York saatiyle pazar 17.00 ile cuma 17.00 arası ve Noel ile yılbaşı filtresi uygulanır. Takvimler yaklaşıktır. Ürüne özgü istisnai tatil ve kapanışlar farklı olabilir.

Toplam açık sinyal ve günlük SL sayısına sınır yoktur. Günlük yeni yayın kotaları, aynı üründe SL sonrası üç saat bekleme ve korelasyon filtreleri sürer. Eski iletiler silinmez veya iptal edilmez. Vade kapalı seansta biterse ilk açılış fiyatı kontrol edilir. Sonraki hareketler vadeye eklenmez. Açılış TP veya SL ötesindeyse önce açılış esas alınır. Spot için kapanış ve açılışa en fazla 45 dakika uzaklıktaki örnekler kullanılır. Eksik seans verisiyle TP ilan edilmez. Yalnız TP, ilk Telegram iletisine yanıt olarak gönderilir. Bu bir referans fiyat gözlemidir, emir gerçekleşme teyidi değildir.

## V5 Professional • 29 Aralık 2026

Puan 0–100 arası bir seçim ölçüsüdür. Kazanma olasılığı vermez. Trend 15, dört mumluk üst zaman grupları 15, destek ve direnç 10, likidite 10, momentum 10, haber ve temel faktörler 15, risk/getiri 10, hacim 5, oynaklık 5 ve seans 5 puan getirir. Eşleşen zaman aralıklarında en az 20 ortak getiri varsa yönlü korelasyon ve ortak USD riski için en fazla 10 puan düşülür. Fiyat, seans, haber, maliyet ve portföy kontrolleri sürer.

- Canlı adaylarda V4 kırılım şartı ve en az 80 puan aranır. 90 ve üzeri Elite, 80–89 Güçlü. Her taramada en yüksek sıralı uygun aday seçilir.
- 70–79 ve deneysel rejimler yalnız sessiz seçim havuzuna girer. Her taramada en çok bir uygun sessiz aday seçilir. Eş zamanlı alternatif ATR hedefleri ayrı izlenir. Laboratuvar otomatik kural değiştiremez. 70 altı elenir.
- Yapı ve likidite için mekanik fiyat örüntüleri kullanılır. Arz ve talep şeritleri 20 mumluk uçların 0,2 ATR çevresidir. Bunlar bekleyen emir ölçümü değildir. Hacimsiz veride VWAP ve hacim puanı verilmez.
- Yahoo Finance üzerinden uygun olduğunda DXY, ABD 10 yıllık tahvil getirisi, VIX, Brent, sektör fonları ve BIST endekslerinin son tamamlanmış bir saatlik yönü izlenir. İlgili şirket, Fed, ECB, TCMB, OPEC, stok ve talep haberlerinde iki farklı yayıncı filtresi uygulanır. Gündem başlığı tek kaynaklı olabilir. KAP taraması endekslenmiş haberlerle sınırlıdır. Eksik faktör yön puanı getirmez.
- Spot metal ve döviz fiyatlarında Swissquote erişilebildiğinde karşılaştırma ve yedek fiyat işlevi görür. Tek kaynakla izleme mümkündür. Hisse ve vadeli kontratlarda iki Yahoo adresi bağımsız teyit sayılmaz. XAU ve XAG için eksik geçmişte Dukascopy BID dakikalarından saatlik mum yükleme denenir. Veri yoksa örnekler birikir. Geçmiş veri emir dolumunu göstermez.
- Açık kayıt varsa süre bütçesi içinde 65 saniye sonra ek takip yapılır. Başlangıçta son başarılı tarama üzerinden 30 dakika geçtiyse uyarı üretilir. Zamanlayıcının tamamen durması ancak sonraki çalışmada fark edilir. Bilinmeyen Telegram teslimi tekrar yollanmaz.
- Actions özetinde günlük toplu performans, şifreli durumda son 90 günlük özetler ve ürün, saat, rejim, yön, haber, gösterge kırılımları vardır. Gösterge mevcut/yok karşılaştırmaları ilişki gösterir, nedensellik kanıtlamaz. radar-backup.enc günün ilk başarılı taramasında aynı anahtarla şifreli yedektir. Geri dönüşten önce sonraki mesajların tekrarını önlemek için kayıtlar karşılaştırılmalıdır.

### Geçmiş test

Mevcut 10 ürünün Yahoo M15 geçmişini prices dizinine almak için python replay.py prices, teknik karşılaştırma için python replay_v5.py prices kullanılır. 20 Ekim–28 Aralık 2026 ortak penceresinde 1 Aralık UTC ayrımı yapıldı. 70+ adaylar için ürün düzeyinde tek açık senaryo kullanıldı. Kesintili gözlemler belirsiz kaldı. Haber arşivi, canlı çapraz fiyat, portföy ve yayın sırası yeniden oluşturulmadı. Canlı performans bu testten çıkarılamaz.

| Teknik alt küme | Aday | TP | SL | Süre sonu | Belirsiz | Tahmini net R | Maks. düşüş R |
|---|---:|---:|---:|---:|---:|---:|---:|
| İlk dönem 70+ |232|99|79|22|32|3,364|9,692|
| Son dönem 70+ |140|59|51|15|15|−3,548|11,920|
| İlk dönem V4 ve 80+ |16|8|3|0|5|3,967|2,355|
| Son dönem V4 ve 80+ |11|5|6|0|0|−1,803|4,580|

R başlangıç riskine göre ölçülür. Belirsiz sonuçlar net getiriden çıkarılır. Son örneklem küçüktür ve kârlılık doğrulanmamıştır.
