# KRNCISLM • İşlem seçimi ve doğrulama planı

28 Aralık 2026 | Sürüm 3 | Sinyal araştırması, otomatik emir yok

**Karar** — Son zaman diliminde karşılaştırılan üç teknik yaklaşım da varsayılan maliyetleri karşılayamadı. Sıkı teknik filtreyi yalnızca sessiz izlemeye aldık. Gerçek para ile kullanıma dayanak oluşturacak kanıt yok. Yeni haber ve portföy kurallarının canlı performansı henüz ölçülmedi.

## 1. Bugünkü karşılaştırma

M15 mumlarında 20 Ekim 2026 13.00 UTC ile 28 Aralık 2026 16.30 UTC arasındaki ortak aralık kullanıldı. Zamanın ilk %60’ı ve son %40’ı ayrı hesaplandı. Ayrım 1 Aralık 00.42 UTC. Pencereleri kesen 12 saatlik adaylar çıkarıldı. Bu geçmiş çalışma yeni bir ileri dönem testi yerine geçmez.

| Dönem ve kurallar | Aday | TP | SL | Süre sonu | Belirsiz | TP / tümü | Brüt R | Maliyetli R | İki kat maliyet R | En büyük düşüş R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| İlk • eski teknik |329|151|100|78|0|%45,90|52,22|21,80|−8,61|10,94|
| İlk • giriş ve maliyet sınırı |301|134|93|74|0|%44,52|40,13|15,17|−9,79|11,89|
| İlk • sıkı teknik |210|82|71|57|0|%39,05|7,93|−9,73|−27,40|14,22|
| Son • eski teknik |203|83|80|39|1|%40,89|3,11|−15,59|−34,28|25,77|
| Son • giriş ve maliyet sınırı |187|78|73|36|0|%41,71|5,34|−10,00|−25,34|19,73|
| Son • sıkı teknik |126|54|47|25|0|%42,86|7,81|−2,48|−12,76|12,05|

1R bir senaryonun giriş ile ilk stopu arasındaki mesafedir. Her aday bir birim risk ağırlığıyla sayılmıştır. Sonuçlar USD veya hesap getirisi değildir. Düşüş, kapanan adayların birikimli R serisinden ölçülür. Açık pozisyonların ara zararı dahil değildir. Son dönemde sıkı grupta 54 / 101 = %53,47 yalnızca TP veya SL görenlerin oranıdır. Süresi dolan 25 adayı da sayınca hedefe erişme oranı 54 / 126 = %42,86 olur.

**Örneklem** — Yahoo Finance üzerinden EURUSD, GBPUSD, USDJPY, WTI (CL=F), Brent (BZ=F), Nasdaq 100, DAX, NVDA, AAPL ve MSFT. Altın, gümüş, BIST ve uzun vadeler test edilmedi. Vadeli seri değişimleri, eksik seanslar, aynı yönde hareket eden ürünler ve hisse seçimi yanlılık yaratabilir.

**Yöntem** — Her adımda geriye doğru 150 tamamlanmış mum okunur. Sonraki bitişik mumun açılışı giriş kabul edilir. Aynı üründe senaryo kapanana ve girişten iki saat geçene kadar yenisi açılmaz. Stop boşlukta daha kötü fiyatla, aynı mumda iki temas varsa ihtiyatlı olarak stopla hesaplanır. Vade sonunda son gözlenen kapanış kullanılır. 12 saat içinde seans kapanırsa bu fiyatla çıkış yapılamayabilir. Gidiş dönüş maliyetleri quality.py içindeki varsayımlardır. Swap, gerçek spread, borçlanma maliyeti, iletim gecikmesi ve veri revizyonları modellenmez. Geçmiş haberler, zamanlayıcı, portföy sınırları ve günlük kota kullanılmadı. Bu nedenle tablo Telegram yayın geçmişini veya yeni sistemin tamamını ölçmez.

Tekrar çalıştırmak için bağımlılıkları kurup python replay.py prices komutunu kullanın. Bu komut son 60 günlük sağlayıcı penceresini yerel olarak saklar. Tarih ilerledikçe pencere değişir. Veri dosyaları ve özel kayıtlar açık depoya yüklenmez. Testler python -m unittest ile çalışır.

## 2. Canlı seçim sırası

1. Fiyatın yaşı en fazla beş dakika olabilir. Kaynak, sembol ve mum sırası kontrol edilir. Mevcutsa günlük çapraz kur sapması denetlenir. Kaynak kesilirse uydurma mum üretilmez.
2. Sinyal vadesine ve ürüne göre mum periyodu seçilir. EMA 20/50, eğim, 20 mumluk destek veya direnç kırılımı, RSI, ATR, mum gövdesi ve varsa göreli hacim taranır.
3. En az iki güncel haber yayıncısı aranır. Bu kontrol haber havuzunun çalışıp çalışmadığını ölçer. İlgili haber yoksa yalnız teknik gerekçe kullanılabilir.
4. BLS takviminde TÜFE, ÜFE, istihdam raporu, JOLTS ve istihdam maliyeti endeksi için 30 dakika önce ve sonra yeni sinyal bekler. Fed toplantısının son günü New York saatiyle 14.00 etrafında 60 dakika önce ve 90 dakika sonra bekler. Bunlar koruma tercihidir. Resmî saat değişiklikleri veya olağanüstü toplantılar kaçabilir. Takvim 6 saatte bir yenilenir. BLS erişilemezse 28 Aralık 2026 tarihinde alınan 52 açıklamalık resmî takvim kopyası da kontrol edilir. Sonraki tarih değişiklikleri bu kopyaya yansımaz. 48 saatten eski kayıtta alışılmış kritik saatler için geniş yedek pencere kullanılır.
5. Son üç saatte açıkça gerçekleşmiş Fed ve ECB faiz kararları, ABD enflasyon sürprizi, OPEC üretim kararı ve ABD ham petrol stok sürprizi aranır. Aynı yönde en fazla bir saat arayla iki ayrı alan adı, farklı başlık ve farklı bağlantı gerekir. Bir ajans haberini aktaran iki site bağımsız teyit sayılmayabilir. Başlık eşlemesi sınırlıdır. Aynı başlığın tekrarları puan üretmez.
6. Beklenti ifadeleri ve söylentiler yön desteği sağlamaz. Çelişki varsa aday elenir. İki kaynağın ortak olası etkisi teknik yönle tersse yayın bekler. Tek başına haberle pozisyon üretilmez. Örneğin aşağı yönlü ABD TÜFE sürprizi altın için yukarı yönlü bir hipotezdir. Getiriler farklı tepki verebilir.
7. Fiyat kapanıştan 0,4 ATR uzaklaşmışsa veya varsayılan toplam maliyet ilk stop mesafesinin %18’ini aşıyorsa aday elenir. Gönderim öncesi fiyat tekrar alınır. 0,1 ATR’den fazla değişim varsa yayın yapılmaz. Bunlar kalibre edilmiş başarı olasılıkları değildir.
8. Açık senaryo sayısı için genel üst sınır yoktur. Aynı yönde tek petrol, tek metal, tek ABD hisse grubu ve tek BIST grubu adayı. Aynı yönde en çok iki doğrudan USD maruziyeti. Korelasyon sabit sınıflarla yaklaşık izlenir. Toplam finansal risk garantisi yoktur.
9. Zarar görülen üründe üç saat beklenir. Günlük SL sayısı yayınları durdurmaz. Açıklar takip edilir. Başarılı ürünlerin geçmiş sonuçlarına göre lot artırılmaz.
10. Teknik sıralama önce gelir. Yakın puanlarda teyitli yön, kısa vade ve ürün tercihi belirleyicidir. Günlük üst sınır 20 korunur. Yalnız doğrulanan TP ilk mesaja yanıtlanır. Sonuçlar gerçek alış satış gerçekleşmesi değildir.

## 3. Sessiz deney ve ölçüm

Sıkı yaklaşım Telegram’a hiç gönderilmez. Adaylar aynı akıştan geçer, ayrıca şu koşullar incelenir.

- Son 100 mumun dörderli kapanış gruplarında EMA 6/16 yönü ve yavaş ortalama eğimi. Bu dört kat ölçek yaklaşımı resmî üst zaman mumu değildir.
- Son 14 mumda net hareketin toplam mutlak harekete oranı. Dalgalı yatay piyasa ile yönlü hareket ayrımı.
- Son 80 mumda giriş ile hedef arasındaki teyitli dönüş seviyeleri. Hedefe kadar alan kontrolü.
- Gövde oranı, ters fitil, ATR’ye göre fiyat sıçraması, olağan oynaklığa göre ATR ve varsa göreli hacim. Hacim yoksa hacim koşulu aranmaz.
- Trend uyumu ve altı koşuldan en az beşi gerekir. Bu sayı olasılık değildir. Sonuç iyileşmiyorsa canlı yayına taşınmaz.

Şifreli durumda gerçek yayınlar ve sessiz adaylar ayrı tutulur. Ürün, yön, vade, periyot ve sürüm kırılımlarında TP, SL, süre sonu, belirsiz, açık, tüm kapananlarda TP oranı, fiyatlanabilen örnek sayısı, ortalama ve toplam R, kâr faktörü ve maksimum düşüş hesaplanır. Fiyatlanamayan sonuçlar R hesabı dışında kalır. Dakikalık gözlemlerde üç dakikayı, spot gözlemlerde 45 dakikayı geçen boşluklar belirsizliğe neden olabilir. Takvimle eşleşen kapanış ve ilk açılış bu kontrolden ayrılır. Spot gözlemler arasında kaçırılan temaslar tamamen tespit edilemez. Yalnız TP paylaşımlarından başarı oranı çıkarılamaz.

## 4. Sonraki geliştirmelerin öncelik sırası

Aşağıdaki çalışmalar canlıda etkin değildir. Öncelik, ölçüm hatasını ve maliyet belirsizliğini düşürmektir.

| Öncelik | Çalışma | Kabul ölçütü |
|---|---|---|
| 1 | XAUUSD, XAGUSD, WTI ve EURUSD için lisanslı, zaman damgalı alış/satış ve tam OHLC geçmişi | Aynı sözleşme ve saat diliminde kayıp mum, gecikme ve sapma ölçümü |
| 2 | Spot, CFD, endeks ve vadeli kontrat ayrımı, vade devri, temettü ve bölünme düzeltmesi | Kontrat geçişinde yapay kırılım ve sahte TP oluşmaması |
| 3 | Her piyasaya özel seans, tatil, erken kapanış, müzayede ve yaz saati | Planlı kapanış ile veri kesintisinin ayrılması |
| 4 | Gerçekçi giriş, spread, kayma, swap ve finansman | Alış ask ile, satış bid ile açılıp çıkış karşı taraftan ölçülmeli |
| 5 | Güvenilir zaman damgalı beklenti, önceki veri, ilk açıklama ve revizyon arşivi | Gelecek bilgi sızıntısı olmadan sürpriz ölçümü |
| 6 | ECB, TCMB, BoE, BoJ, BEA, EIA, TÜİK ve şirket takvimleri | Eşleşen ürün için planlı açıklama öncesi risk kontrolü |
| 7 | Altın ve gümüşte reel getiri, dolar, 2 ve 10 yıllık tahvil, altın/gümüş oranı | Eşzamanlı ve gecikmesi bilinen serilerle bağımsız katkı testi |
| 8 | Petrol ve doğal gazda stok farkı, üretim, rafineri kullanımı, term yapı, hava tahmini | Haber yayımlandığı anda bilinen veri ile sınama |
| 9 | Dövizde iki ülke faiz beklentileri, getiri farkları, taşıma maliyeti ve müdahale riski | Her pariteyi kendi iki para birimiyle değerlendirme |
| 10 | ABD ve BIST hisselerinde bilanço, beklenti, ileri yönlendirme, KAP/SEC, endeks ve sektör rölatif gücü | İlgili şirket kimliği ve açıklama saati teyidi |
| 11 | Gündem kaynağını ilk ajansa kadar izleme, mükerrer haber kümeleri, düzeltme ve geri çekme | Tek olaydan birden fazla teyit üretilmemesi |
| 12 | Haber sonrası ilk tepki, ikinci kapanış ve geri dönüş | İlk fiyat sıçramasını kovalamak ile hareketi kaçırmanın birlikte ölçümü |
| 13 | Trend, sıkışma, yatay ve şok rejimleri | Her rejimde modelin ayrı maliyetli sonucu |
| 14 | Doğrudan kırılım, tekrar test, geri çekilme ve başarısız kırılım | Tek tek karşılaştırma, avantaj göstermeyen kuralın elenmesi |
| 15 | ADX/DI, VWAP, hareket verimi, hacim profili, volatilite yüzdeliği | Aynı verinin tekrar oy olarak sayılmaması, gerçek hacim gerekli |
| 16 | Piyasa yapısına göre stop, ilk engel ve hedef, süreye göre çıkış | Sabit dolar hedefiyle aynı veri üzerinde karşılaştırma |
| 17 | Hareketli korelasyon, USD duyarlılığı ve toplam risk bütçesi | Benzer senaryoların ortak şokta kaybının ölçülmesi |
| 18 | Her sinyalde en iyi ve en kötü ara hareket, hedefe varış dağılımı | Tahmini vade ve stopun gerçek dağılımla kalibrasyonu |
| 19 | Kaydırmalı zaman testleri, ayrılmış son dönem, maliyet şoku, blok örnekleme | Aynı döneme tekrar ayar yapılmaması, belirsizlik aralığı raporu |
| 20 | Sürüm bazlı karşılaştırma, veri gecikme alarmları, otomatik geri dönüş | Hatalı sürümde yayın tekrarı ve eski veriyle işlem olmaması |

**Yayın eşiği önerisi** — İlk kontrol için en az 100 kapanmış ileri dönem adayı ve farklı piyasa koşulları bekleyin. Bu sayı tek başına yeterlilik kanıtı değildir. Yeterli örneklemle maliyet sonrası ortalama R için zaman kümeli güven aralığının alt sınırı sıfırın üzerinde kalmalı. İki kat maliyet, gecikmeli giriş, belirsiz işlemlerin zarar sayılması ve en iyi ürünün kaldırılması gibi testlerde sonuç incelenmeli. Hedef tutmadığında model otomatik olarak etkinleştirilmemeli.

## Kaynaklar

- [BLS resmî takvimi](https://www.bls.gov/schedule/news_release/bls.ics)
- [Fed toplantı takvimi](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [EIA petrol dengesi](https://www.eia.gov/finance/markets/crudeoil/balance.php)
- [Performans iddialarını değerlendirme](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-47)
