"""exclusivellm.app üretici.

Kaynak: _src/index.html (iki dilli şablon: <span class="tr"> / <span class="en">) + _src/apps.json (üretimdeki oyunların sayfaları).
Çıktı (deponun kökü): index.html (TR), en/index.html (EN), <slug>/index.html, en/<slug>/index.html, sitemap.xml, robots.txt.

Kullanım:  python _src/build.py
Şablonu ya da apps.json'u değiştirdikten sonra her zaman çalıştır; çıktı dosyalarını elle düzenleme.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import html
import json
import re
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_src"

# --- Kararlı tarihler (20.11.2026) ------------------------------------------------------------------
# sitemap <lastmod>, rehberlerin JSON-LD dateModified'i ve games.json "updated" yalnızca sayfanın içeriği
# (tarihler çıkarılarak) gerçekten değişince bugüne ilerler; aksi hâlde _src/lastmod.json'daki tarih kalır.
LASTMOD_FILE = SRC / "lastmod.json"
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_lastmod: dict = json.loads(LASTMOD_FILE.read_text(encoding="utf-8")) if LASTMOD_FILE.exists() else {}


def stable_date(key: str, text: str) -> str:
    h = hashlib.sha1(_DATE_RE.sub("", text).encode("utf-8")).hexdigest()
    rec = _lastmod.get(key)
    if rec and rec.get("hash") == h:
        return rec["date"]
    d = date.today().isoformat()
    _lastmod[key] = {"hash": h, "date": d}
    return d
DOMAIN = "https://exclusivellm.app"
LANGS = ("tr", "en", "es")
BASE = {"tr": "/", "en": "/en/", "es": "/es/"}
OG_LOCALE = {"tr": "tr_TR", "en": "en_US", "es": "es_ES"}

# --- Dil başına öne çıkan grafik (19.11.2026) ----------------------------------------------------------
# img/<ad>-feature.jpg temel dosyadır; img/<ad>-feature-<dil>.jpg varsa o dilin sayfalarında (görsel, og:image,
# JSON-LD, games.json) o kullanılır. Yazılı grafik her dilde o dilin yazısıyla görünmeli: denetim aşağıda.
FEATURE_BASE_LANG = {"woodoraclassic-feature.jpg": "tr", "blockfour-feature.jpg": "tr", "felekora-feature.jpg": "tr"}  # belirtilmeyen: "en"
FEATURE_ONE_FOR_ALL = {  # yalnızca logo/marka yazısı olan, her dilde aynı kalabilen grafikler
    # toppleisles-feature.jpg 20.11.2026'dan beri dil başına yazılı (Kule Yıkma / Cannon Smash / Cañón y Torres)
}
FEATURE_MISSING_OK = {  # (grafik, dil): uygulamada o dil yok, İngilizcesi gösterilir
    ("wordsky-feature.jpg", "es"): "Wordsky yalnızca TR/EN",
    ("quiz-feature.jpg", "es"): "Exclusive Quiz yalnızca TR/EN",
    ("quizmora-feature.jpg", "es"): "Quizmora yalnızca TR/EN",
    ("glowords-feature.jpg", "es"): "Glowords yalnızca TR/EN",
    ("felekora-feature.jpg", "en"): "Felekora yalnızca TR",
    ("felekora-feature.jpg", "es"): "Felekora yalnızca TR",
}
_FEATURE_RE = re.compile(r"([\w-]+-feature)\.jpg")


def feature_for(name: str, lang: str) -> str:
    stem = name.rsplit(".", 1)[0]
    cand = f"{stem}-{lang}.jpg"
    return cand if (ROOT / "img" / cand).exists() else name


def localize_features(text: str, lang: str) -> str:
    return _FEATURE_RE.sub(lambda m: feature_for(m.group(0), lang), text)


def check_features() -> list[str]:
    """Sitede kullanılan her yazılı grafiğin her dilde doğru yazılı sürümü var mı?"""
    used = set(_FEATURE_RE.findall((SRC / "index.html").read_text(encoding="utf-8")))
    used |= {a["feature"].rsplit(".", 1)[0] for a in json.loads((SRC / "apps.json").read_text(encoding="utf-8"))}
    errors = []
    for stem in sorted(used):
        base = stem + ".jpg"
        if base in FEATURE_ONE_FOR_ALL:
            continue
        for lang in LANGS:
            if (ROOT / "img" / f"{stem}-{lang}.jpg").exists() or FEATURE_BASE_LANG.get(base, "en") == lang \
                    or (base, lang) in FEATURE_MISSING_OK:
                continue
            errors.append(f"{base}: '{lang}' sayfası için img/{stem}-{lang}.jpg yok (temel dosya '{FEATURE_BASE_LANG.get(base, 'en')}' yazılı)")
    return errors


# --- Uygulama adı = canlı Play adı (19.11.2026) -----------------------------------------------------------
# apps.json'daki "name", Play başlığının ":"'dan önceki kısmıyla harfi harfine aynı olmalı (ör. BlockFour tek kelime,
# iki kelime değil). Ağ yoksa uyarı verilir, site yine üretilir; uyuşmazlık varsa site üretilmez.
def play_titles(pkg: str) -> dict[str, str]:
    import urllib.request
    out = {}
    for hl in LANGS:
        req = urllib.request.Request(f"https://play.google.com/store/apps/details?id={pkg}&hl={hl}&gl=US",
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            m = re.search(r'<title id="main-title">([^<]*)', r.read().decode("utf-8", "replace"))
        if m:
            out[hl] = html.unescape(m.group(1)).rsplit(" - ", 1)[0].strip()
    return out


def check_names(apps: list[dict]) -> list[str]:
    errors = []
    texts = "\n".join((SRC / f).read_text(encoding="utf-8") for f in ("apps.json", "pages.json", "index.html", "build.py", "i18n_es.json", "updates.json")
                      if (SRC / f).exists())
    texts += "\n".join(f.read_text(encoding="utf-8") for f in ROOT.glob("*-privacy.html"))  # elle yazılan gizlilik sayfaları
    for a in apps:
        name = a["name"]
        try:
            titles = play_titles(a["package"])
        except Exception as e:  # ağ yok
            print(f"UYARI: {name} için Play başlığı okunamadı ({e}); ad denetimi atlandı")
            titles = {}
        for hl, t in titles.items():
            if t.split(":")[0].strip() != name:
                errors.append(f"{a['slug']}: apps.json adı '{name}', Play ({hl}) başlığı '{t}'")
        # aynı adın boşluklu/boşluksuz başka yazımı (ör. iki kelimeli yazım)
        squashed = name.replace(" ", "")
        pat = re.compile(r"\b" + r"\s*".join(map(re.escape, squashed)) + r"\b")
        wrong = sorted({m.group(0) for m in pat.finditer(texts) if m.group(0) != name})
        if wrong:
            errors.append(f"{a['slug']}: kaynaklarda yanlış yazım {wrong} (doğrusu '{name}')")
    return errors


HOME = {
    "tr": {
        "title": "Exclusive LLM: Ücretsiz Bulmaca ve Zekâ Oyunları (Android)",
        "description": "Android için ücretsiz bulmaca ve zekâ oyunları: BlockFour, BlockNest, Woodora Classic, Exclusive Quiz, Neon Eco-Grid, Legion Charge, Topple Isles, Wordsky, Sudora, CookTour, Quizmora; video, ses ve fotoğraf için ExStudio. Ölçülü reklam, sade tasarım.",
    },
    "en": {
        "title": "Exclusive LLM: Free Puzzle & Brain Games for Android",
        "description": "Free puzzle and brain games for Android: BlockFour, BlockNest, Woodora Classic, Exclusive Quiz, Neon Eco-Grid, Legion Charge, Topple Isles, Wordsky, Sudora, CookTour and Quizmora, plus ExStudio for video, audio and photo. Measured ads, clean design.",
    },
    "es": {
        "title": "Exclusive LLM: juegos de puzzles gratis para Android",
        "description": "Juegos de puzzles y de lógica gratis para Android: BlockFour, BlockNest, Woodora Classic, Exclusive Quiz, Neon Eco-Grid, Legion Charge, Topple Isles, Wordsky, Sudora, CookTour y Quizmora, y ExStudio para video, audio y fotos.",
    },
}
UI = {
    "tr": {"home": "Ana sayfa", "games": "Oyunlar", "shots": "Ekran görüntüleri", "video": "Tanıtım videosu",
           "watch": "Videoyu oynat", "features": "Özellikler", "faq": "Sık sorulan sorular", "others": "Diğer oyun ve uygulamalarımız",
           "eyebrow_media": "Oyundan kareler", "eyebrow_play": "Oynanış", "eyebrow_faq": "Merak edilenler",
           "eyebrow_more": "Exclusive LLM", "free": "Google Play'de ücretsiz",
           "open": "Aç", "close": "Kapat", "qr": "Telefonunla tara, Google Play'de aç"},
    "en": {"home": "Home", "games": "Games", "shots": "Screenshots", "video": "Trailer",
           "watch": "Play video", "features": "Features", "faq": "Frequently asked questions", "others": "More of our games and apps",
           "eyebrow_media": "In the game", "eyebrow_play": "Gameplay", "eyebrow_faq": "Questions", "eyebrow_more": "Exclusive LLM",
           "free": "Free on Google Play", "open": "Open", "close": "Close", "qr": "Scan with your phone to open Google Play"},
    "es": {"home": "Inicio", "games": "Juegos", "shots": "Capturas de pantalla", "video": "Tráiler",
           "watch": "Reproducir video", "features": "Características", "faq": "Preguntas frecuentes", "others": "Nuestros otros juegos y apps",
           "eyebrow_media": "En el juego", "eyebrow_play": "En acción", "eyebrow_faq": "Preguntas", "eyebrow_more": "Exclusive LLM",
           "free": "Gratis en Google Play", "open": "Abrir", "close": "Cerrar", "qr": "Escanea con tu móvil para abrir Google Play"},
}


GENRE = {"PuzzleGame": "Puzzle", "StrategyGame": "Strategy", "ArcadeGame": "Arcade", "TriviaGame": "Trivia",
         "CasualGame": "Casual", "ActionGame": "Action", "BoardGame": "Board"}
# Oyun olmayan uygulamalar (28.11.2026, ExStudio): apps.json "category" GENRE'de yoksa uygulama sayılır;
# JSON-LD VideoGame değil SoftwareApplication olur, sayfadaki "Oyundan kareler / Oynanış" etiketleri uygulamaya göre yazılır.
APP_UI = {"tr": {"eyebrow_media": "Uygulamadan kareler", "eyebrow_play": "Tanıtım"},
          "en": {"eyebrow_media": "In the app", "eyebrow_play": "Overview"},
          "es": {"eyebrow_media": "En la app", "eyebrow_play": "Presentación"}}


def is_game(app: dict) -> bool:
    return app["category"] in GENRE


def esc(s: str) -> str:
    return html.escape(s, quote=True)


_ES_MAP: dict[str, str] | None = None


def es_map() -> dict[str, str]:
    """_src/i18n_es.json: şablondaki her .en öğesinin iç HTML'i -> İspanyolcası."""
    global _ES_MAP
    if _ES_MAP is None:
        items = json.loads((SRC / "i18n_es.json").read_text(encoding="utf-8"))
        _ES_MAP = {BeautifulSoup(i["en"], "html.parser").decode(): i["es"] for i in items}
    return _ES_MAP


def page_soup(lang: str) -> BeautifulSoup:
    """Şablonu tek dile indirger, yolları köke göre mutlak yapar.
    Şablon TR/EN yazılır; ES sürümü .en öğelerinin _src/i18n_es.json ile çevrilmesiyle üretilir."""
    raw = (SRC / "index.html").read_text(encoding="utf-8").replace("{{base}}", BASE[lang])
    soup = BeautifulSoup(raw, "html.parser")
    if lang == "es":
        for el in soup.select(".tr"):
            el.decompose()
        m, missing = es_map(), []
        for el in soup.select(".en"):
            key = el.decode_contents()
            if key in m:
                el.clear()
                el.append(BeautifulSoup(m[key], "html.parser"))
            elif el.parent is not None:
                missing.append(key[:60])
        for el in soup.select(".en"):
            el["class"] = ["es" if c == "en" else c for c in el["class"]]
        if missing:
            print("UYARI: İspanyolcası olmayan metinler:", missing)
    else:
        for el in soup.select(".tr, .en, .es"):
            if not el.decomposed and lang not in el.get("class", []):
                el.decompose()
    soup.html["lang"] = lang
    soup.body["data-lang"] = lang
    for tag, attr in (("img", "src"), ("link", "href"), ("script", "src"), ("a", "href")):
        for el in soup.find_all(tag):
            v = el.get(attr)
            if v and re.match(r"^(img|assets)/", v):
                el[attr] = "/" + v
    return soup


def set_lang_switch(soup: BeautifulSoup, lang: str, path: str) -> None:
    """path: dil önekinden sonraki yol, örn. '' ya da 'blocknest/'."""
    box = soup.select_one(".lang")
    box.clear()
    for l in LANGS:
        a = soup.new_tag("a", href=BASE[l] + path, hreflang=l)
        a["lang"] = l
        if l == lang:
            a["class"] = "on"
            a["aria-current"] = "page"
        a.string = l.upper()
        box.append(a)


def set_head(soup: BeautifulSoup, lang: str, path: str, title: str, desc: str, image: str, ld: list[dict]) -> None:
    image = feature_for(image, lang)
    # sayfadaki öne çıkan grafikler o dilin sürümüne (img src, style="--img:url(...)")
    for el in soup.select("img[src*='-feature'], [style*='-feature']"):
        for attr in ("src", "style"):
            if el.get(attr):
                el[attr] = localize_features(el[attr], lang)
    head = soup.head
    keep_tags = []
    for el in list(head.children):
        if getattr(el, "name", None) is None:
            el.extract()
            continue
        n = el.name
        if n == "title" or (n == "meta" and (el.get("name") in ("description", "twitter:card") or el.get("property", "").startswith("og:"))) \
                or (n == "link" and el.get("rel") in (["canonical"], ["alternate"])) or (n == "script" and el.get("type") == "application/ld+json"):
            el.decompose()
        else:
            keep_tags.append(el.extract())
    url = DOMAIN + BASE[lang] + path
    parts = [
        '<meta charset="utf-8">',
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
        f'<link rel="canonical" href="{url}">',
    ]
    for l in LANGS:
        parts.append(f'<link rel="alternate" hreflang="{l}" href="{DOMAIN + BASE[l] + path}">')
    parts.append(f'<link rel="alternate" hreflang="x-default" href="{DOMAIN + BASE["en"] + path}">')
    parts += [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Exclusive LLM">',
        f'<meta property="og:locale" content="{OG_LOCALE[lang]}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:image" content="{DOMAIN}/img/{image}">',
        f'<meta property="og:url" content="{url}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    frag = BeautifulSoup("\n".join(parts), "html.parser")
    head.clear()
    head.append("\n  ")
    for el in [e for e in frag.contents if getattr(e, "name", None)]:
        if el.name == "meta" and el.get("charset"):
            continue
        head.append(el)
        head.append("\n  ")
    for el in keep_tags:
        if el.name == "meta" and el.get("charset"):
            head.insert(0, el)
            continue
        head.append(el)
        head.append("\n  ")
    for obj in ld:
        s = soup.new_tag("script", type="application/ld+json")
        s.string = localize_features(json.dumps(obj, ensure_ascii=False), lang)
        head.append(s)
        head.append("\n")


def org_ld() -> dict:
    return {"@context": "https://schema.org", "@type": "Organization", "@id": DOMAIN + "/#org", "name": "Exclusive LLM", "url": DOMAIN + "/",
            "logo": DOMAIN + "/img/logo.png", "email": "support@exclusivellm.app",
            "sameAs": ["https://www.instagram.com/exclusive.llm/", "https://www.tiktok.com/@exclusivellm",
                       "https://www.youtube.com/@Exclusivellm", "https://x.com/exclusivellm",
                       "https://www.facebook.com/profile.php?id=61597099824655"]}


def website_ld(lang: str) -> dict:
    """Google bu işaretlemeyi arama sonuçlarındaki site adı için kullanır."""
    return {"@context": "https://schema.org", "@type": "WebSite", "name": "Exclusive LLM",
            "alternateName": ["Exclusive LLM Games", "exclusivellm.app"], "url": DOMAIN + "/", "inLanguage": lang}


def games_ld(apps: list[dict], lang: str) -> dict:
    return {"@context": "https://schema.org", "@type": "ItemList", "name": UI[lang]["games"],
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": a["name"],
                                 "url": DOMAIN + BASE[lang] + a["slug"] + "/"} for i, a in enumerate(apps)]}


PLAY_PREFIX = "https://play.google.com/store/apps/details?id="


def tag_play_links(soup: BeautifulSoup, page: str, lang: str) -> None:
    """Play linklerine UTM ekler (Play Console > Mağaza girişi edinme raporunda 'exclusivellm_site' olarak görünür)
    ve app.js'in tıklama ölçümü için data-play / data-page özniteliklerini koyar."""
    for a in soup.select(f'a[href^="{PLAY_PREFIX}"]'):
        pkg = a["href"][len(PLAY_PREFIX):].split("&")[0]
        a["href"] = (f"{PLAY_PREFIX}{pkg}&utm_source=exclusivellm_site&utm_medium=website"
                     f"&utm_campaign=site_{page}&utm_content={lang}")
        a["data-play"] = pkg
        a["data-page"] = page


# --- Mağaza durum rozetleri (28.11.2026, kullanıcı isteği: "yakında iOS'ta, şimdi Play Store'da") -----------
# Tek kaynak _src/platforms.json. Şablondaki ve üretilen sayfalardaki <div class="pstat" data-status="<slug>">
# öğeleri burada doldurulur. "App Store'da yakında" (kullanıcı 28.11: "iOS yerine App Store") iOS derlemesi TestFlight'a yüklenmiş ya da incelemeye gönderilmiş uygulamada yazar (02.01.2027 kullanıcı kararı);
# App Store'da yayında olmayan bir uygulamaya App Store linki verilmez (Apple logosu/rozeti çizilmez).
_PLATFORMS_JSON: dict = json.loads((SRC / "platforms.json").read_text(encoding="utf-8"))
PLATFORMS: dict = _PLATFORMS_JSON["apps"]
# App Store Connect > Analytics > kampanya linki üreticisindeki "pt" (sağlayıcı belirteci). Varsa /go/ linklerinin
# App Store hedefine pt + ct=<kod> eklenir ve App Store Connect "Kampanyalar" raporu paylaşım başına indirme gösterir.
APPLE_PT: str = str(_PLATFORMS_JSON.get("apple_provider_token", "")).strip()
STATUS_TEXT = {
    "tr": {"play": "Google Play'de", "test": "Google Play'de yakında", "yakinda": "App Store'da yakında", "appstore": "App Store'da"},
    "en": {"play": "On Google Play", "test": "Coming soon to Google Play", "yakinda": "Coming soon to the App Store", "appstore": "On the App Store"},
    "es": {"play": "En Google Play", "test": "Pronto en Google Play", "yakinda": "Pronto en App Store", "appstore": "En App Store"},
}
APPSTORE_PREFIX = "https://apps.apple.com/app/id"


def appstore_url(pkg: str | None, code: str = "") -> str:
    """Uygulama App Store'da yayındaysa (platforms.json ios=appstore) App Store adresi, değilse boş.
    code verilirse ve APPLE_PT varsa Apple kampanya linki (ct ≤ 40 karakter)."""
    st = next((s for s in PLATFORMS.values() if s.get("package") == pkg), None)
    if not st or st.get("ios") != "appstore":
        return ""
    url = APPSTORE_PREFIX + str(st["appstore_id"])
    if code and APPLE_PT:
        url += f"?pt={APPLE_PT}&ct={code[:40]}&mt=8"
    return url


def smart_app_banner(soup: BeautifulSoup, pkg: str) -> None:
    """Safari'nin üstteki "App Store'da aç / İndir" şeridi (Smart App Banner). Yalnızca App Store'da yayındaki
    uygulamanın sayfasına konur; Android ve masaüstünde görünmez."""
    url = appstore_url(pkg)
    if url:
        m = soup.new_tag("meta", attrs={"name": "apple-itunes-app", "content": "app-id=" + url[len(APPSTORE_PREFIX):]})
        soup.head.append(m)
        soup.head.append("\n")


def status_html(slug: str, lang: str) -> str:
    st, tx = PLATFORMS[slug], STATUS_TEXT[lang]
    chips = [f'<span class="pchip {"on" if st["android"] == "play" else "soon"}"><i aria-hidden="true"></i>{esc(tx[st["android"]])}</span>']
    # 20.12.2026 kullanıcı kararı: Play'de yayında olup App Store'da henüz olmayan uygulamada da "App Store'da yakında"
    # yazar (iOS'u bırakılmış uygulama hariç: platforms.json ios_birakildi).
    if st["ios"] == "yakinda" or (st["ios"] == "yok" and st["android"] == "play" and not st.get("ios_birakildi")):
        chips.append(f'<span class="pchip soon"><i aria-hidden="true"></i>{esc(tx["yakinda"])}</span>')
    elif st["ios"] == "appstore":
        chips.append(f'<a class="pchip on" href="{APPSTORE_PREFIX}{st["appstore_id"]}" target="_blank" rel="noopener">'
                     f'<i aria-hidden="true"></i>{esc(tx["appstore"])}</a>')
    return "".join(chips)


# Ana sayfa H1 etiketinin platform kısmı (29.11.2026): platforms.json'dan kendiliğinden. Bir uygulama App Store'da
# yayına girince "Google Play ve App Store'da" olur; yalnızca incelemede olan varsa "App Store'da yakında".
HERO_PLATFORM = {
    "tr": {"appstore": "Google Play ve App Store'da", "yakinda": "Google Play'de · App Store'da yakında", "yok": "Google Play'de"},
    "en": {"appstore": "On Google Play & the App Store", "yakinda": "On Google Play · App Store coming soon", "yok": "On Google Play"},
    "es": {"appstore": "En Google Play y en la App Store", "yakinda": "En Google Play · Pronto en la App Store", "yok": "En Google Play"},
}


def hero_platform_state() -> str:
    states = {p["ios"] for p in PLATFORMS.values()}
    return "appstore" if "appstore" in states else "yakinda" if "yakinda" in states else "yok"


def live_counts() -> dict:
    """Ana sayfa sayaçları (29.11.2026, kullanıcı isteği): Play'de üretimdeki oyun ve oyun olmayan uygulama sayısı.
    apps.json kategorisi + platforms.json android=play; yeni bir uygulama yayına girince kendiliğinden artar."""
    apps = json.loads((SRC / "apps.json").read_text(encoding="utf-8"))
    live = [a for a in apps if PLATFORMS.get(a["slug"], {}).get("android") == "play"]
    return {"games": sum(is_game(a) for a in live), "apps": sum(not is_game(a) for a in live),
            "appstore": sum(p.get("ios") == "appstore" for p in PLATFORMS.values())}


# App Store düğmesi (19.12.2026, kullanıcı isteği: "Google Play indirme linkinin yanına iOS'taki uygulamalar için
# App Store bağlantısı da ekle"). Her sayfada her Play düğmesinin (a.play) hemen yanına, uygulama App Store'da
# yayındaysa (platforms.json ios=appstore) aynı biçimde bir App Store düğmesi konur. Yayında olmayana konmaz.
APPSTORE_BTN_TEXT = {"tr": "HEMEN İNDİR", "en": "DOWNLOAD ON THE", "es": "DESCÁRGALO EN"}
APPLE_SVG = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#fff" d="M16.4 12.7c0-2.6 2.1-3.8 2.2-3.9'
             '-1.2-1.8-3.1-2-3.7-2-1.6-.2-3.1.9-3.9.9-.8 0-2-.9-3.4-.9-1.7 0-3.3 1-4.2 2.6-1.8 3.1-.5 7.7 1.3 10.2.9 1.2'
             ' 1.9 2.6 3.2 2.6 1.3-.1 1.8-.8 3.3-.8 1.6 0 2 .8 3.4.8 1.4 0 2.3-1.3 3.1-2.5 1-1.4 1.4-2.8 1.4-2.9 0 0-2.7'
             '-1-2.7-4.1zM13.9 5c.7-.9 1.2-2 1-3.2-1 .1-2.3.7-3 1.6-.7.8-1.2 2-1.1 3.1 1.2.1 2.3-.6 3.1-1.5z"/></svg>')


def add_appstore_buttons(soup: BeautifulSoup, lang: str) -> None:
    for a in soup.select(f'a.play[href^="{PLAY_PREFIX}"]'):
        pkg = a["href"][len(PLAY_PREFIX):].split("&")[0]
        url = appstore_url(pkg)
        nxt = a.find_next_sibling()
        if not url or (nxt is not None and "ios" in (nxt.get("class") or [])):
            continue
        btn = BeautifulSoup(
            f'<a class="play ios" href="{url}" target="_blank" rel="noopener" data-appstore="{esc(pkg)}">{APPLE_SVG}'
            f'<span><small>{esc(APPSTORE_BTN_TEXT[lang])}</small><b>App Store</b></span></a>', "html.parser").a
        if a.get("data-page"):
            btn["data-page"] = a["data-page"]
        a.insert_after(btn)


def fill_appstore_only_buttons(soup: BeautifulSoup, lang: str) -> None:
    """Yalnızca App Store'da yayında olan (Play'de henüz üretimde olmayan) uygulamanın ana sayfa kartındaki
    <a class="play ios" data-asbtn="<slug>"></a> düğmesini platforms.json'dan doldurur (20.12.2026)."""
    for a in soup.select("a[data-asbtn]"):
        slug = a["data-asbtn"]
        st = PLATFORMS[slug]
        a["href"] = APPSTORE_PREFIX + str(st["appstore_id"])
        a["target"], a["rel"] = "_blank", "noopener"
        a["data-appstore"] = st["package"]
        a.clear()
        a.append(BeautifulSoup(f'{APPLE_SVG}<span><small>{esc(APPSTORE_BTN_TEXT[lang])}</small><b>App Store</b></span>',
                               "html.parser"))
        del a["data-asbtn"]


def apply_status(soup: BeautifulSoup, lang: str) -> None:
    add_appstore_buttons(soup, lang)
    fill_appstore_only_buttons(soup, lang)
    counts = live_counts()
    for el in soup.select("[data-stat]"):
        el["data-count"] = str(counts[el["data-stat"]])
        del el["data-stat"]
    for el in soup.select("[data-heroplat]"):
        el.string = HERO_PLATFORM[lang][hero_platform_state()]
        del el["data-heroplat"]
    for el in soup.select("[data-status]"):
        el.clear()
        el.append(BeautifulSoup(status_html(el["data-status"], lang), "html.parser"))
        el["aria-label"] = {"tr": "Mağaza durumu", "en": "Store status", "es": "Estado en tiendas"}[lang]
        del el["data-status"]


def check_platforms(apps: list[dict]) -> list[str]:
    errors = []
    tpl = (SRC / "index.html").read_text(encoding="utf-8")
    for slug in re.findall(r'data-status="([^"]+)"', tpl):
        if slug not in PLATFORMS:
            errors.append(f"platforms.json: şablondaki '{slug}' kaydı yok")
    # 20.12.2026 kullanıcı kararı: Play'de ya da App Store'da yayında olan uygulama "Oyunlarımız"da durur; ikisinde de
    # yayında olmayan "Yolda"da (testcard) kalır. App Store'a ya da Play üretimine geçen kart yukarı taşınmalı.
    soup = BeautifulSoup(tpl, "html.parser")
    for card in soup.select("article.testcard"):
        stat = card.select_one("[data-status]")
        st = PLATFORMS.get(stat["data-status"], {}) if stat else {}
        if st.get("android") == "play" or st.get("ios") == "appstore":
            errors.append(f"index.html: '{stat['data-status']}' yayında (Play ya da App Store) ama 'Yolda' kartında; "
                          "kartı 'Oyunlarımız'a taşı (App Store'da yalnızsa düğmesi: <a class=\"play ios\" data-asbtn=\"<slug>\"></a>)")
    for a in soup.select("a[data-asbtn]"):
        if PLATFORMS.get(a["data-asbtn"], {}).get("ios") != "appstore":
            errors.append(f"index.html: '{a['data-asbtn']}' App Store'da yayında değil, App Store düğmesi konamaz")
    prod = {a["slug"] for a in apps}
    for slug, st in PLATFORMS.items():
        if st.get("android") not in ("play", "test") or st.get("ios") not in ("yok", "yakinda", "appstore"):
            errors.append(f"platforms.json '{slug}': android play|test, ios yok|yakinda|appstore olmalı")
        if st.get("ios") == "appstore" and not str(st.get("appstore_id", "")).isdigit():
            errors.append(f"platforms.json '{slug}': ios=appstore için appstore_id gerekli")
        if (slug in prod) != (st.get("android") == "play"):
            errors.append(f"platforms.json '{slug}': android durumu apps.json ile uyuşmuyor (apps.json = Play'de üretimde)")
    for slug in prod - PLATFORMS.keys():
        errors.append(f"platforms.json: '{slug}' kaydı yok")
    return errors


CF_TOKEN = "077ef39b685d4709a8f59845f57dfc06"  # Cloudflare Web Analytics (çerezsiz), hesap: dash.cloudflare.com


def add_beacon(soup: BeautifulSoup) -> None:
    s = soup.new_tag("script", defer=None, src="https://static.cloudflareinsights.com/beacon.min.js")
    s["data-cf-beacon"] = json.dumps({"token": CF_TOKEN})
    soup.body.append(s)
    soup.body.append("\n")


def write(path: Path, soup: BeautifulSoup) -> None:
    apply_status(soup, soup.html.get("lang", "tr"))
    if CF_TOKEN and not soup.select_one("script[data-cf-beacon]"):
        add_beacon(soup)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "<!doctype html>\n" + str(soup).replace("<!DOCTYPE html>", "").replace("<!doctype html>", "").lstrip()
    main = soup.find("main")  # 24.11.2026: ortak menü/altbilgi değişikliği tüm sayfaların lastmod'unu oynatmasın
    key_text = (str(main) if main else text) + (soup.title.string if soup.title else "") + str(soup.find("meta", attrs={"name": "description"}))
    d = stable_date(path.relative_to(ROOT).as_posix(), key_text)
    text = text.replace(f'"dateModified": "{date.today().isoformat()}"', f'"dateModified": "{d}"')
    path.write_text(text, encoding="utf-8")


def play_button(soup: BeautifulSoup, pkg: str):
    tpl = soup.select_one("a.play")
    btn = copy.copy(tpl)
    btn["href"] = f"https://play.google.com/store/apps/details?id={pkg}"
    return btn


def shot_size(name: str) -> tuple[int, int]:
    """Real pixel size of img/shots/<name> (avoids layout shift); falls back to 540x960."""
    try:
        from PIL import Image
        with Image.open(ROOT / "img" / "shots" / name) as im:
            return im.size
    except Exception:
        return 540, 960


def shots_for(app: dict, lang: str) -> list[str]:
    """shots is a list (same for every language) or a dict {"tr": [...], "en": [...]}."""
    s = app["shots"]
    return s.get(lang) or s.get("tr") or [] if isinstance(s, dict) else s


def qr_file(app: dict, lang: str) -> str:
    """Masaüstü ziyaretçisi için Play QR kodu (img/qr/<slug>-<dil>.svg); UTM medium=qr ile ayrı ölçülür."""
    import segno
    url = (f"{PLAY_PREFIX}{app['package']}&utm_source=exclusivellm_site&utm_medium=qr"
           f"&utm_campaign=site_{app['slug']}_qr&utm_content={lang}")
    rel = f"qr/{app['slug']}-{lang}.svg"
    out = ROOT / "img" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    segno.make(url, error="m").save(str(out), kind="svg", scale=4, border=2, dark="#0b1020", light="#ffffff", xmldecl=False)
    return rel


def get_extras(app: dict, lang: str) -> tuple[str, str]:
    """(QR kutusu, Android alt bandı) HTML'i. Bant yalnızca Android'de app.js ile görünür."""
    ui, name = UI[lang], esc(app["name"])
    qr = (f'<div class="qr-box" aria-hidden="true"><img src="/img/{qr_file(app, lang)}" alt="" width="112" height="112">'
          f'<span>{esc(ui["qr"])}</span></div>')
    bar = (f'<div class="getbar" id="getbar" hidden><img src="/img/{app["icon"]}" alt="" width="44" height="44">'
           f'<span><b>{name}</b><small>{esc(ui["free"])}</small></span>'
           f'<a class="getbar-btn" href="{PLAY_PREFIX}{app["package"]}" target="_blank" rel="noopener">{esc(ui["open"])}</a>'
           f'<button type="button" class="getbar-x" aria-label="{esc(ui["close"])}">×</button></div>')
    return qr, bar


PRIVACY_LABEL = {"tr": "Gizlilik politikası", "en": "Privacy policy", "es": "Política de privacidad"}


def yt_thumb(vid: str) -> str:
    """YouTube küçük resmi sitenin kendisinden verilir (KVKK denetimi 30.11.2026): i.ytimg.com'dan yüklenince her
    ziyaretçinin IP'si sayfa açılır açılmaz Google'a gidiyordu. Resim ilk üretimde img/yt/<vid>.jpg'ye indirilir."""
    if not re.fullmatch(r"[\w-]{6,20}", vid):
        raise SystemExit(f"Geçersiz YouTube kimliği: {vid}")
    out = ROOT / "img" / "yt" / f"{vid}.jpg"
    if not out.exists():
        import urllib.request
        try:
            with urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", timeout=30) as r:
                data = r.read()
        except OSError as e:
            raise SystemExit(f"YouTube küçük resmi indirilemedi ({vid}): {e} — PowerShell'den çalıştır (Bash'in ağı yok)")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
    return f"/img/yt/{vid}.jpg"


def h1_sub(app: dict, lang: str) -> str:
    """H1'deki anahtar kelimeli alt başlık (24.11.2026): apps.json "h1_sub", yoksa başlığın ':' ile ' | ' arası."""
    t = app[lang]
    if t.get("h1_sub"):
        return t["h1_sub"]
    title = t["title"].split(" | ")[0]
    return title.split(":", 1)[1].strip() if ":" in title else t["tagline"]


def game_main(app: dict, lang: str, apps: list[dict], has_guide: bool = False, updates_html: str = "", related_html: str = "") -> str:
    t, ui, base = app[lang], UI[lang], BASE[lang]
    if not is_game(app):
        ui = {**ui, **APP_UI[lang]}
    name = esc(app["name"])
    guide_link = (f'<a class="more" href="{base}{app["slug"]}/guide/">{esc(PAGE_UI[lang]["guide"])} <span aria-hidden="true">→</span></a>'
                  if has_guide else "")
    tags = "".join(f'<span class="tag">{esc(x)}</span>' for x in t["tags"])
    shots = "".join(
        f'<img src="/img/shots/{s}" alt="{name} {esc(ui["shots"].lower())} {i + 1}" loading="lazy" width="{shot_size(s)[0]}" height="{shot_size(s)[1]}">'
        for i, s in enumerate(shots_for(app, lang)))
    vid = app.get("video", {}).get(lang)
    video = ""
    if vid:
        video = f'''
    <section class="gp-sec">
      <div class="wrap">
        <div class="head center"><span class="eyebrow">{esc(ui["eyebrow_play"])}</span><h2 class="title">{esc(ui["video"])}</h2></div>
        <div class="yt" data-id="{vid}" data-title="{name}" role="button" tabindex="0" aria-label="{esc(ui["watch"])}">
          <img src="{yt_thumb(vid)}" alt="{name} {esc(ui["video"].lower())}" loading="lazy" width="480" height="360">
          <button type="button" aria-label="{esc(ui["watch"])}"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></button>
        </div>
      </div>
    </section>'''
    cols = "".join(
        f'<div class="col"><h3>{esc(sec["h"])}</h3><ul>{"".join(f"<li>{esc(i)}</li>" for i in sec["items"])}</ul></div>'
        for sec in t["sections"])
    cols += f'<div class="col"><h3>{esc(ui["features"])}</h3><ul>{"".join(f"<li>{esc(i)}</li>" for i in t["features"])}</ul></div>'
    faq = "".join(f'<details><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>' for q in t["faq"])
    others = "".join(
        f'<a class="other" href="{base}{o["slug"]}/"><img src="/img/{o["icon"]}" alt="" width="56" height="56" loading="lazy">'
        f'<span><b>{esc(o["name"])}</b><small>{esc(o[lang]["tagline"])}</small></span></a>'
        for o in apps if o["slug"] != app["slug"])
    others += (f'<a class="other" href="{base}#apps"><img src="/img/favicon.png" alt="" width="56" height="56" loading="lazy">'
               f'<span><b>{esc(ui["games"])}</b><small>exclusivellm.app</small></span></a>')
    qr, bar = get_extras(app, lang)
    privacy = (f'<p class="intro" style="text-align:center;margin-top:18px"><a href="/{app["slug"]}-privacy.html">{esc(PRIVACY_LABEL[lang])}</a></p>'
               if (ROOT / f'{app["slug"]}-privacy.html').exists() else "")
    return f'''
  <main id="top" class="gp">{bar}
    <section class="gp-hero">
      <div class="wrap gp-grid">
        <div>
          <nav class="crumb" aria-label="breadcrumb"><a href="{base}">{esc(ui["home"])}</a><span>›</span><a href="{base}#apps">{esc(ui["games"])}</a><span>›</span><span>{name}</span></nav>
          <div class="head-row"><img src="/img/{app["icon"]}" alt="{name}" width="84" height="84"><div><h1>{name}<span class="h1-sub">{esc(h1_sub(app, lang))}</span></h1><div class="tags">{tags}</div></div></div>
          <p class="lead">{esc(t["tagline"])}</p>
          <p class="intro">{esc(t["intro"])}</p>
          <div class="pstat" data-status="{app["slug"]}"></div>
          <div class="cta-row" id="play-slot">{guide_link}{qr}</div>
        </div>
        <div class="gp-media"><img src="/img/{app["feature"]}" alt="{name}" width="1024" height="500" fetchpriority="high"></div>
      </div>
    </section>
    <section class="gp-sec">
      <div class="wrap">
        <div class="head"><span class="eyebrow">{esc(ui["eyebrow_media"])}</span><h2 class="title">{esc(ui["shots"])}</h2></div>
        <div class="shots">{shots}</div>
      </div>
    </section>{video}
    <section class="gp-sec">
      <div class="wrap">
        <div class="head"><span class="eyebrow" lang="en">{name}</span><h2 class="title">{esc(ui["features"])}</h2></div>
        <div class="feats">{cols}</div>
      </div>
    </section>{updates_html}{related_html}
    <section class="gp-sec">
      <div class="wrap">
        <div class="head center"><span class="eyebrow">{esc(ui["eyebrow_faq"])}</span><h2 class="title">{esc(ui["faq"])}</h2></div>
        <div class="faq">{faq}</div>
        {privacy}
      </div>
    </section>
    <section class="gp-sec">
      <div class="wrap">
        <div class="head"><span class="eyebrow" lang="en">{esc(ui["eyebrow_more"])}</span><h2 class="title">{esc(ui["others"])}</h2></div>
        <div class="others">{others}</div>
      </div>
    </section>
  </main>
'''


def game_ld(app: dict, lang: str) -> list[dict]:
    t, url = app[lang], DOMAIN + BASE[lang] + app["slug"] + "/"
    play = f"https://play.google.com/store/apps/details?id={app['package']}"
    common = {"name": app["name"], "url": url, "description": t["description"], "operatingSystem": "Android",
              "inLanguage": app["languages"], "image": DOMAIN + "/img/" + app["feature"],
              "screenshot": [DOMAIN + "/img/shots/" + s for s in shots_for(app, lang)], "installUrl": play, "downloadUrl": play,
              "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
              "publisher": {"@type": "Organization", "@id": DOMAIN + "/#org", "name": "Exclusive LLM", "url": DOMAIN + "/"}}
    if is_game(app):
        # Google: oyunlar VideoGame + SoftwareApplication birlikte işaretlenir
        main = {"@context": "https://schema.org", "@type": ["VideoGame", "SoftwareApplication"], **common,
                "applicationCategory": "GameApplication", "applicationSubCategory": app["category"],
                "gamePlatform": "Android", "genre": GENRE.get(app["category"], app["category"])}
    else:
        main = {"@context": "https://schema.org", "@type": "SoftwareApplication", **common,
                "applicationCategory": app["category"]}
    return [
        main,
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in t["faq"]]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": UI[lang]["home"], "item": DOMAIN + BASE[lang]},
            {"@type": "ListItem", "position": 2, "name": UI[lang]["games"], "item": DOMAIN + BASE[lang] + "#apps"},
            {"@type": "ListItem", "position": 3, "name": app["name"], "item": url}]},
    ]


PAGE_UI = {
    "tr": {"guide": "İpuçları ve rehber", "about": "Oyun hakkında", "download": "İndir", "faq": "Sık sorulan sorular"},
    "en": {"guide": "Tips and guide", "about": "About the game", "download": "Download", "faq": "Frequently asked questions"},
    "es": {"guide": "Consejos y guía", "about": "Sobre el juego", "download": "Descargar", "faq": "Preguntas frecuentes"},
}


def section_cols(sections: list[dict]) -> str:
    out = []
    for sec in sections:
        body = "".join(f"<p>{esc(p)}</p>" for p in sec.get("p", []))
        if sec.get("items"):
            body += "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in sec["items"]) + "</ul>"
        out.append(f'<div class="col"><h3>{esc(sec["h"])}</h3>{body}</div>')
    return "".join(out)


# Marka ve uygulama adları: Türkçe sayfada büyük harfe çevrilirken "QUİZMORA" olmasın diye lang="en" verilir.
LATIN_NAMES = {"Exclusive LLM"} | {a["name"] for a in json.loads((SRC / "apps.json").read_text(encoding="utf-8"))}


def sec(eyebrow: str, title: str, inner: str, center: bool = False) -> str:
    c = " center" if center else ""
    return (f'\n    <section class="gp-sec">\n      <div class="wrap">\n        <div class="head{c}"><span class="eyebrow"{" lang=" + chr(34) + "en" + chr(34) if eyebrow in LATIN_NAMES else ""}>{esc(eyebrow)}</span>'
            f'<h2 class="title">{esc(title)}</h2></div>\n        {inner}\n      </div>\n    </section>')


def page_hero(t: dict, lang: str, crumbs: list[tuple[str, str]], image: str, cta: str = "") -> str:
    base = BASE[lang]
    trail = f'<a href="{base}">{esc(UI[lang]["home"])}</a>' + "".join(
        f'<span>›</span><a href="{href}">{esc(label)}</a>' if href else f"<span>›</span><span>{esc(label)}</span>"
        for label, href in crumbs)
    return f'''
    <section class="gp-hero">
      <div class="wrap gp-grid">
        <div>
          <nav class="crumb" aria-label="breadcrumb">{trail}</nav>
          <span class="eyebrow">{esc(t["eyebrow"])}</span>
          <h1>{esc(t["h1"])}</h1>
          <p class="lead">{esc(t["lead"])}</p>
          <p class="intro">{esc(t["intro"])}</p>
          {f'<div class="cta-row">{cta}</div>' if cta else ""}
        </div>
        <div class="gp-media"><img src="/img/{image}" alt="" width="1024" height="500" fetchpriority="high"></div>
      </div>
    </section>'''


GUIDE_APPS: set[str] = set()  # build() doldurur: rehberi olan oyunlar (24.11.2026: Quiz'in olmayan rehberine 404 bağlantı vardı)


def app_cards(apps: list[dict], lang: str, play_html: dict[str, str]) -> str:
    base, pu = BASE[lang], PAGE_UI[lang]
    cards = []
    for a in apps:
        cards.append(
            f'<div class="card-game"><a class="other" href="{base}{a["slug"]}/"><img src="/img/{a["icon"]}" alt="" width="56" height="56" loading="lazy">'
            f'<span><b>{esc(a["name"])}</b><small>{esc(a[lang]["tagline"])}</small></span></a>'
            f'<div class="pstat" data-status="{a["slug"]}"></div>'
            f'<div class="cta-row">{play_html[a["package"]]}'
            + (f'<a class="more" href="{base}{a["slug"]}/guide/">{esc(pu["guide"])} <span aria-hidden="true">→</span></a>' if a["slug"] in GUIDE_APPS else "")
            + '</div></div>')
    return f'<div class="game-cards">{"".join(cards)}</div>'


def faq_html(faq: list[dict]) -> str:
    return '<div class="faq">' + "".join(
        f'<details><summary>{esc(q["q"])}</summary><p>{esc(q["a"])}</p></details>' for q in faq) + "</div>"


def faq_ld(faq: list[dict]) -> dict:
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq]}


def crumbs_ld(lang: str, items: list[tuple[str, str]]) -> dict:
    full = [(UI[lang]["home"], DOMAIN + BASE[lang])] + items
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(full)]}


def play_html_map(soup: BeautifulSoup, apps: list[dict]) -> dict[str, str]:
    return {a["package"]: str(play_button(soup, a["package"])) for a in apps}


def hub_main(p: dict, lang: str, apps: list[dict], play: dict[str, str]) -> str:
    t = p[lang]
    chosen = [next(a for a in apps if a["slug"] == s) for s in p["apps"]]
    cmp = t["compare"]
    table = ('<div class="cmp-wrap"><table class="cmp"><thead><tr>' + "".join(f"<th>{esc(h)}</th>" for h in cmp["head"]) + "</tr></thead><tbody>"
             + "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>" for row in cmp["rows"]) + "</tbody></table></div>")
    return ('\n  <main id="top" class="gp">' + page_hero(t, lang, [(t["crumb"], "")], p["image"])
            + sec(UI[lang]["eyebrow_more"], UI[lang]["games"], app_cards(chosen, lang, play))
            + sec(t["eyebrow"], cmp["title"], table)
            + sec(t["eyebrow"], t["h1"], f'<div class="feats">{section_cols(t["sections"])}</div>')
            + sec(UI[lang]["eyebrow_faq"], PAGE_UI[lang]["faq"], faq_html(t["faq"]), True) + "\n  </main>\n")


def press_main(p: dict, lang: str, apps: list[dict], play: dict[str, str]) -> str:
    t = p[lang]
    assets = '<div class="assets">' + "".join(
        f'<a class="asset" href="/img/{a["file"]}" download><img src="/img/{a.get("thumb", a["file"])}" alt="{esc(a["label"])}" loading="lazy" width="144" height="144">'
        f'<span><b>{esc(a["label"])}</b><small>{esc(a["size"])} · {esc(PAGE_UI[lang]["download"])}</small></span></a>'
        for a in p["assets"]) + "</div>"
    games = '<div class="feats">' + "".join(
        f'<div class="col"><h3>{esc(a["name"])}</h3><p>{esc(a[lang]["intro"])}</p><ul>'
        f'<li><a href="{BASE[lang]}{a["slug"]}/">exclusivellm.app{BASE[lang]}{a["slug"]}/</a></li>'
        f'<li><a href="{PLAY_PREFIX}{a["package"]}" target="_blank" rel="noopener">Google Play: {a["package"]}</a></li></ul></div>'
        for a in apps) + "</div>"
    contact = f'<p class="intro">{esc(t["contact"])}</p><p><a class="btn ghost" href="mailto:support@exclusivellm.app">support@exclusivellm.app</a></p>'
    return ('\n  <main id="top" class="gp">' + page_hero(t, lang, [(t["crumb"], "")], p["image"])
            + sec(t["eyebrow"], t["h1"], f'<div class="feats">{section_cols(t["sections"])}</div>')
            + sec(t["eyebrow"], t["assets_title"], assets)
            + sec(t["eyebrow"], t["games_title"], games)
            + sec(t["eyebrow"], t["contact_title"], contact) + "\n  </main>\n")


GUIDES_UI = {
    "tr": {"crumb": "Rehberler", "eyebrow": "Rehberler ve ipuçları", "h1": "Oyun rehberleri ve ipuçları",
           "title": "Oyun Rehberleri: Blok Bulmaca, 2048 ve Bilgi Yarışması",
           "description": "Blok bulmaca, 2048, renk sıralama, düşen bloklar ve bilgi yarışması için kurallar, taktikler ve ipuçları. Oyunlarımızın rehberleri tek sayfada.",
           "lead": "Kurallar, taktikler ve daha yüksek skor için ipuçları.",
           "intro": "Oyunlarımızı daha iyi oynamak ya da bir türü ilk kez öğrenmek için hazırladığımız rehberler burada. Her rehber kısa bölümlerden oluşur ve ilgili oyuna bağlanır.",
           "related": "Bu oyunla ilgili rehberler", "read": "Oku"},
    "en": {"crumb": "Guides", "eyebrow": "Guides and tips", "h1": "Game guides and tips",
           "title": "Game Guides: Block Puzzle, 2048, Trivia Tips | Exclusive LLM",
           "description": "Rules, strategies and tips for block puzzle, 2048, color sort, falling blocks and trivia. All of our game guides on one page.",
           "lead": "Rules, strategies and tips for higher scores.",
           "intro": "Here are the guides we wrote to help you play our games better or learn a game type for the first time. Each guide is split into short sections and links to the game it covers.",
           "related": "Guides for this game", "read": "Read"},
    "es": {"crumb": "Guías", "eyebrow": "Guías y consejos", "h1": "Guías y consejos de juegos",
           "title": "Guías de juegos: bloques, 2048 y preguntas | Exclusive LLM",
           "description": "Reglas, estrategias y consejos para puzzles de bloques, 2048, ordenar colores, bloques que caen y juegos de preguntas. Todas nuestras guías.",
           "lead": "Reglas, estrategias y consejos para lograr más puntos.",
           "intro": "Aquí están las guías que escribimos para jugar mejor a nuestros juegos o aprender un tipo de juego por primera vez. Cada guía tiene secciones cortas y enlaza al juego correspondiente.",
           "related": "Guías de este juego", "read": "Leer"},
}
GUIDES_PATH = "guides/"


def content_list(pages: dict) -> list[dict]:
    """Rehber dizinine giren sayfalar: kategori/hub sayfaları + rehberler (basın kiti hariç)."""
    return [pages["hub"]] + pages.get("hubs", []) + pages["guides"]


def link_cards(items: list[dict], lang: str) -> str:
    base, ui = BASE[lang], GUIDES_UI[lang]
    return '<div class="feats">' + "".join(
        f'<div class="col"><h3><a href="{base}{it["path"]}">{esc(it[lang]["h1"])}</a></h3><p>{esc(it[lang]["description"])}</p>'
        f'<p><a class="more" href="{base}{it["path"]}">{esc(ui["read"])} <span aria-hidden="true">→</span></a></p></div>'
        for it in items) + "</div>"


def related_section(slug: str, lang: str, pages: dict) -> str:
    items = [it for it in content_list(pages) if it.get("app") == slug or slug in it.get("apps", [])]
    if not items:
        return ""
    ui = GUIDES_UI[lang]
    return sec(ui["eyebrow"], ui["related"], link_cards(items, lang))


def guides_index_main(pages: dict, lang: str) -> str:
    ui = GUIDES_UI[lang]
    t = {"eyebrow": ui["eyebrow"], "h1": ui["h1"], "lead": ui["lead"], "intro": ui["intro"]}
    return ('\n  <main id="top" class="gp">' + page_hero(t, lang, [(ui["crumb"], "")], "blockfour-feature.jpg")
            + sec(ui["eyebrow"], ui["crumb"], link_cards(content_list(pages), lang)) + "\n  </main>\n")


def build_guides_index(pages: dict, lang: str, out_dir: Path) -> str:
    soup = page_soup(lang)
    set_lang_switch(soup, lang, GUIDES_PATH)
    for a in soup.select("header a[href^='#'], footer a[href^='#']"):
        a["href"] = BASE[lang] + a["href"]
    soup.find("main").replace_with(BeautifulSoup(guides_index_main(pages, lang), "html.parser"))
    url = DOMAIN + BASE[lang] + GUIDES_PATH
    ui = GUIDES_UI[lang]
    ld = [crumbs_ld(lang, [(ui["crumb"], url)]),
          {"@context": "https://schema.org", "@type": "ItemList", "name": ui["h1"], "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "name": it[lang]["h1"], "url": DOMAIN + BASE[lang] + it["path"]}
              for i, it in enumerate(content_list(pages))]}]
    set_head(soup, lang, GUIDES_PATH, ui["title"], ui["description"], "blockfour-feature.jpg", ld)
    tag_play_links(soup, "guides", lang)
    write(out_dir / GUIDES_PATH / "index.html", soup)
    return BASE[lang] + GUIDES_PATH


def guide_main(g: dict, lang: str, apps: list[dict], play: dict[str, str]) -> str:
    t, app = g[lang], next(a for a in apps if a["slug"] == g["app"])
    base = BASE[lang]
    cta = play[app["package"]] + f'<a class="more" href="{base}{app["slug"]}/">{esc(PAGE_UI[lang]["about"])} <span aria-hidden="true">→</span></a>'
    others = [a for a in apps if a["slug"] != app["slug"]]
    return ('\n  <main id="top" class="gp">' + page_hero(t, lang, [(app["name"], f'{base}{app["slug"]}/'), (t["crumb"], "")], app["feature"], cta)
            + sec(t["eyebrow"], t["crumb"], f'<div class="feats">{section_cols(t["sections"])}</div>')
            + (sec(UI[lang]["eyebrow_faq"], PAGE_UI[lang]["faq"], faq_html(t["faq"]), True) if t.get("faq") else "")
            + sec(UI[lang]["eyebrow_more"], UI[lang]["others"], app_cards(others, lang, play)) + "\n  </main>\n")


def article_ld(t: dict, url: str, image: str) -> dict:
    return {"@context": "https://schema.org", "@type": "Article", "headline": t["h1"], "description": t["description"],
            "image": DOMAIN + "/img/" + image, "url": url, "datePublished": "2026-11-16", "dateModified": date.today().isoformat(),
            "author": {"@type": "Organization", "name": "Exclusive LLM", "url": DOMAIN + "/"},
            "publisher": {"@type": "Organization", "name": "Exclusive LLM", "logo": {"@type": "ImageObject", "url": DOMAIN + "/img/logo.png"}}}


def build_content_pages(apps: list[dict], pages: dict, lang: str, out_dir: Path) -> list[str]:
    urls = []
    specs = ([("hub", pages["hub"], hub_main)] + [("hub", h, hub_main) for h in pages.get("hubs", [])]
             + [("press", pages["press"], press_main)] + [("guide", g, guide_main) for g in pages["guides"]])
    for kind, p, fn in specs:
        soup = page_soup(lang)
        path, t = p["path"], p[lang]
        set_lang_switch(soup, lang, path)
        for a in soup.select("header a[href^='#'], footer a[href^='#']"):
            a["href"] = BASE[lang] + a["href"]
        play = play_html_map(soup, apps)
        soup.find("main").replace_with(BeautifulSoup(fn(p, lang, apps, play), "html.parser"))
        url = DOMAIN + BASE[lang] + path
        if kind == "hub":
            ld = [faq_ld(t["faq"]), crumbs_ld(lang, [(t["crumb"], url)]), games_ld([a for s in p["apps"] for a in apps if a["slug"] == s], lang)]
            image = p["image"]
        elif kind == "press":
            ld = [org_ld(), crumbs_ld(lang, [(t["crumb"], url)])]
            image = p["image"]
        else:
            app = next(a for a in apps if a["slug"] == p["app"])
            image = app["feature"]
            ld = [article_ld(t, url, image), crumbs_ld(lang, [(app["name"], DOMAIN + BASE[lang] + app["slug"] + "/"), (t["crumb"], url)])]
            if t.get("faq"):
                ld.append(faq_ld(t["faq"]))
        set_head(soup, lang, path, t["title"], t["description"], image, ld)
        camp = ("hub" if p is pages["hub"] else "hub_" + p["path"].strip("/").replace("-", "_")) if kind == "hub" else kind
        if kind == "guide":
            camp = p["app"] + "_guide" if path == p["app"] + "/guide/" else "page_" + path.strip("/").replace("/", "_").replace("-", "_")
        tag_play_links(soup, camp, lang)
        write(out_dir / path / "index.html", soup)
        urls.append(BASE[lang] + path)
    return urls


# --- Yenilikler: üretimdeki uygulamaların önemli güncellemeleri (21.11.2026) ----------------------------
# Kaynak _src/updates.json (kurallar dosyanın başındaki "_aciklama"da). Çıktı: /updates/ (+ /en/, /es/),
# her dilde Atom beslemesi updates/feed.xml ve her uygulama sayfasında o uygulamanın son 3 girdisi.
UPDATES_PATH = "updates/"
UPDATE_TYPES = ("launch", "feature", "content", "look")
MONTHS = {
    "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
}
UPD_UI = {
    "tr": {"crumb": "Yenilikler", "eyebrow": "Yenilikler", "h1": "Oyunlarımızdaki yenilikler",
           "title": "Yenilikler: Oyunlarımızdaki Önemli Güncellemeler | Exclusive LLM",
           "description": "BlockFour, BlockNest, Woodora Classic, Exclusive Quiz ve ExStudio'ya gelen yeni modlar, özellikler, içerikler, Google Play Oyunlar desteği ve görünüm yenilemeleri.",
           "lead": "Google Play'deki oyunlarımıza gelen önemli güncellemeler, en yenisi en üstte.",
           "intro": "Burada yalnızca oyunda fark edeceğin değişiklikleri yazıyoruz: yeni modlar ve içerikler, başarımlar, yeni görünümler. Güncellemeler Google Play üzerinden otomatik gelir; oyunu güncel tutman yeterli.",
           "list": "Tüm güncellemeler", "latest": "Son güncellemeler", "all": "Tüm yenilikler", "page": "Oyun sayfası",
           "app_title": "Yenilikler", "feed": "Atom beslemesi ile takip et", "version": "Sürüm",
           "types": {"launch": "Yayında", "feature": "Yeni özellik", "content": "Yeni içerik", "look": "Yeni görünüm"}},
    "en": {"crumb": "What's new", "eyebrow": "What's new", "h1": "What's new in our games",
           "title": "What's New: Major Updates to Our Games | Exclusive LLM",
           "description": "New modes, features and content, Google Play Games support and fresh looks in BlockFour, BlockNest, Woodora Classic, Exclusive Quiz and ExStudio.",
           "lead": "Major updates to our games on Google Play, newest first.",
           "intro": "We only list changes you will notice in the game: new modes and content, achievements and new looks. Updates arrive automatically through Google Play; just keep the game up to date.",
           "list": "All updates", "latest": "Latest updates", "all": "All updates", "page": "Game page",
           "app_title": "What's new", "feed": "Follow with the Atom feed", "version": "Version",
           "types": {"launch": "Now on Google Play", "feature": "New feature", "content": "New content", "look": "New look"}},
    "es": {"crumb": "Novedades", "eyebrow": "Novedades", "h1": "Novedades de nuestros juegos",
           "title": "Novedades de nuestros juegos | Exclusive LLM",
           "description": "Nuevos modos, funciones y contenido, Google Play Juegos y nuevos diseños en BlockFour, BlockNest, Woodora Classic, Exclusive Quiz y ExStudio.",
           "lead": "Las actualizaciones importantes de nuestros juegos en Google Play, primero las más recientes.",
           "intro": "Aquí solo contamos los cambios que notarás en el juego: nuevos modos y contenido, logros y nuevos diseños. Las actualizaciones llegan solas desde Google Play; basta con mantener el juego actualizado.",
           "list": "Todas las actualizaciones", "latest": "Últimas actualizaciones", "all": "Todas las novedades", "page": "Página del juego",
           "app_title": "Novedades", "feed": "Síguelas con el feed Atom", "version": "Versión",
           "types": {"launch": "Ya en Google Play", "feature": "Nueva función", "content": "Nuevo contenido", "look": "Nuevo diseño"}},
}


def load_updates(apps: list[dict]) -> tuple[list[dict], list[str]]:
    path = SRC / "updates.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"entries": []}
    slugs = {a["slug"] for a in apps}
    errors, seen, out = [], set(), []
    for e in data.get("entries", []):
        uid = f"{e.get('app')}-{e.get('version')}"
        if e.get("app") not in slugs:
            errors.append(f"updates.json '{uid}': '{e.get('app')}' üretimde değil (apps.json'da yok)")
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e.get("date", ""))):
            errors.append(f"updates.json '{uid}': date YYYY-MM-DD olmalı")
            continue
        if e.get("type") not in UPDATE_TYPES:
            errors.append(f"updates.json '{uid}': type {UPDATE_TYPES} değerlerinden biri olmalı")
            continue
        if uid in seen:
            errors.append(f"updates.json '{uid}': aynı uygulama + sürüm iki kez yazılmış")
            continue
        seen.add(uid)
        for l in LANGS:
            if l not in e:
                if "en" not in e:
                    errors.append(f"updates.json '{uid}': '{l}' ve 'en' metni yok")
                    break
                print(f"UYARI: updates.json '{uid}' için '{l}' metni yok, İngilizcesi kullanıldı")
                e[l] = e["en"]
            elif not e[l].get("title") or not e[l].get("items"):
                errors.append(f"updates.json '{uid}': '{l}' için title ve items gerekli")
        e["id"] = re.sub(r"[^a-z0-9-]", "-", uid.lower())
        out.append(e)
    out.sort(key=lambda e: (e["date"], e["version"]), reverse=True)
    return out, errors


def fmt_date(d: str, lang: str) -> str:
    y, m, day = (int(x) for x in d.split("-"))
    mon = MONTHS[lang][m - 1]
    return {"tr": f"{day} {mon} {y}", "en": f"{mon} {day}, {y}", "es": f"{day} de {mon} de {y}"}[lang]


def update_cards(entries: list[dict], lang: str, apps: list[dict], play: dict[str, str] | None, show_app: bool = True) -> str:
    by = {a["slug"]: a for a in apps}
    ui, base = UPD_UI[lang], BASE[lang]
    out = []
    for e in entries:
        app, t = by[e["app"]], e[lang]
        head = ""
        if show_app:
            head = (f'<a class="upd-app" href="{base}{app["slug"]}/"><img src="/img/{app["icon"]}" alt="" width="44" height="44" loading="lazy">'
                    f'<b>{esc(app["name"])}</b></a>')
        cta = ""
        if play is not None:
            cta = (f'<div class="cta-row">{play[app["package"]]}'
                   f'<a class="more" href="{base}{app["slug"]}/">{esc(ui["page"])} <span aria-hidden="true">→</span></a></div>')
        out.append(
            f'<article class="upd" id="{e["id"]}">{head}'
            f'<div class="upd-meta"><span class="tag upd-{e["type"]}">{esc(ui["types"][e["type"]])}</span>'
            f'<time datetime="{e["date"]}">{fmt_date(e["date"], lang)}</time><span>{esc(ui["version"])} {esc(e["version"])}</span></div>'
            f'<h3>{esc(t["title"])}</h3><ul>{"".join(f"<li>{esc(i)}</li>" for i in t["items"])}</ul>{cta}</article>')
    return f'<div class="upds">{"".join(out)}</div>'


def app_updates_section(app: dict, lang: str, entries: list[dict], apps: list[dict]) -> str:
    mine = [e for e in entries if e["app"] == app["slug"]][:3]
    if not mine:
        return ""
    ui = UPD_UI[lang]
    more = f'<p class="upd-more"><a class="more" href="{BASE[lang]}{UPDATES_PATH}">{esc(ui["all"])} <span aria-hidden="true">→</span></a></p>'
    return sec(app["name"], ui["app_title"], update_cards(mine, lang, apps, None, show_app=False) + more)


def updates_main(entries: list[dict], lang: str, apps: list[dict], play: dict[str, str]) -> str:
    ui = UPD_UI[lang]
    feed = f'<a class="more" href="{BASE[lang]}{UPDATES_PATH}feed.xml">{esc(ui["feed"])} <span aria-hidden="true">→</span></a>'
    hero = page_hero(ui, lang, [(ui["crumb"], "")], "blockfour-feature.jpg", feed)
    # Genel sayfa: tek bir oyunun grafiği yerine, en son güncellenen sıradaki uygulamaların simgeleri (o uygulamanın son girdisine gider)
    order = list(dict.fromkeys(e["app"] for e in entries)) + [a["slug"] for a in apps]
    by = {a["slug"]: a for a in apps}
    tiles = "".join(
        f'<a class="upd-tile" href="#{next(e["id"] for e in entries if e["app"] == s)}"><img src="/img/{by[s]["icon"]}" alt="" width="64" height="64">'
        f'<b>{esc(by[s]["name"])}</b><small>{fmt_date(next(e["date"] for e in entries if e["app"] == s), lang)}</small></a>'
        for s in dict.fromkeys(order) if any(e["app"] == s for e in entries))
    hero = re.sub(r'<div class="gp-media">.*?</div>', f'<div class="gp-media upd-tiles">{tiles}</div>', hero, flags=re.S)
    return ('\n  <main id="top" class="gp">' + hero
            + sec(ui["eyebrow"], ui["list"], update_cards(entries, lang, apps, play)) + "\n  </main>\n")


def write_updates_feed(entries: list[dict], lang: str, apps: list[dict], out_dir: Path) -> None:
    by, ui = {a["slug"]: a for a in apps}, UPD_UI[lang]
    page = DOMAIN + BASE[lang] + UPDATES_PATH
    updated = (entries[0]["date"] if entries else "2026-11-21") + "T12:00:00Z"
    items = []
    for e in entries[:30]:
        app, t = by[e["app"]], e[lang]
        body = "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in t["items"]) + "</ul>"
        items.append(
            f"  <entry>\n    <title>{esc(app['name'] + ' ' + e['version'] + ': ' + t['title'])}</title>\n"
            f'    <link href="{page}#{e["id"]}"/>\n    <id>{page}#{e["id"]}</id>\n'
            f"    <updated>{e['date']}T12:00:00Z</updated>\n"
            f'    <category term="{esc(app["name"])}"/>\n'
            f'    <content type="html">{esc(body)}</content>\n  </entry>')
    xml = (f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{lang}">\n'
           f"  <title>{esc('Exclusive LLM — ' + ui['h1'])}</title>\n  <subtitle>{esc(ui['lead'])}</subtitle>\n"
           f'  <link href="{page}"/>\n  <link rel="self" href="{page}feed.xml"/>\n  <id>{page}</id>\n'
           f"  <updated>{updated}</updated>\n  <author><name>Exclusive LLM</name><email>support@exclusivellm.app</email></author>\n"
           + "\n".join(items) + "\n</feed>\n")
    p = out_dir / UPDATES_PATH / "feed.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(xml, encoding="utf-8")


def build_updates_page(entries: list[dict], lang: str, apps: list[dict], out_dir: Path) -> str:
    ui = UPD_UI[lang]
    soup = page_soup(lang)
    set_lang_switch(soup, lang, UPDATES_PATH)
    for a in soup.select("header a[href^='#'], footer a[href^='#']"):
        a["href"] = BASE[lang] + a["href"]
    play = play_html_map(soup, apps)
    soup.find("main").replace_with(BeautifulSoup(updates_main(entries, lang, apps, play), "html.parser"))
    url = DOMAIN + BASE[lang] + UPDATES_PATH
    set_head(soup, lang, UPDATES_PATH, ui["title"], ui["description"], "blockfour-feature.jpg",
             [crumbs_ld(lang, [(ui["crumb"], url)])])
    soup.head.append(BeautifulSoup(f'<link rel="alternate" type="application/atom+xml" title="{esc(ui["h1"])}" href="{url}feed.xml">',
                                   "html.parser"))
    tag_play_links(soup, "updates", lang)
    write(out_dir / UPDATES_PATH / "index.html", soup)
    write_updates_feed(entries, lang, apps, out_dir)
    return BASE[lang] + UPDATES_PATH


# --- /indir/ : sosyal medya profillerindeki tek "İndir" adresi (27.11.2026, kullanıcı kararı) -----------------
# Sosyal medyada "nereden indirebilirim?" sorusunun cevabı: kısa, elle yazılabilen exclusivellm.app/indir.
# Profil linkleri /go/<plat>-bio/ (hedef "indir") üzerinden buraya gelir; videoların bitiş kartında da bu adres yazar.
# Üstte Exclusive Quiz (en çok tanıtılan), sonra diğer üretimdeki uygulamalar; altta ana sayfanın "Yakında" bölümü
# (kapalı testteki uygulamalara Play linki verilmez).
INDIR_PATH = "indir/"
INDIR_FIRST = ["quizmora", "wordsky", "sudora", "topple-isles", "cooktour", "legion-charge", "woodora-classic", "exclusive-quiz"]  # sosyal medyada en çok tanıtılanlar önce
INDIR_UI = {
    "tr": {"title": "İndir: Exclusive LLM oyunları Google Play ve App Store'da", "crumb": "İndir", "eyebrow": "Ücretsiz indir",
           "h1": "Oyunlarımızı indir", "lead": "Videoda gördüğün oyun bu sayfada. Telefonuna uygun mağazaya dokun, hemen oyna.",
           "description": "Quizmora, Wordsky, Sudora, Topple Isles, CookTour ve diğerleri: Exclusive LLM'in Google Play ve App Store'daki ücretsiz oyunları tek sayfada."},
    "en": {"title": "Download: Exclusive LLM games on Google Play & the App Store", "crumb": "Download", "eyebrow": "Free download",
           "h1": "Download our games", "lead": "The game from the video is right here. Tap your phone's store and start playing.",
           "description": "Quizmora, Wordsky, Sudora, Topple Isles, CookTour and more: Exclusive LLM's free games on Google Play and the App Store, on one page."},
    "es": {"title": "Descargar: juegos de Exclusive LLM en Google Play y App Store", "crumb": "Descargar", "eyebrow": "Descarga gratis",
           "h1": "Descarga nuestros juegos", "lead": "El juego del video está aquí. Toca la tienda de tu teléfono y empieza a jugar.",
           "description": "Quizmora, Wordsky, Sudora, Topple Isles, CookTour y más: los juegos gratis de Exclusive LLM en Google Play y App Store."},
}


def build_indir_page(apps: list[dict], lang: str, out_dir: Path) -> str:
    ui = INDIR_UI[lang]
    soup = page_soup(lang)
    set_lang_switch(soup, lang, INDIR_PATH)
    for a in soup.select("header a[href^='#'], footer a[href^='#']"):
        a["href"] = BASE[lang] + a["href"]
    soon = next((s for s in soup.find_all("section") if s.select_one("div.soon")), None)
    soon_html = str(soon) if soon else ""
    ordered = [a for s in INDIR_FIRST for a in apps if a["slug"] == s] + [a for a in apps if a["slug"] not in INDIR_FIRST]
    play = play_html_map(soup, ordered)
    trail = f'<a href="{BASE[lang]}">{esc(UI[lang]["home"])}</a><span>›</span><span>{esc(ui["crumb"])}</span>'
    main = (f'\n  <main id="top" class="gp">\n    <section class="gp-hero"><div class="wrap">'
            f'<nav class="crumb" aria-label="breadcrumb">{trail}</nav>'
            f'<span class="eyebrow">{esc(ui["eyebrow"])}</span><h1>{esc(ui["h1"])}</h1>'
            f'<p class="lead">{esc(ui["lead"])}</p>'
            f'<div style="margin-top:22px">{app_cards(ordered, lang, play)}</div></div></section>'
            + soon_html + "\n  </main>\n")
    soup.find("main").replace_with(BeautifulSoup(main, "html.parser"))
    set_head(soup, lang, INDIR_PATH, ui["title"], ui["description"], ordered[0]["feature"],
             [crumbs_ld(lang, [(ui["crumb"], DOMAIN + BASE[lang] + INDIR_PATH)])])
    tag_play_links(soup, "indir", lang)
    write(out_dir / INDIR_PATH / "index.html", soup)
    return BASE[lang] + INDIR_PATH


# --- /privacy/ : sitenin gizlilik / KVKK aydınlatma metni (güvenlik ve KVKK denetimi 30.11.2026) ----------------
# Metin _src/privacy.json'da (TR/EN/ES). Veri işleme değişirse (yeni analitik, form, çerez, hizmet sağlayıcı) metin aynı
# işte güncellenir ve "updated" ilerletilir. Altbilgideki "Gizlilik ve KVKK" bağlantısı buraya gelir.
PRIVACY_PATH = "privacy/"


def build_privacy_page(lang: str, out_dir: Path) -> str:
    data = json.loads((SRC / "privacy.json").read_text(encoding="utf-8"))
    t = data[lang]
    soup = page_soup(lang)
    set_lang_switch(soup, lang, PRIVACY_PATH)
    for a in soup.select("header a[href^='#'], footer a[href^='#']"):
        a["href"] = BASE[lang] + a["href"]
    trail = f'<a href="{BASE[lang]}">{esc(UI[lang]["home"])}</a><span>›</span><span>{esc(t["crumb"])}</span>'
    body = "".join(f'<h2>{esc(s["h"])}</h2>\n{s["html"]}\n' for s in t["sections"])
    main = (f'\n  <main id="top" class="gp">\n    <section class="gp-hero"><div class="wrap">'
            f'<nav class="crumb" aria-label="breadcrumb">{trail}</nav>'
            f'<span class="eyebrow">{esc(t["eyebrow"])}</span><h1>{esc(t["h1"])}</h1>'
            f'<p class="lead">{esc(t["lead"])}</p>'
            f'<p class="intro">{esc(t["updated_label"])}: <time datetime="{data["updated"]}">{fmt_date(data["updated"], lang)}</time></p>'
            f'</div></section>\n    <section class="gp-sec"><div class="wrap legal">\n{body}</div></section>\n  </main>\n')
    soup.find("main").replace_with(BeautifulSoup(main, "html.parser"))
    set_head(soup, lang, PRIVACY_PATH, t["title"], t["description"], "og-exclusivellm.jpg",
             [crumbs_ld(lang, [(t["crumb"], DOMAIN + BASE[lang] + PRIVACY_PATH)])])
    write(out_dir / PRIVACY_PATH / "index.html", soup)
    return BASE[lang] + PRIVACY_PATH


SECURITY_TXT_EXPIRES = "2027-11-30"  # RFC 9116: en fazla 1 yıl sonrası; dolmadan ilerletilir (build uyarır)


def write_security_txt() -> None:
    """RFC 9116: açık bulan iyi niyetli kişinin bize ulaşacağı adres (/.well-known/security.txt)."""
    exp = SECURITY_TXT_EXPIRES
    if (date.fromisoformat(exp) - date.today()).days < 45:
        print(f"UYARI: security.txt {exp} tarihinde doluyor; SECURITY_TXT_EXPIRES'ı bir yıl ilerlet")
    p = ROOT / ".well-known" / "security.txt"
    p.parent.mkdir(exist_ok=True)
    p.write_text("Contact: mailto:support@exclusivellm.app\n"
                 f"Expires: {exp}T00:00:00.000Z\n"
                 "Preferred-Languages: tr, en\n"
                 f"Canonical: {DOMAIN}/.well-known/security.txt\n"
                 f"Policy: {DOMAIN}/en/privacy/\n", encoding="utf-8")


def _appstore_id(slug: str) -> str:
    """platforms.json'da App Store'da yayında (ios=appstore) olan uygulamanın sayısal kimliği, değilse boş."""
    st = PLATFORMS.get(slug) or {}
    return str(st.get("appstore_id", "")) if st.get("ios") == "appstore" else ""


def _ios_only_games(prod: set[str]) -> list[dict]:
    """App Store'da yayında ama Play'de henüz üretimde olmayan uygulamalar (02.12.2026). Ad, simge ve kısa tanıtım
    ana sayfadaki 'Yolda' kartından (data-status="<slug>") okunur. Android istemcileri bu listeyi okumaz (Play'de
    kapalı test sayfası herkese kapalı); yalnızca iOS'taki Godot şeridi 'games' + 'ios_only' birlikte gösterir."""
    soup = BeautifulSoup((SRC / "index.html").read_text(encoding="utf-8"), "html.parser")
    out = []
    for slug, st in PLATFORMS.items():
        if slug in prod or not _appstore_id(slug):
            continue
        stat = soup.select_one(f'[data-status="{slug}"]')
        card = stat.find_parent("article") if stat else None
        h3 = card.select_one("h3") if card else None
        icon = card.select_one(".head-row img") if card else None
        if not (h3 and icon):
            raise SystemExit(f"games.json: '{slug}' App Store'da ama index.html'de 'Yolda' kartı yok (ad/simge okunamadı)")
        pill = h3.select_one(".soon-pill")
        if pill:
            pill.extract()
        tagline = {}
        for l in LANGS:
            sp = card.select_one(f"p span.{l}")
            if sp:
                first = re.split(r"(?<=[.!?])\s", sp.get_text(" ", strip=True), maxsplit=1)[0]
                tagline[l] = first
        out.append({"slug": slug, "name": h3.get_text(" ", strip=True), "package": st["package"],
                    "icon": f"{DOMAIN}/{icon['src'].lstrip('/')}", "tagline": tagline,
                    "appstore": _appstore_id(slug)})
    return out


def games_json(apps: list[dict]) -> None:
    """Oyun içi 'Diğer oyunlarımız' ekranı bu dosyayı okur (yalnızca üretimdeki oyunlar).
    'appstore' (02.12.2026): uygulama App Store'da yayındaysa sayısal kimliği. iOS'taki şerit yalnızca bu alanı olan
    oyunları gösterir ve App Store'a gider; durum platforms.json'dan (günlük görev günceller) gelir."""
    data = {"version": 1, "updated": date.today().isoformat(), "site": DOMAIN + "/", "games": [
        {"slug": a["slug"], "name": a["name"], "package": a["package"], "icon": f"{DOMAIN}/img/{a['icon']}",
         "icon512": f"{DOMAIN}/img/press/{a['icon'].rsplit('.', 1)[0]}-icon-512.png" if (ROOT / "img" / "press" / f"{a['icon'].rsplit('.', 1)[0]}-icon-512.png").exists() else f"{DOMAIN}/img/{a['icon']}",
         "feature": f"{DOMAIN}/img/{a['feature']}",
         "features": {l: f"{DOMAIN}/img/{feature_for(a['feature'], l)}" for l in LANGS},
         "tagline": {l: a[l]["tagline"] for l in LANGS if l in a},
         "page": {l: DOMAIN + BASE[l] + a["slug"] + "/" for l in LANGS},
         **({"appstore": _appstore_id(a["slug"])} if _appstore_id(a["slug"]) else {})} for a in apps]}
    data["ios_only"] = _ios_only_games({a["slug"] for a in apps})
    data["updated"] = stable_date("games.json", json.dumps(data, ensure_ascii=False))
    (ROOT / "games.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# --- Paylaşım başına kısa linkler: /go/<kod>/ (21.11.2026) ----------------------------------------
# Amaç: sosyal medyadan siteye / Play'e kaç kişinin tıkladığını paylaşım başına ölçmek. Cloudflare Web Analytics
# sorgu dizgesini (utm_…) kaydetmez, yalnızca yolu kaydeder; bu yüzden her paylaşımın kendi yolu var.
# Sayfa açılır → Cloudflare sayar → hedefe yönlenir (Play hedefinde UTM'li link: Play Console edinme raporu da görür).
# Yönlendirme, Cloudflare'in sayım isteği (XHR /cdn-cgi/rum, yüklemeden hemen sonra) bitince yapılır; engellenirse 2,5 sn.
# Kaynak _src/links.json: {"<kod>": {"package": "...", "platform": "youtube|x|instagram|tiktok|facebook",
#                                     "hedef": "play|site", "dil": "tr|en", "not": "..."}}
# Kod yayına girdikten sonra silinmez/değiştirilmez (eski paylaşımlardaki link kırılır); sayfa da silinmez.
GO_PLATFORMS = {"youtube", "x", "instagram", "tiktok", "facebook", "deneme", "app"}  # facebook: 23.11.2026
# "app" = uygulama içi "Arkadaşına gönder" (23.11.2026). Bu kodların hedefi "otomatik": uygulama apps.json'da
# (üretimde) ise UTM'li Play sayfası (utm_medium=share), değilse site. Kod uygulamaya gömülü olduğu için hiç
# değişmez; üretime geçince hedef kendiliğinden Play olur (yalnızca siteyi yeniden üretmek yeter).
GO_TEXT = {"tr": ("Google Play açılıyor…", "Site açılıyor…", "Açılmazsa dokun"),
           "en": ("Opening Google Play…", "Opening the site…", "Tap if nothing happens")}
# Cihaza göre hedef (29.11.2026, kullanıcı onayı "Evet, hazırla"): hedefi play/otomatik olan bir kod iPhone/iPad'den
# açılınca, uygulama App Store'da yayındaysa (platforms.json ios=appstore) App Store'a gider. Yayında değilse
# davranış aynen kalır. Durumu günlük görev site-play-durum-takibi değiştirir; site yeniden üretilince kendiliğinden açılır.
GO_TEXT_IOS = {"tr": "App Store açılıyor…", "en": "Opening the App Store…"}


def go_targets(apps: list[dict]) -> tuple[dict[str, dict], list[str]]:
    path = SRC / "links.json"
    links = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    by_pkg = {a["package"]: a for a in apps}
    out: dict[str, dict] = {}
    errors: list[str] = []
    for code, l in links.items():
        if code.startswith("_"):
            continue  # açıklama satırları
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", code) or len(code) > 48:
            errors.append(f"links.json '{code}': kod yalnızca küçük harf, rakam ve tire olmalı (≤48)")
            continue
        plat, hedef, lang, pkg = l.get("platform"), l.get("hedef", "play"), l.get("dil", "tr"), l.get("package")
        if plat not in GO_PLATFORMS or hedef not in ("play", "site", "otomatik", "indir") or lang not in GO_TEXT:
            errors.append(f"links.json '{code}': platform/hedef/dil geçersiz")
            continue
        app = by_pkg.get(pkg)
        ios_target = appstore_url(pkg, code) if hedef in ("play", "otomatik") else ""
        if hedef == "otomatik":
            hedef = "play" if app else "site"
        if hedef == "indir":  # profil linki (27.11.2026): /indir/ sayfası, uygulama yok
            target = DOMAIN + ("/" if lang == "tr" else f"/{lang}/") + INDIR_PATH
            app = None
        elif hedef == "play":
            if not app:
                errors.append(f"links.json '{code}': {pkg} üretimde değil (apps.json'da yok); kapalı testteki uygulamada hedef 'site' olmalı")
                continue
            medium = "share" if plat == "app" else "social"
            target = (f"https://play.google.com/store/apps/details?id={pkg}"
                      f"&utm_source={plat}&utm_medium={medium}&utm_campaign={code}")
        else:
            base = "/" if lang == "tr" else f"/{lang}/"
            target = DOMAIN + base + (app["slug"] + "/" if app else "")
        # Önizleme kartı (X/WhatsApp/Telegram linki açınca görünen): canlı Play adı + o dilin öne çıkan grafiği
        title = app["name"] if app else "Exclusive LLM"
        image = f"{DOMAIN}/img/{feature_for(app['feature'], lang)}" if app else f"{DOMAIN}/img/blockfour-feature.jpg"
        desc = app[lang]["description"] if app and lang in app else ""
        if plat == "app" and code.endswith(("-ios", "-ios-en")) and not ios_target:
            # iOS sürümündeki "Arkadaşına gönder" kodu, uygulama henüz App Store'da değilken iPhone'da Play'e
            # gitmesin: iPhone/iPad'de site sayfası açılır (Android'de hedef aynen kalır)
            # uygulama sayfası yalnızca üretimdeki (apps.json) uygulamada var; kapalı testte ana sayfa (30.11.2026)
            st_slug = app["slug"] if app else ""
            ios_target = DOMAIN + ("/" if lang == "tr" else f"/{lang}/") + (st_slug + "/" if st_slug else "")
        out[code] = {"target": target, "lang": lang, "hedef": hedef, "title": title, "image": image, "desc": desc,
                     "ios": ios_target}
    return out, errors


def write_go_pages(targets: dict[str, dict]) -> None:
    for code, t in targets.items():
        url = html.escape(t["target"], quote=True)
        js = json.dumps(t["target"])
        msg_play, msg_site, tap = GO_TEXT[t["lang"]]
        msg = msg_play if t["hedef"] == "play" else msg_site
        # iPhone/iPad + App Store'da yayında: hedef, yazı ve bağlantı App Store'a çevrilir (meta refresh de kaldırılır)
        ios_js = ""
        if t.get("ios"):
            ios_js = (f'var I={json.dumps(t["ios"])},n=navigator;if(/iPhone|iPad|iPod/.test(n.userAgent)||'
                      f'(n.platform==="MacIntel"&&n.maxTouchPoints>1)){{u=I;'
                      f'var r=document.querySelector("meta[http-equiv=refresh]");if(r)r.remove();'
                      f'document.querySelector("main p").textContent='
                      f'{json.dumps(GO_TEXT_IOS[t["lang"]] if t["ios"].startswith(APPSTORE_PREFIX) else msg_site)};'
                      f'document.querySelector("main a").href=I}}')
        script = (f'(function(){{var u={js},d=0,g=function(){{if(!d){{d=1;location.replace(u)}}}},X=XMLHttpRequest.prototype,o=X.open;\n'
                  f'X.open=function(m,a){{if(String(a).indexOf("/cdn-cgi/rum")>-1)this.addEventListener("loadend",function(){{setTimeout(g,50)}});return o.apply(this,arguments)}};\n'
                  f'{ios_js}setTimeout(g,2500)}})();')
        # CSP (güvenlik denetimi 30.11.2026): yalnızca bu sayfanın kendi betiği (hash) ve Cloudflare istatistiği çalışır
        sha = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
        csp = (f"default-src 'none'; script-src 'sha256-{sha}' https://static.cloudflareinsights.com; "
               "connect-src https://cloudflareinsights.com; img-src 'self'; style-src 'unsafe-inline'; "
               "base-uri 'none'; form-action 'none'")
        page = f"""<!doctype html>
<html lang="{t['lang']}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer-when-downgrade">
<meta http-equiv="refresh" content="3;url={url}">
<title>{html.escape(t['title'])}</title>
<meta property="og:title" content="{html.escape(t['title'], quote=True)}">
<meta property="og:description" content="{html.escape(t['desc'], quote=True)}">
<meta property="og:image" content="{html.escape(t['image'], quote=True)}">
<meta name="twitter:card" content="summary_large_image">
<style>html,body{{margin:0;height:100%;background:#050B16;color:#e8eefc;font:16px/1.5 system-ui,sans-serif}}
main{{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;gap:12px;text-align:center;padding:0 16px}}
a{{color:#7cc4ff}}</style></head>
<body><main><p>{msg}</p><a href="{url}">{tap}</a></main>
<script>{script}</script>
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{json.dumps({"token": CF_TOKEN})}'></script>
</body></html>
"""
        p = ROOT / "go" / code / "index.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(page, encoding="utf-8")


def build() -> list[str]:
    apps = json.loads((SRC / "apps.json").read_text(encoding="utf-8"))
    pages = json.loads((SRC / "pages.json").read_text(encoding="utf-8"))
    GUIDE_APPS.update(g["app"] for g in pages["guides"] if g["path"] == g["app"] + "/guide/")
    go, go_errors = go_targets(apps)
    updates, upd_errors = load_updates(apps)
    errors = check_features() + check_names(apps) + go_errors + upd_errors + check_platforms(apps)
    if errors:
        raise SystemExit("SİTE ÜRETİLMEDİ — düzeltilmesi gerekenler:\n  - " + "\n  - ".join(errors))
    # Bir dilin metni yoksa İngilizcesi kullanılır (yeni oyun eklerken "es" bloğunu unutma)
    for obj in apps + [pages["hub"], pages["press"]] + pages.get("hubs", []) + pages["guides"]:
        for l in LANGS:
            if l not in obj:
                print(f"UYARI: {obj.get('slug') or obj.get('path')} için '{l}' metni yok, İngilizcesi kullanıldı")
                obj[l] = obj["en"]
    urls: list[str] = []
    for lang in LANGS:
        out_dir = ROOT / BASE[lang].strip("/") if BASE[lang] != "/" else ROOT
        # ana sayfa
        soup = page_soup(lang)
        set_lang_switch(soup, lang, "")
        slot = soup.select_one("[data-latest]")  # son yenilikler (29.12.2026): her uygulamadan en fazla bir girdi
        newest = list({e["app"]: e for e in reversed(updates)}.values())
        newest = sorted(newest, key=lambda e: e["date"], reverse=True)[:int(slot["data-latest"])]
        slot.replace_with(BeautifulSoup(
            update_cards(newest, lang, apps, None)
            + f'<p class="upd-more"><a class="more" href="{BASE[lang]}{UPDATES_PATH}">{esc(UPD_UI[lang]["all"])} <span aria-hidden="true">→</span></a></p>',
            "html.parser"))
        set_head(soup, lang, "", HOME[lang]["title"], HOME[lang]["description"], "og-exclusivellm.jpg",
                 [org_ld(), website_ld(lang), games_ld(apps, lang)])
        tag_play_links(soup, "home", lang)
        write(out_dir / "index.html", soup)
        urls.append(BASE[lang])
        # oyun sayfaları
        for app in apps:
            soup = page_soup(lang)
            set_lang_switch(soup, lang, app["slug"] + "/")
            for a in soup.select("header a[href^='#'], footer a[href^='#']"):
                a["href"] = BASE[lang] + a["href"]
            btn = play_button(soup, app["package"])
            main = soup.find("main")
            has_guide = app["slug"] in GUIDE_APPS
            main.replace_with(BeautifulSoup(game_main(app, lang, apps, has_guide, app_updates_section(app, lang, updates, apps),
                                                      related_section(app["slug"], lang, pages)),
                                            "html.parser"))
            soup.select_one("#play-slot").insert(0, btn)
            del soup.select_one("#play-slot")["id"]
            set_head(soup, lang, app["slug"] + "/", app[lang]["title"], app[lang]["description"], app["feature"], game_ld(app, lang))
            smart_app_banner(soup, app["package"])
            tag_play_links(soup, app["slug"], lang)
            gb = soup.select_one("a.getbar-btn")
            if gb:
                gb["href"] = gb["href"].replace(f"utm_campaign=site_{app['slug']}&", f"utm_campaign=site_{app['slug']}_banner&")
                gb["data-page"] = app["slug"] + "_banner"
            write(out_dir / app["slug"] / "index.html", soup)
            urls.append(BASE[lang] + app["slug"] + "/")
        urls += build_content_pages(apps, pages, lang, out_dir)
        urls.append(build_guides_index(pages, lang, out_dir))
        urls.append(build_updates_page(updates, lang, apps, out_dir))
        urls.append(build_indir_page(apps, lang, out_dir))
        urls.append(build_privacy_page(lang, out_dir))
    games_json(apps)
    write_security_txt()
    write_go_pages(go)  # sitemap'e girmez; noindex (önizleme kartı için tarayıcı botlarına açık)
    # sitemap + robots
    today = date.today().isoformat()
    groups: dict[str, list[str]] = {}
    for u in urls:
        key = next((u[len(BASE[l]) - 1:] for l in LANGS if BASE[l] != "/" and u.startswith(BASE[l])), u)
        groups.setdefault(key, []).append(u)
    items = []
    for key, us in groups.items():
        for u in us:
            alts = "".join(
                f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{DOMAIN}{BASE[l]}{key.lstrip("/")}"/>' for l in LANGS)
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{DOMAIN}/en/{key.lstrip("/")}"/>'
            page = (u.lstrip("/") + "index.html")
            lm = _lastmod.get(page, {}).get("date", today)
            items.append(f"  <url>\n    <loc>{DOMAIN}{u}</loc>\n    <lastmod>{lm}</lastmod>{alts}\n  </url>")
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(items) + "\n</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n", encoding="utf-8")  # _src is not published (_config.yml)
    LASTMOD_FILE.write_text(json.dumps(_lastmod, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return urls


if __name__ == "__main__":
    for u in build():
        print(DOMAIN + u)
