"""Public feed endpoints only. No shared credentials, state or imports from other bots."""
from urllib.parse import urlparse,quote
DIRECT = [["Fed","https://www.federalreserve.gov/feeds/press_all.xml"],
["BLS","https://www.bls.gov/feed/bls_latest.rss"],
["BEA","https://apps.bea.gov/rss/rss.xml"],
["ECB","https://www.ecb.europa.eu/rss/press.html"],
["TCMB","https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Bottom%2BMenu/Diger/RSS/Basin%2BDuyurulari"],
["BoE","https://www.bankofengland.co.uk/rss/news"],
["EIA","https://www.eia.gov/rss/todayinenergy.xml"],
["SEC","https://www.sec.gov/news/pressreleases.rss"],
["AA","https://www.aa.com.tr/tr/rss/default?cat=ekonomi"],
["TRT Haber","https://www.trthaber.com/ekonomi_articles.rss"],
["Habertürk Ekonomi","https://www.haberturk.com/rss/ekonomi.xml"],
["Bank of Japan","https://www.boj.or.jp/en/rss/whatsnew.xml"],
["UN News Economic Development","https://news.un.org/feed/subscribe/en/news/topic/economic-development/feed/rss.xml"],
["Fed konuşmaları","https://www.federalreserve.gov/feeds/speeches_and_testimony.xml"],
["FRED Blog","https://fred.stlouisfed.org/blog/rss/"],
["BIS","https://www.bis.org/doclist/all_pressrels.rss"],
["BoC","https://www.bankofcanada.ca/content_type/press-releases/feed/"],
["Destatis","https://www.destatis.de/SiteGlobals/Functions/RSSFeed/DE/RSSNewsfeed/Aktuell.xml"],
["Eurostat","https://ec.europa.eu/eurostat/news/euro-indicators?_estatsearchportlet_WAR_estatsearchportlet_INSTANCE_OaTpFrwlabNK_collection=CAT_PREREL&_estatsearchportlet_WAR_estatsearchportlet_INSTANCE_OaTpFrwlabNK_pageNumber=1&_estatsearchportlet_WAR_estatsearchportlet_INSTANCE_OaTpFrwlabNK_pageSize=11&_estatsearchportlet_WAR_estatsearchportlet_INSTANCE_OaTpFrwlabNK_sort=lastUpdateDate&p_p_cacheability=cacheLevelPage&p_p_id=estatsearchportlet_WAR_estatsearchportlet_INSTANCE_OaTpFrwlabNK&p_p_lifecycle=2&p_p_mode=view&p_p_resource_id=atom&p_p_state=normal"],
["Ekonomim","https://www.ekonomim.com/rss"],
["NTV Ekonomi","https://www.ntv.com.tr/ekonomi.rss"],
["Strateji ve Bütçe Başkanlığı","https://www.sbb.gov.tr/feed/"],
["Bloomberg HT","https://www.bloomberght.com/rss/tum-haberler.xml"],
["Dünya Gazetesi","https://www.dunya.com/rss?dunya"],
["Koin Bülteni","https://koinbulteni.com/feed"],
["Bitcoin Sistemi","https://www.bitcoinsistemi.com/feed/"],
["CoinTürk","https://coin-turk.com/feed"],
["Investing.com Türkiye","https://tr.investing.com/rss/news_14.rss"],
["Paratic","https://paratic.com/feed/"],
["Midas","https://www.getmidas.com/feed/"],
["Finans Gündem","https://finansgundem.com.tr/rss"],
["Borsatek","https://www.borsatek.com/feed/"],
["Uzmancoin","https://uzmancoin.com/feed/"],
["BTCHaber","https://www.btchaber.com/feed/"],
["Coinkolik","https://www.coinkolik.com/feed/"],
["Milliyet Son Dakika","https://www.milliyet.com.tr/rss/rssnew/sondakikarss.xml"],
["Cumhuriyet Ekonomi","https://www.cumhuriyet.com.tr/rss/ekonomi"],
["Sabah Ekonomi","https://www.sabah.com.tr/rss/ekonomi.xml"],
["Sözcü Ekonomi","https://www.sozcu.com.tr/rss/ekonomi.xml"],
["Ensonhaber Ekonomi","https://www.ensonhaber.com/rss/ekonomi.xml"],
["The Guardian Business","https://www.theguardian.com/us/business/rss"],
["CNBC Economy","https://www.cnbc.com/id/20910258/device/rss/rss.html"],
["CoinDesk","https://www.coindesk.com/arc/outboundfeeds/rss/"],
["Fed kararları","https://www.federalreserve.gov/feeds/press_monetary.xml"],
["TRT Dünya","https://www.trthaber.com/dunya_articles.rss"],
["AA Dünya","https://www.aa.com.tr/tr/rss/default?cat=dunya"],
["NTV Dünya","https://www.ntv.com.tr/dunya.rss"],
["Cointelegraph","https://cointelegraph.com/rss"],
["CNBC ABD","https://www.cnbc.com/id/15837362/device/rss/rss.html"],
["Guardian Dünya","https://www.theguardian.com/world/rss"],
["Rota Borsa","https://rotaborsa.com/feed/"],
["Para Analiz","https://www.paraanaliz.com/feed/"],
["Para Medya","https://www.paramedya.com.tr/feed/"],
["Diken","https://www.diken.com.tr/kategori/ekonomi/feed/"],
["T24","https://t24.com.tr/rss/haber/ekonomi"],
["CNN Türk","https://www.cnnturk.com/feed/rss/ekonomi/news"],
["ABD Hazine","https://home.treasury.gov/news/press-releases/feed"],
["MarketWatch","https://feeds.content.dowjones.io/public/rss/mw_topstories"],
["Financial Times","https://www.ft.com/world?format=rss"],
["BBC","https://feeds.bbci.co.uk/news/business/rss.xml"],
["Yahoo Finance","https://finance.yahoo.com/news/rssindex"],
["Fortune","https://fortune.com/feed/"],
["OilPrice","https://oilprice.com/rss/main"],
["The Block","https://www.theblock.co/rss.xml"],
["Bloomberg HT RSS","https://www.bloomberght.com/rss"],
["CNBC-e RSS","https://www.cnbce.com/rss"],
["Ekonomim RSS","https://www.ekonomim.com/export/rss"],
["Dünya RSS","https://www.dunya.com/rss"],
["Foreks RSS","https://www.foreks.com/rss"],
["Investing Genel","https://tr.investing.com/rss/news.rss"],
["Enerji Günlüğü RSS","https://www.enerjigunlugu.net/rss"],
["DW Türkçe","https://rss.dw.com/rdf/rss-tur-all"],
["BBC Türkçe","https://feeds.bbci.co.uk/turkce/rss.xml"],
["BLS TÜFE","https://www.bls.gov/feed/cpi.rss"],
["AA Enerji","https://www.aa.com.tr/tr/rss/default?cat=enerji"],
["Cointelegraph TR","https://tr.cointelegraph.com/rss"]]
SITES = ["kap.org.tr","spk.gov.tr","borsaistanbul.com","tuik.gov.tr","hmb.gov.tr","bddk.org.tr","ticaret.gov.tr","tmsf.org.tr","epdk.gov.tr","rekabet.gov.tr","iso.org.tr","ito.org.tr","tim.org.tr","tobb.org.tr","tbb.org.tr","foreks.com","cnbce.com","hurriyet.com.tr","bloomberg.com","reuters.com","borsagundem.com.tr","borsamatik.com.tr","halkarz.com","fintables.com","patronlardunyasi.com","ekonomist.com.tr","forbes.com.tr","gazeteoksijen.com","isyatirim.com.tr","mynet.com","iha.com.tr","dha.com.tr","haberglobal.com.tr","tr.euronews.com","resmigazete.gov.tr","enerjigunlugu.net","doviz.com","imf.org","worldbank.org","oecd.org","opec.org","iea.org","kitco.com"]

def domain(url):
    host=urlparse(url).hostname or ''
    return host.removeprefix('www.')

def feeds(original):
    result={url:name for name,url in original.items()}
    for name,url in DIRECT:
        result.setdefault(url,name.replace(' RSS',''))
    return [(name,url) for url,name in result.items()]

def indexed(domain_name):
    tr=domain_name.endswith('.tr') or domain_name in ('foreks.com','doviz.com','fintables.com','cnbce.com')
    lang='tr&gl=TR&ceid=TR:tr' if tr else 'en-US&gl=US&ceid=US:en'
    return 'https://news.google.com/rss/search?q='+quote('site:'+domain_name+' when:1d')+'&hl='+lang
