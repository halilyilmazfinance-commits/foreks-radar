# İşlem Radarı V7

Telegram yayınında V6 seçimi, 70 puan, günlük en fazla 20 sinyal, ürün başına kontenjanlar ve yaklaşık 150 saniyelik tarama hedefi korunur. Zorunlu yayın sayısı yoktur. 20 farklı ürün bulunamazsa sonraki tarama genişler. Yeni denemeler yayın yapmaz. Aracı kuruma emir gitmez.

Özel raporu güncel radar.enc ve yerel radar.env ile python panel6.py üzerinden açın. GitHub çalışırken canli.cmd kullanmayın. Kayıt veya bot anahtarı kaybolursa yeni boş kayıtla başlamayın. V6 koduna geri dönerken güncel şifreli defteri koruyun.

V7 • Karşıt görüş, trend uyumu, maliyet, benzer geçmiş ve hedef alanını inceler. 0,75R / 1,25R / ATR / başa baş / iz süren stop / yarı kapama / yarı süre senaryoları mevcut dakikalık veriyle izlenir. Aynı girişler bağımsız örnek değildir. Yarı kapama 0,5R seviyesinde yarısını kapatır. Dakika içi sıralama ve eksik maliyetler sonuçları etkileyebilir. Veri biterse deneyler belirsiz kalabilir. Yeni API veya ücretli model gerekmez.

V7 doğrulaması için bir günde en az sekiz saate yayılan 24 ayrı çeyrek saatte güncel fiyat, grafik kontrolü ve en az iki haber kaynağı gerekir. 90 etkin gün, 1000 ayrı fiyatlanmış alternatif sinyal, yüzde 2 altında eksik sonuç, iki kat maliyette pozitif ortalama, en az üç yıllık geçmiş, ayrılmış dönem ve 1,50 kâr faktörü hedeflenir. Model otomatik değişmez. Alttaki eski sürüm notları tarihsel bilgi sağlar.

## Önceki sürümler
 
[İşlem kuralları, geçmiş test ve geliştirme planı](DEGERLENDIRME.md)

Telegram için otomatik piyasa senaryoları. Aracı kurum terminaline bağlanmaz, emir vermez. İlk aşama yalnız Telegram içindir. Kâr veya günlük sinyal garantisi yoktur.

[BUY ⬆️ örneği](ornek.png) · [SELL ⬇️ örneği](sell.png) — her iki görsel de test verisinden üretilmiştir.

## Telegram yayın biçimi
Sinyalde ürün, BUY veya SELL yönü, vade, giriş, TP, SL, 100 üzerinden kalite puanı ve yıldızlar yer alır. 70–79 bir, 80–89 iki, 90–100 üç yıldızdır. Yön kararında iki yayıncıyla doğrulanan haber kullanılırsa kısa özet ile ilgili kaynağın bağlantısı eklenir. Diğer sinyallerde Teknik Analiz yazar. Son bölümde destek, direnç ve yatırım tavsiyesi uyarısı vardır. Geçmiş mesajlar değişmez.

## Bir referans lot için brüt 500 USD hedef ve stop
Her ürünün kendi sözleşme çarpanı, model fiyat hassasiyeti ve USD dönüşüm kuru kullanılır. Giriş fiyatının iki yanında eşit sayıda fiyat adımı seçilir. 500 USD bir tam adım sayısına denk gelmiyorsa her iki taraf 500 USD’yi aşmayan en yakın tutara indirilir. Sıfır veya negatif bir seviye çıkarsa işlem elenir. Dönüşüm kuru eksik veya eskiyse yayın yapılmaz.

Örneğin 100 ons altın için 5,00 USD, 5.000 ons gümüş için 0,100 USD ve 100.000 birim EURUSD için 0,00500 fiyat mesafesi kullanılır. Bunlar modeldeki çarpanlardır. Kur değişimi, açılış boşluğu, fiyat kayması ve giderler gerçek sonucu değiştirebilir. Geçmiş sinyallerin seviyeleri olduğu gibi kalır. Farklı risk katsayılarıyla oluşturulan sessiz karşılaştırmalar yayımlanmaz. Aşağıdaki eski tarihsel testler yeni hedef kuralının performansını ölçmez.

## Günlük hedef ve seçim
Türkiye gününde hedef ve üst sınır 20 yayındır. Her turda geçmiş seçim listesinden bağımsız olarak yeni fiyatlarla en az 20 farklı ürün ve grafik kombinasyonunda giriş, hedef ve stop planı aranır. Kırılımı bekleyen koşullu planlar bu sayıya dahildir. Bunlar tetiklenmiş sinyal veya gerçekleşmiş işlem sayılmaz. Hiçbir aday kontrolleri geçmiyorsa o turda yayın yapılmaz.

- Kapanmış mumda doğrulanan adaylar puanlanır. İlk stratejiye ek olarak EMA dönüş testinde güçlü yapı, fiyat alanı, en az üç uyumlu vade, teyit trendi, gövde ve gösterge uyumu aranır. Bu ek yöntemin canlı başarı oranı henüz ölçülmedi.
- 70 puan altı yayımlanmaz. Son kontrollerden sonra yüksek puan, düşük tahmini maliyet, vade uyumu, doğrulanmış haber ve ürün önceliği sırasıyla tek seçim yapılır. Puan başarı olasılığı değildir.
- Karşılaştırma sayıları, eleme gerekçeleri ve günlük gerçekleşme, özel raporda görünür. Her paylaşım arasında en az 20 dakika bulunur. Süre, veri ve risk kontrolleri nedeniyle günlük sayı 20'den düşük olabilir.

## Haber ve grafik seçimi

78 farklı doğrudan akış ve 43 alan adı sorgusu tanımlıdır. Kritik yayıncılar her turda, diğerleri 4 veya 6 turda bir denenir. Erişilemeyen veya eski bilgi içeren akışlar atlanır. Güncel yayıncı sayısı her turun kaydında bulunur. Haberler ürün ilgisi, tazelik, resmî kaynak ve olay türüne göre sıralanır. İki yayıncı şartı veri akışının geneli içindir. Tekil haberin ikinci bir kaynaktan doğrulandığı anlamına gelmez. Başlıklar yön garantisi vermez.

| Vade | Fiyat grafiği |
|---|---|
| Kısa | Spot metaller H1. Diğerlerinde M5, M15, M30 ve H1. Aynı grafiğe iki vade denk gelirse tek kez değerlendirilir. |
| Orta | Hisseler H1, diğerleri H4 |
| Uzun | D1, üç aylık W1, altı aylık MN1 |

Seçim kuralları başlangıç ayarlarıdır. Klasik mumlar, EMA 20/50, RSI 14, ATR 14, 20 mumun destek ve direnci, uygun iki dönüş noktası varsa trend çizgisi, giriş ve hedef bölgeleri gösterilir. Kapanan mumlar kullanılır. Yahoo Finance ikinci bağlantı adresi aynı sağlayıcının yedeğidir. Frankfurter günlük kurları sadece yüksek sapma kontrolüdür. Erişilemediğinde bu ek kontrol atlanır.

## Çalışma

GitHub Actions, standart Ubuntu çalıştırıcısında yaklaşık 10 dakikada bir kısa tarama başlatır. Zamanlama yoğunluğa göre gecikebilir. Actions → Foreks Radar → Run workflow ile elle de çalıştırılabilir. Durdurmak için Disable workflow seçin. Hesap anahtarı ve hedef yalnızca RADAR_TOKEN ve RADAR_CHAT depo sırlarına yazılır. Herkese açık dosyalara eklemeyin. Şifreli radar.enc, örnekleri ve son sinyalleri saklar. Bot anahtarını değiştirmeden önce durum dosyasını yeni anahtarla yeniden şifreleyin. Çözme başarısız olursa sistem boş kayıtla devam etmez.

Yerel deneme için Python 3.12, pip install -r requirements.txt, python -m unittest ve python radar.py kullanılır. Deneme tek taramadır. Aynı hedefi iki yerden çalıştırmayın. Bot ayarlarında ikinci aşama kapalıdır.

## Fiyat ve zaman

- Gold API üzerinden XAU, XAG, XPD ve XPT için gözlenen spot fiyatlar birikir. Kısa vadede en az 100 farklı tamamlanmış saatlik mum gerekir. Aradaki fiyat hareketleri kaçabilir. Uzun vadelerde yeterli tarihçe olmadan sinyal verilmez.
- Diğer ürünler dönüşümlü olarak Yahoo Finance grafik akışından izlenir. Veri sağlayıcı erişimi ve yayın hakları kullanıcı tarafından kontrol edilmelidir. CL=F, BZ=F ve NG=F gibi semboller vadeli kontrat referanslarıdır. Endeks ve hisse listeleri sabittir. Fiyatlar işlem yapılabilir kotasyon garantisi taşımaz. Gecikmesi 5 dakikayı aşan fiyatla yeni sinyal açılmaz. Bazı piyasalar sürekli gecikmeli olduğu için hiç sinyal üretmeyebilir.
- 1 örnek lot, gerçek aracı kurum sözleşmesi değildir. Çarpan ve fiyat kaynağı yalnızca iç kayıtta tutulur. FX 100.000 birim, altın 100 ons, gümüş 5.000 ons, petrol 1.000 varil, hisse 100 adet. Ayrıntı market.py içindedir. Model giriş kurunu sabit tutar. Spread, komisyon, kayma ve swap hariçtir.
- En az iki güncel haber akışı ve ilgili başlık kontrolü, EMA 20/50, 20 mumluk kırılım, RSI, ATR ve varsa hacim değerlendirilir. Hacim yoksa katsayı nötrdür. ATR giriş koşullarında kullanılır. Yayımlanan yeni planlarda ATR hedef ve stop mesafesini değiştirmez.
- Kısa 1–12 saat (20), orta 1–5 gün (5), uzun 1–4 hafta veya 3 ya da 6 takvim ayı (toplam 2). Türkiye günü başına en fazla 20 yeni sinyal. En az 20 dakika ara verilir.
- Sadece TP yanıtlanır. SL, belirsiz ve süresi dolan sonuçlar sessizdir. Her iki seviyeye tek mumda dokunulmuşsa kazanç yazılmaz. Örneklenen fiyatlar ve eksik mumlar nedeniyle sonuçlar gerçek işlem performansı değildir. Teslimi doğrulanamayan ileti tekrar gönderilmez. Diğer ürünlerin taraması devam eder.

Yatırım tavsiyesi değildir.

## Seans ve sonuç takibi

Yeni yayınlar Türkiye saatiyle hafta sonu durur. Her ürün için açık referans seansı, ilerleyen fiyat zaman damgası ve en fazla 300 saniyelik fiyat aranır. Hisseler ve endeksler için XNYS, XIST, XETR, vadeli ve spot ürünler için CMES veya ICE referans takvimleri kullanılır. Döviz için New York saatiyle pazar 17.00 ile cuma 17.00 arası ve Noel ile yılbaşı filtresi uygulanır. Takvimler yaklaşıktır. Ürüne özgü istisnai tatil ve kapanışlar farklı olabilir.

Toplam açık sinyal ve günlük SL sayısına sınır yoktur. Günlük yeni yayın kotaları, aynı üründe SL sonrası üç saat bekleme ve korelasyon filtreleri sürer. Eski iletiler silinmez veya iptal edilmez. Vade kapalı seansta biterse ilk açılış fiyatı kontrol edilir. Sonraki hareketler vadeye eklenmez. Açılış TP veya SL ötesindeyse önce açılış esas alınır. Spot için kapanış ve açılışa en fazla 45 dakika uzaklıktaki örnekler kullanılır. Eksik seans verisiyle TP ilan edilmez. Yalnız TP, ilk Telegram iletisine yanıt olarak gönderilir. Bu bir referans fiyat gözlemidir, emir gerçekleşme teyidi değildir.

## V5 Professional • 29 Aralık 2026

Puan 0–100 arası bir seçim ölçüsüdür. Kazanma olasılığı vermez. Trend 15, dört mumluk üst zaman grupları 15, destek ve direnç 10, likidite 10, momentum 10, haber ve temel faktörler 15, risk/getiri 10, hacim 5, oynaklık 5 ve seans 5 puan getirir. Eşleşen zaman aralıklarında en az 20 ortak getiri varsa yönlü korelasyon ve ortak USD riski için en fazla 10 puan düşülür. Fiyat, seans, haber, maliyet ve portföy kontrolleri sürer.

- Canlı adaylarda kırılım veya teyitli trend dönüş testi ve en az 70 puan aranır. 90 ve üzeri Elite, 80–89 Güçlü, 70–79 Standart. Her taramada en yüksek sıralı uygun aday seçilir.
- Deneysel rejimler yalnız sessiz seçim havuzuna girer. Her taramada en çok bir uygun sessiz aday seçilir. Eş zamanlı alternatif ATR hedefleri ayrı izlenir. Laboratuvar otomatik kural değiştiremez. 70 altı elenir.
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

## V6 • 29 Aralık 2026

V6 önceki sürüm notlarının aşağıdaki bölümlerini günceller.

- İlk sinyal dakikası dahil eksik M1 aralığı varsa Yahoo ikinci uç noktasından tamamlama denenir. Kayıp aralık sürüyorsa sonuç belirsizdir. Takvimle doğrulanmış kapanıştan sonraki ilk dakika istisnadır. V6 spot sonuçlarında örnek fiyat yerine Dukascopy BID dakika geçmişi beklenir. Akış erişilemezse TP ilan edilmez. Mevcut hedef mesafesi korunur. Risk/getiri puanı tahmini maliyet sonrası orana göre hesaplanır.
- Aynı anda girilen 1,2R, 1,5R, 2R ve 2,5R hedefleri sessiz çalışır. Her karşılaştırmanın kapanış ve bekleme süresi bağımsızdır. Eşleşmiş deneyler canlı veya sessiz aday kotasını tüketmez. Geri çekilme, tekrar test, likidite dönüşü ve momentum takibi örneklenmiş fiyatla bir saate kadar sürer. M5 ters yöndeyse uygun anlık girişler izlemeye alınabilir.
- MN1, W1, D1, H4, H1, M15 ve M5 eğilimi tamamlanan verilerde EMA 20/50 ile hesaplanır. Ürünün vadesine uygun beş periyoda üçer puan verilir. Eksik zaman dilimi çizgiyle gösterilir. H4 saatlik veriden oluşturulur. Hacim ve kaynak kapsaması ürün bazında farklıdır. Altın ve gümüş için aylık H1 arşivi, günlük M1 ve yerel gözlemler denenir. Erişim veya doğrulama başarısız olursa fiyat uydurulmaz.
- Forex Factory haftalık takvimi ve erişilebildiğinde BLS serileri kullanılır. Önem 1–3 yıldızdır. İlgili yüksek etkili açıklamaların 30 dakika öncesi ve sonrasında beklenir. ABD tarım dışı istihdam, işsizlik ve aylık TÜFE için gerçekleşen, önceki, revizyon ve tahmin farkı uygun sayısal eşleşmelerde kaydedilir. Diğer serilerde sağlayıcının doldurduğu alanlar kullanılır. Eksik veri yön puanı kazandırmaz.
- Geçmiş uyum endeksi, en az 100 fiyatlanmış V6 yayını ve en az 20 örnekli dört benzer grup gerektirir. Maliyetli ortalama R, grup büyüklüğüne göre sıfıra doğru ağırlıklandırılır. Endeks olasılık değildir ve otomatik canlı değişiklik yapmaz. SL sonrası bir saatlik geri dönüş, kırılım gerisine dönüş, ters hareket ve vade içinde sonradan hedefe temas gözlenebildiği ölçüde kaydedilir.
- Özel panel için güncel radar.enc ve yerel radar.env bulunan güvenilir bir makinede python panel6.py çalıştırılır. Kişisel dizinde Islem_Radari_V6.html oluşur. HTML anlık kopyadır. Ortak depoya koymayın. Ayrıntılı sonuçlar GitHub iş özeti yerine şifreli kayıtta tutulur. Geçmiş sürümlerdeki iş özetleri geriye dönük değişmez.

### Düzeltilmiş tarihsel karşılaştırma

python replay_v5.py prices önceki bölümdeki V5 seçim hatasını giderir. V5 kırılım ve 80 puan eşiği sessiz gruptan bağımsız değerlendirilir. Aşağıdaki sonuçlar aynı 10 ürünün 20 Ekim–28 Aralık 2026 M15 verisi ve 1 Aralık ayrımıyla hesaplandı. Bunlar hedef deneyi olup canlı V6, gerçek çoklu zaman dilimi, haber veya portföy tekrarı değildir. 1R başlangıç riskidir.

| Hedef | İlk dönem net R | Son dönem TP / SL / belirsiz | Son net R | Son azami düşüş R |
|---|---:|---:|---:|---:|
| 1R | 6,602 | 6 / 8 / 2 | −3,067 | 5,670 |
| 1,2R | 9,012 | 4 / 8 / 4 | −4,152 | 5,350 |
| 1,5R | 8,645 | 3 / 8 / 5 | −4,417 | 6,135 |
| 2R | 8,786 | 3 / 8 / 5 | −2,917 | 5,635 |
| 2,5R | 12,772 | 3 / 8 / 5 | −1,417 | 5,371 |

Uzak hedeflerde daha fazla gözlem belirsiz kaldı. Bu örneklemle daha yüksek bir hedefe otomatik geçiş yapılmadı.

### V5 Professional kontrolleri • V6 ile birlikte

29 Aralık 2026 tarihinde güncel V6 korundu. İşlem emri yoktur. Telegram yanıtının asıl mesaj numarası dönüşte de doğrulanır. Belirsiz teslim tekrar gönderilmez. Takip listesindeki ürünlerin fiyatları dönüşüm sırası beklemeden alınır. Bu ek sorgular yayın havuzunu genişletmez. Şifreli ana kayıt yazılmadan önce çözülerek kontrol edilir. Günlük yedek açılışta okunarak sınanır. Günlük tarama sayısı ve gecikme bilgisi birikir. Özel panelde gösterge, haber, saat, yön ve ortalama net R karşılaştırmaları bulunur.

ABD Hazinesi günlük 2 ve 10 yıllık nominal, 10 yıllık reel getiri değişimleri ile EIA haftalık ticari ham petrol stoku, üretim ve rafineri kapasite kullanım değişimleri erişilebildiğinde saatlik yenilenir. Bunlar yayın anında bilinen son tarihli gözlemlerdir. Haftalık değişim beklenti sürprizi anlamına gelmez. Yeni faktörler ve mevcut yön teyitleri ayrı ölçülür. Yeni seriler canlı puanı değiştirmez. Verisiz gözlemler karşılaştırmadan çıkarılır. Gösterge karşılaştırması nedensel etki göstermez.

Geçmiş testte yalnız USDJPY için Yahoo'nun JPY=X ve USDJPY=X adları kabul edilir. 20 Ekim–28 Aralık 2026 aralığında 10 ürün için düzeltilmiş karşılaştırma tekrarlandı. Son dönem 1R grubunda 16 adaydan 6 TP, 8 SL, 2 belirsiz sonuç çıktı. Fiyatlanan 14 senaryoda tahmini ortalama −0,2191 R ve toplam −3,067 R elde edildi. Bu teknik test canlı V6'nın tamamını kapsamaz.

### V6 tarama ve yedekler
Bir görev 10 dakika arayla en fazla 15 tur çalışır. GitHub zamanlaması, yedek zamanlama ve elle başlatma aynı eşzamanlılık grubunu kullanır. Görevler arasındaki boşluk GitHub yoğunluğuna bağlıdır. Açık döviz çiftleri, listedeki 10 BIST ve 10 Nasdaq hissesi ile Nasdaq 100 ve DAX endeksleri kendi seanslarında her turda taranır. Diğer ürünler dönüşümlüdür. Son kontrolde uygunluğunu kaybeden aday elenir. Kalanlar yeniden sıralanır.

- Yedek fiyat yolları aynı sağlayıcıdan gelebilir. Yahoo M1, M5 ve H1 sorgularında yalnız güncel piyasa zaman damgası kabul edilir. Metallerde Swissquote, ters kotasyon ve erişilebilirse son kapanmış Dukascopy BID dakikası denenir.
- Dakika verilerinden yalnız eksiksiz gruplar oluşturulur. Uygun grafik verisi yoksa işlem üretilmez. Haber kapsamı yetersizse diğer üç kaynak grubu denenir.
- Telegram bağlantısı kurulamamışsa veya hız sınırı açıkça bildirilmişse sınırlı tekrar yapılır. Teslim belirsizse otomatik tekrar yoktur. 70 puan yayın için asgari koşuldur. Risk, haber, tekrar ve deneysel strateji kontrolleri sürer.

Geri çekilme ve momentum kontrolü kısa vadede M5, orta vadede H1, uzun vadede H4, üç ayda D1 ve altı ayda W1 kullanır. Dönüşümlü ürünlerde vade sırası iki taramada bir ilerler. H1 arşivi yetersizse önceki ay denenir. Günlük dakika geçmişi eksik günlerde alınabilirse tam saatler zaman damgasıyla birleştirilir.

Son fiyat farkı 0,1 ATR'yi aşarsa en fazla 0,4 ATR içinde, aynı kapanmış mum ve aynı kırılım yönüyle giriş, hedef, stop, maliyet ve puan yeniden hesaplanır. 70 altına düşen, süresi geçen veya seviyeleri aşılmış aday yayımlanmaz. Metal arşivinde ek olarak tam spot sembolü ve güncel fiyat uyumu aranır. Veri gelmezse vadeli kontratla ikame edilmez.

### Son sürüm ve özel izleme

Günlük yayın üst sınırı 20, asgari puan 70. Dağılım altın 3, gümüş 2, WTI 1, major pariteler 3, Nasdaq ve DAX birer, Nasdaq ilk 30 hisseleri 2, BIST 100 hisseleri 4, ilk 25 kripto 1 ve diğer ürünler 2. Kontenjanlar aktarılmaz. Referans lot ve fiyat adımı üzerinden brüt hedef ve stop tutarları yaklaşık ±500 USD olarak hesaplanır. Kurum sözleşmesi, maliyet ve gerçekleşme fiyatı farklı olabilir.

Önceki turda 20 farklı puanlanmış ürün yoksa sonraki tarama geniş tutulur. Genel tarama için nominal aralık 5 dakika, öncelikli tur için 150 saniyedir. Görev süresi ve GitHub zamanlama gecikmesi aralığı uzatabilir. Son fiyat ve grafik üretimi sonrasında süre kontrolleri yenilenir.

Alternatif puan, EMA devam ve diğer denemeler ayrı izlenir. Alternatif modelin sanal sonuçları yalnız kendi günlük limitleriyle toplanır. 20 aday geniş tarama hedefidir. Daha az aday varsa diğer kontrollerden geçen sinyal yine yayımlanabilir. Ayrı sanal örneklem bu yayın şartına bağlı olmadığından canlı portföyü bire bir temsil etmez. Şifreli raporda aynı ürün, grafik ve mum bir kez sayılır. Açık, belirsiz, eşlenmiş ve eski deney kayıtları 500 sonuca dahil edilmez. En az 30 etkin izleme günü, maliyet sonrası pozitif ortalama ve en az 1,30 kâr faktörü aranır. Yıllık test ve ayrılmış son dönem ayrıca değerlendirilir. Sonuçlar yeterli olsa dahi otomatik model geçişi yoktur.

Güncel şifreli kayıtla yerel özel panel için radar.env ayarları bulunan proje dizininde python oversight.py çalıştırılır. Konsoldaki geçici adres sadece yerel makinede açılır.
