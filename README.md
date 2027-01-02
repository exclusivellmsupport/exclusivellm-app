# exclusivellm-app
Exclusive LLM website - exclusivellm.app

## Sayfaları üretme
Sayfalar elle düzenlenmez. Kaynak: `_src/index.html` (iki dilli şablon) ve `_src/apps.json` (üretimdeki oyunların sayfaları).
Değişiklikten sonra `python _src/build.py` çalıştır; `index.html`, `en/`, oyun klasörleri, `sitemap.xml` ve `robots.txt` yeniden üretilir.

## Ana sayfa düzeni (29.12.2026)
- Sıra: açılış, Oyunlarımız, Yolda, Yenilikler (son 3), Felsefemiz, Fark, sayaçlar, İletişim. Oyunlar bilerek üstte: sosyal medyadan gelen ziyaretçi oyunu hemen bulsun.
- Oyun kartı `<article class="app rv" data-cat="puzzle|quiz|fun|tool">`; süzme düğmeleri `.filters` (`assets/app.js`). Yeni kart eklerken `data-cat` yaz, yoksa süzünce görünmez.
- Oyun kartlarının sırası önemlidir: telefonda ilk üç kart büyük görselle, sonrakiler görselsiz kısa kart olarak çıkar (sayfa kısalsın diye). En çok tanıtılan oyunlar ilk üçte dursun. Son satırda tek kalan kart kendiliğinden yatay ve tam genişlik olur.
- Altbilgi sütunludur: marka + sosyal hesaplar, Oyunlar (en çok tanıtılan beş oyun; şablonda elle), Keşfet, Hakkımızda. Sayaçlardaki "App Store'da yayında" sayısı `platforms.json`'dan gelir.
- Uygulama adı küçük üst başlıkta (`.eyebrow`) yazılıyorsa `lang="en"` verilir (`build.py` `LATIN_NAMES`); yoksa Türkçe sayfada "QUİZMORA" olur.
- "Yenilikler" bölümünü build `data-latest` yerine `updates.json`'dan koyar (uygulama başına en yeni girdi).
- `/indir/` sırası `build.py` `INDIR_FIRST`: sosyal medyada o dönem en çok tanıtılan oyunlar önce.
- Telefonda (≤680 px) üst menüde yalnızca Oyunlar + Yenilikler görünür; sosyal simgeler İletişim ve altbilgidedir. CSS/JS değişince şablondaki `?v=` numarasını artır.

## Üst bölümdeki telefon (29.12.2026)
- Telefonda çizim değil **gerçek oynanış** döner: Topple Isles, Quizmora, CookTour, Wordsky, Sudora. Kullanıcı kararı: BlockNest ve BlockFour gibi oyunlar burada gösterilmez; yalnızca görüntüsü en güçlü oyunlar girer.
- Şablonda her oyun bir `.scene` satırıdır (`data-k`, `data-name`, `data-icon`, `data-href`, `data-genre="TR|EN|ES"`; dili eksik oyunda `data-langs="tr en"`, yatay oyunda `data-land` → telefon yan döner). Klip `img/hero/<data-k>-<dil>.mp4`, kapak `.webp`.
- Yenileme: `_src/hero/hero_capture.ps1 -Game topple -Langs tr,en,es` (oyunu geçici kopyada kaydeder), sonra `python _src/hero/hero_clips.py <ham klasör> img/hero topple`. Klip başına hedef ≤1,3 MB, 7–10 sn, sessiz.
- Sayfa yalnızca ekrandaki klibi ve sıradakini indirir; veri tasarrufu ya da azaltılmış hareket açıksa yalnızca kapak resmi görünür.

## Diller ve içerik
- Diller: TR (`/`), EN (`/en/`), ES (`/es/`). Şablon TR/EN yazılır; ES metinleri `_src/i18n_es.json` (şablondaki her `.en` öğesinin İspanyolcası), oyun ve sayfa metinleri `apps.json` / `pages.json` içindeki `"es"` blokları. Şablona yeni `.en` metni eklersen `i18n_es.json`'a da ekle (yoksa üretim uyarı verir).
- `_src/pages.json`: kategori sayfası (`/block-puzzle-games/`), basın kiti (`/press/`) ve oyun rehberleri (`/<slug>/guide/`).
- `games.json`: üretimdeki oyunların listesi; oyunlardaki "Diğer oyunlarımız" ekranı okur. `apps.json`'dan üretilir.
- Ölçüm: Cloudflare Web Analytics (çerezsiz, `CF_TOKEN` build.py'de). Play linkleri `utm_source=exclusivellm_site` taşır.

## Yenilikler (21.11.2026)
- Üretimdeki uygulamaların **önemli** güncellemeleri `_src/updates.json`'a yazılır; `python _src/build.py` şunları üretir: `/updates/` (+ `/en/`, `/es/`), her dilde Atom beslemesi `updates/feed.xml` ve her uygulama sayfasında o uygulamanın son 3 girdisi ("Yenilikler" bölümü, Özellikler ile SSS arasında). Üst menüde ve altbilgide "Yenilikler" bağlantısı var.
- Girdi: `app` (apps.json slug, yalnızca üretimdekiler), `version`, `date` (üretimde yayına girdiği gün), `type` (`launch` | `feature` | `content` | `look`), `tr`/`en`/`es` → `title` + `items`. Yalnızca oyuncunun fark edeceği değişiklikler yazılır; reklam ayarı, kütüphane, imza, iç düzeltme yazılmaz. Kurallar dosyanın başındaki `_aciklama`da; build hatalı girdide siteyi üretmez.
- Bir uygulama üretime geçtiğinde `launch` girdisi eklenir. Girdinin bağlantısı `/updates/#<app>-<sürüm>`; yayına giren girdinin uygulama + sürümü değiştirilmez.

## "Yolda" kartları (20.11.2026)
Kapalı testteki uygulamanın kartında görselin üstüne rozet konmaz (görseldeki yazıyla çakışıyordu). Etiket uygulama adının yanında durur:
`<h3>Uygulama Adı <span class="soon-pill"><span class="tr">YAKINDA</span><span class="en">COMING SOON</span></span></h3>` (ES: `PRÓXIMAMENTE`, `i18n_es.json`).

**Sıralama (20.12.2026, kullanıcı kararı):** Play'de üretimde ya da App Store'da yayında olan uygulama "Oyunlarımız"da (`article.app`) durur; ikisinde de yayında olmayan "Yolda"da (`testcard`) kalır. Yalnızca App Store'da olan kartta Play düğmesi ve "hakkında" bağlantısı yoktur; düğme `<a class="play ios" data-asbtn="<slug>"></a>` yazılır, build platforms.json'dan doldurur. App Store'a ya da Play üretimine geçen kart "Yolda"da kalırsa build hata verir. Play'de olup App Store'da olmayan uygulamada "App Store'da yakında" rozeti çıkar (`ios_birakildi` olan hariç). Kapalı testteki uygulamada bu rozet, iOS derlemesi TestFlight'a yüklenince çıkar; App Store incelemesine gönderilmesi beklenmez (02.01.2027, kullanıcı kararı).

## Oyun sayfalarında Play bandı ve QR (20.11.2026)
`build.py` her oyun sayfasına masaüstü için Play QR kodu (`img/qr/<slug>-<dil>.svg`, `utm_medium=qr`) ve yalnızca Android'de görünen alt bant (`#getbar`, `utm_campaign=site_<slug>_banner`, `assets/app.js`) ekler. QR için `pip install segno`.
`pages.json` → `hubs`: ek arama sayfaları (ör. `/offline-games/` "İnternetsiz oyunlar").

## SEO paketi (24.11.2026)
- **Rehberler:** `pages.json` → `guides` (tek oyuna bağlı makale, isteğe bağlı `faq`) ve `hubs` (birden çok oyun, karşılaştırma tablosu). Yol `<oyun>/guide/` değilse de rehber olabilir (ör. `how-to-play-2048/`). `/guides/` dizini, oyun sayfalarındaki "Bu oyunla ilgili rehberler" bölümü ve altbilgideki "Rehberler ve ipuçları" bağlantısı otomatik üretilir. Rehberi olmayan oyuna "İpuçları" bağlantısı verilmez.
- **İçerik kuralları:** her dil ≥800 kelime, yalnızca koddan doğrulanmış oyun bilgisi, rakip marka başlıkta yok, "reklamsız" yok, sağlık iddiası yok, ilgisiz anahtar kelime yok (Google spam politikası).
- **Oyun sayfası H1'i:** ad + anahtar kelimeli alt başlık (`apps.json` → `h1_sub`, yoksa başlığın `:` sonrası). Ana sayfa H1'i hero'daki küçük etiket ("Android için ücretsiz bulmaca ve zekâ oyunları"); büyük döner yazı `p.hero-title`.
- **lastmod** yalnızca `<main>` + başlık/açıklama değişince ilerler (ortak menü/altbilgi değişikliği tüm sayfaları "yeni" göstermez).
- **IndexNow:** anahtar dosyası kökte `4cf25974ad6d42acc2d747e65442700b.txt` (silme). Site yayına girdikten sonra PowerShell'den `python _src/indexnow.py` (bugün değişenler) ya da `--all`. Bing, Yandex, Seznam, Naver, Yep'e bildirir; Google için Search Console kullanılır.

## Gizlilik ve güvenlik (30.11.2026, güvenlik ve KVKK denetimi)
- **Gizlilik / KVKK aydınlatma metni:** `/privacy/` (+ `/en/`, `/es/`), kaynak `_src/privacy.json`, altbilgide "Gizlilik ve KVKK". Siteye yeni bir veri işleme eklenirse (analitik, form, çerez, gömülü içerik, yeni hizmet sağlayıcı) metin aynı işte güncellenir ve `updated` ilerletilir. Rapor: `APK\_raporlar\reports\Guvenlik ve KVKK denetimi 2026-11-30.md`.
- **Üçüncü taraf kaynak yok:** yazı tipleri `assets/fonts/` (Inter + Sora, OFL; `assets/fonts.css`), YouTube küçük resimleri `img/yt/<id>.jpg` (build ilk üretimde indirir). Sayfaya `fonts.googleapis.com`, `i.ytimg.com` gibi dış kaynak eklenmez; yalnızca Cloudflare istatistik betiği ve tıklanınca açılan `youtube-nocookie.com` videosu dışarıya gider.
- **CSP:** şablonun `<head>`'inde `Content-Security-Policy` meta etiketi (betik yalnızca site + `static.cloudflareinsights.com`, çerçeve yalnızca `youtube-nocookie.com`). Yeni bir dış kaynak gerekirse önce CSP'ye eklenir, yoksa tarayıcı engeller. `/go/` sayfalarındaki satır içi betik CSP'de sha256 ile izinlidir (build hesaplar). Şablona satır içi `<script>` eklenmez; kod `assets/app.js`'e yazılır.
- **security.txt:** `/.well-known/security.txt` (build üretir; `_config.yml` → `include`). `SECURITY_TXT_EXPIRES` bir yılda dolar, build 45 gün kala uyarır.
