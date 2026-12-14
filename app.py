#!/usr/bin/env python3
"""
Onhas İnşaat CMS — Flask + SQLite + Admin Panel
"""
import json
import os
import re
import secrets
import smtplib
import sqlite3
import time
import uuid
from email.message import EmailMessage
from collections import defaultdict
from datetime import datetime, timedelta
from functools import wraps
from urllib.parse import urlparse, urljoin

import bcrypt
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, g, send_from_directory, jsonify, abort
)
from flask_wtf.csrf import CSRFProtect
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix

# ---------------------------------------------------------------------------
# App & Config
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Traefik arkasında çalışıyor — X-Forwarded-Proto header'ına güven
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Güvenli secret key — production'da SECRET_KEY env zorunlu
_secret = os.environ.get("SECRET_KEY")
if not _secret:
    if os.environ.get("FLASK_DEBUG", "0") == "1":
        _secret = secrets.token_hex(64)
        print("UYARI: SECRET_KEY tanımlı değil (geliştirme modu, rastgele anahtar).")
    else:
        # Üretimde sabit anahtar zorunlu: aksi halde her başlatmada oturumlar düşer,
        # CSRF token'ları geçersiz olur ve worker'lar farklı anahtarla çalışabilir.
        raise RuntimeError("SECRET_KEY ortam değişkeni tanımlı değil — üretimde zorunludur.")
app.secret_key = _secret

csrf = CSRFProtect(app)   # tüm POST'larda gizli token zorunlu (Origin/Referer kontrolüne ek)

@app.errorhandler(400)
def bad_request(e):
    if e.__class__.__name__ == "CSRFError" or "csrf" in str(getattr(e, "description", "")).lower():
        return ("Oturum doğrulaması başarısız. Sayfayı yenileyip tekrar deneyin.", 400)
    return ("Geçersiz istek.", 400)



# Session güvenlik ayarları
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=3600,
    REMEMBER_COOKIE_SECURE=True,
    REMEMBER_COOKIE_HTTPONLY=True,
    REMEMBER_COOKIE_SAMESITE="Lax",
    REMEMBER_COOKIE_DURATION=timedelta(days=7),
)

# Brute-force tracking
login_attempts = defaultdict(list)
BRUTE_FORCE_MAX = 5       # 5 başarısız deneme
BRUTE_FORCE_WINDOW = 60   # 60 saniye içinde

# --- Kazıma / toplu istek koruması (IP başına kayan pencere) ---
RATE_LIMIT = 90           # 60 saniyede izin verilen istek
RATE_WINDOW = 60
rate_buckets = defaultdict(list)
PRIVATE_PREFIXES = ("10.", "172.16.", "172.17.", "172.18.", "172.19.", "192.168.",
                    "127.", "::1", "fc", "fd")


IZINLI_AYARLAR = {
    "site_title", "site_description", "email", "telefon", "whatsapp",
    "instagram_url", "instagram_kullanici", "facebook_url", "youtube_url",
    "adres", "harita_embed", "calisma_saatleri",
    "smtp_host", "smtp_port", "smtp_user", "smtp_pass", "smtp_from", "smtp_to",
}

IZINLI_HARITA_HOST = ("www.google.com", "google.com", "maps.google.com", "www.google.com.tr")


def _harita_url(deger):
    """`harita_embed` alanından güvenli harita adresini çıkarır.

    Admin iframe kodunu yapıştırır; biz yalnız `src` adresini alır ve
    Google Maps host'ları dışındakileri reddederiz. Şablonda kendi
    iframe'imizi kurarız — böylece ham HTML hiçbir zaman sayfaya basılmaz.
    """
    if not deger:
        return ''
    m = re.search(r'src=["\']([^"\']+)["\']', deger)
    adres = m.group(1) if m else deger.strip()
    if adres.startswith("//"):
        adres = "https:" + adres
    parca = urlparse(adres)
    if parca.scheme != "https" or (parca.hostname or "") not in IZINLI_HARITA_HOST:
        return ''
    return adres


def client_ip():
    """Traefik arkasında gerçek istemci IP'si X-Forwarded-For'un SON değeridir.

    İstek atan kişi başlığa sahte değer ekleyebilir; Traefik kendi gördüğü
    gerçek istemciyi zincirin sonuna ekler. Bu yüzden ilk değil SON alınır —
    aksi hâlde hız sınırı ve kaba kuvvet sayacı sahte IP ile atlatılabilirdi.
    """
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        parcalar = [p.strip() for p in xff.split(",") if p.strip()]
        if parcalar:
            return parcalar[-1]
    return request.remote_addr or "unknown"


def _is_private(ip):
    return ip.startswith(PRIVATE_PREFIXES)


def url_href(tel):
    """Telefon numarasından tel: bağlantısı üret (boşluk/parantez temizlenir)."""
    cleaned = "".join(ch for ch in (tel or "") if ch.isdigit() or ch == "+")
    if cleaned and not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    return "tel:" + cleaned

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "instance", "onhas.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "mp4", "pdf"}  # svg bilinçli olarak yok: uploads same-origin servis ediliyor

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db:
        db.close()


# Bu anahtarlar "içerik" formundan gelse de settings tablosuna yazılır
SETTING_KEYS = {
    "site_title", "site_description", "email", "telefon", "adres", "harita_embed",
    "whatsapp", "instagram_url", "instagram_kullanici", "slogan",
}


def init_db():
    """Create tables and seed default data."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    cur = db.cursor()

    # --- users table ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT UNIQUE NOT NULL,
            password    TEXT NOT NULL,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # --- contents table ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS contents (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            key         TEXT UNIQUE NOT NULL,
            value       TEXT,
            type        TEXT DEFAULT 'text',
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # --- settings table ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            key         TEXT UNIQUE NOT NULL,
            value       TEXT
        )
    """)

    # --- projects table ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            description TEXT,
            image       TEXT,
            status      TEXT DEFAULT 'devam',
            order_num   INTEGER DEFAULT 0
        )
    """)

    # --- seed admin user ---
    # Varsayılan şifre KODA YAZILMAZ. İlk kurulumda ADMIN_PASSWORD ortam değişkeni
    # okunur; tanımlı değilse güçlü rastgele bir şifre üretilir ve yalnızca
    # instance/.ilk-yonetici-sifresi dosyasına (0600) yazılır.
    cur.execute("SELECT id FROM users WHERE username = ?", ("admin",))
    if not cur.fetchone():
        ilk_sifre = (os.environ.get("ADMIN_PASSWORD") or "").strip()
        if not ilk_sifre:
            import secrets as _secrets
            ilk_sifre = _secrets.token_urlsafe(18)
            try:
                _yol = os.path.join(os.path.dirname(DB_PATH), ".ilk-yonetici-sifresi")
                with open(_yol, "w", encoding="utf-8") as _f:
                    _f.write(ilk_sifre)
                os.chmod(_yol, 0o600)
                print(f"[init] Yönetici şifresi üretildi → {_yol} (bu dosyayı okuduktan sonra silin)")
            except OSError as _e:
                print(f"[init] Yönetici şifresi dosyaya yazılamadı: {_e}")
        hashed = bcrypt.hashpw(ilk_sifre.encode("utf-8"), bcrypt.gensalt())
        cur.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            ("admin", hashed.decode("utf-8")),
        )

    # --- seed contents ---
    default_contents = {
        # Hero (3 satır ayrı ayrı düzenlenir)
        "hero_baslik":          "Geleceğe",
        "hero_baslik_vurgu":    "Sağlam Temeller",
        "hero_baslik_son":      "Atıyoruz",
        "hero_aciklama":        "Modern inşaat teknikleri ve kaliteli malzemelerle hayallerinizdeki yapıları gerçeğe dönüştürüyoruz.",
        # Hakkımızda
        "hakkimizda_baslik":    "Güvenle İnşa Ediyoruz",
        "hakkimizda_ozet":      "Onhas İnşaat olarak İzmir Güzelbahçe merkezli faaliyetlerimizle konut, ticari yapı ve endüstriyel projelerde kalite ve güveni ön planda tutuyoruz.",
        "hakkimizda_metin":     "Modern inşaat teknikleri, deneyimli ekibimiz ve kaliteli malzeme anlayışımızla her projede müşteri memnuniyetini en üst seviyede tutuyoruz.",
        "misyon_baslik":        "Misyonumuz",
        "misyon_metin":         "Her projede güvenilir, dayanıklı ve estetik yapılar üretmek.",
        "vizyon_baslik":        "Vizyonumuz",
        "vizyon_metin":         "İzmir'de kaliteli yapı denince akla gelen ilk firmalardan biri olmak.",
        "neler_yaptik_aciklama": "Hizmetlerimiz, çalışma sürecimiz ve referanslarımız hakkında detaylı bilgi.",
        "footer_aciklama":      "Güvenle inşa ediyor, geleceğe sağlam temeller atıyoruz.",
    }
    for key, value in default_contents.items():
        cur.execute(
            "INSERT OR IGNORE INTO contents (key, value) VALUES (?, ?)",
            (key, value),
        )

    # --- seed settings ---
    default_settings = {
        "site_title":       "Onhas İnşaat",
        "site_description": "Onhas İnşaat — Güzelbahçe ve İzmir'de inşaat",
        "email":            "info@onhas.com.tr",
    }
    for key, value in default_settings.items():
        cur.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )

    # --- projects: yeni kolonlar (idempotent göç) ---
    mevcut = {row[1] for row in cur.execute("PRAGMA table_info(projects)")}
    yeni_kolonlar = (
        ("slug", "TEXT"),
        ("long_description", "TEXT"),
        ("gallery", "TEXT"),
        ("category", "TEXT DEFAULT 'kat_karsiligi'"),
        ("location", "TEXT"),
        ("year", "TEXT"),
        ("details", "TEXT"),
        ("featured", "INTEGER DEFAULT 0"),
    )
    for ad, ddl in yeni_kolonlar:
        if ad not in mevcut:
            cur.execute(f"ALTER TABLE projects ADD COLUMN {ad} {ddl}")

    # --- iletişim formu mesajları ---
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT,
            phone       TEXT,
            email       TEXT,
            message     TEXT,
            ip          TEXT,
            user_agent  TEXT,
            is_read     INTEGER DEFAULT 0,
            sent_mail   INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # --- demo projeleri temizle (gerçek müşteri verisi gelecek) ---
    cur.execute("""
        DELETE FROM projects
         WHERE title IN ('Villa Projesi', 'Toplu Konut', 'Ofis Binası')
           AND (image IS NULL OR TRIM(image) = '')
    """)

    # Gerçek müşteri sitesi: demo proje eklenmez, projeler admin panelinden girilir.

    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Flask-Login setup
# ---------------------------------------------------------------------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "admin_login"
login_manager.login_message = "Bu sayfaya erişmek için giriş yapmalısınız."
login_manager.login_message_category = "warning"


class User(UserMixin):
    """Oturum kimliği şifre özetinin son 12 karakterini taşır.

    Şifre değiştiğinde bu işaret değişir; eski çerez/oturumlar kendiliğinden
    geçersiz olur (çalınmış remember çerezi şifre değişiminden sonra işlemez).
    """

    def __init__(self, user_id, username, pw_hash=""):
        self.id = user_id
        self.username = username
        self._pwv = (pw_hash or "")[-12:]

    def get_id(self):
        return f"{self.id}:{self._pwv}"


@login_manager.user_loader
def load_user(user_id):
    parca = str(user_id).split(":")
    if not parca[0].isdigit():
        return None
    db = get_db()
    row = db.execute(
        "SELECT id, username, password FROM users WHERE id = ?", (int(parca[0]),)
    ).fetchone()
    if not row:
        return None
    if parca[1:] and parca[1] != (row["password"] or "")[-12:]:
        return None   # şifre değişmiş → eski oturum geçersiz
    return User(row["id"], row["username"], row["password"])


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------
def slugify(text):
    """Türkçe karakterleri sadeleştirip URL dostu slug üretir."""
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = (text or "").translate(tablo).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:80] or "proje"


def benzersiz_slug(db, temel, proje_id=None):
    slug, i = temel, 2
    while True:
        row = db.execute("SELECT id FROM projects WHERE slug = ?", (slug,)).fetchone()
        if not row or (proje_id and row["id"] == proje_id):
            return slug
        slug = f"{temel}-{i}"
        i += 1


def _smtp_ayar(anahtar, env_adi, varsayilan=""):
    """Önce panel ayarı (settings tablosu), sonra ortam değişkeni."""
    deger = ""
    try:
        deger = (get_setting(anahtar, "") or "").strip()
    except Exception:
        deger = ""
    if not deger:
        deger = (os.environ.get(env_adi, "") or "").strip()
    return deger or varsayilan


def mail_gonder_detay(konu, govde, yanit_adresi=None):
    """E-postayı gönderir; (başarılı_mı, hata_mesajı) döndürür.

    Ayarlar panelden (Ayarlar → E-posta/SMTP) okunur; panelde boşsa ortam
    değişkenleri (SMTP_HOST vb.) kullanılır. Böylece müşteri panelden
    değiştirebilir, sunucu tarafında sır dosyası zorunlu olmaz.
    """
    host = _smtp_ayar("smtp_host", "SMTP_HOST")
    user = _smtp_ayar("smtp_user", "SMTP_USER")
    sifre = _smtp_ayar("smtp_pass", "SMTP_PASS")
    if not host or not user:
        return False, "SMTP sunucusu tanımlı değil."
    try:
        port = int(_smtp_ayar("smtp_port", "SMTP_PORT", "587"))
    except ValueError:
        port = 587
    alici = _smtp_ayar("smtp_to", "CONTACT_TO") or get_setting("email", "info@onhas.com.tr")
    gonderen = _smtp_ayar("smtp_from", "SMTP_FROM") or user

    msg = EmailMessage()
    msg["Subject"] = konu
    msg["From"] = gonderen
    msg["To"] = alici
    if yanit_adresi:
        msg["Reply-To"] = yanit_adresi
    msg.set_content(govde)
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15) as sunucu:
                sunucu.login(user, sifre)
                sunucu.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as sunucu:
                sunucu.starttls()
                sunucu.login(user, sifre)
                sunucu.send_message(msg)
        return True, ""
    except smtplib.SMTPAuthenticationError as exc:
        app.logger.warning("SMTP kimlik doğrulama hatası: %s", exc)
        return False, (
            "Kimlik doğrulama başarısız (535): kullanıcı adı/şifre bu sunucuya ait değil. "
            "Purelymail için kullanıcı 'info@onhas.com.tr' + Purelymail şifresi olmalı; "
            "Gmail kullanacaksanız sunucu 'smtp.gmail.com', şifre Google uygulama şifresi olmalı."
        )
    except Exception as exc:
        app.logger.warning("E-posta gönderilemedi: %s", exc)
        return False, str(exc)


def mail_gonder(konu, govde, yanit_adresi=None):
    """Kısayol: yalnız başarı bilgisini döndürür."""
    ok, _ = mail_gonder_detay(konu, govde, yanit_adresi)
    return ok


GORSEL_UZANTILAR = {"png", "jpg", "jpeg", "gif", "webp"}


def _gorsel_gecerli(stream, ext):
    """Yüklenen görselin gerçekten görsel olduğunu doğrular (uzantıya güvenme)."""
    if ext not in GORSEL_UZANTILAR:
        return True
    try:
        from PIL import Image
        stream.seek(0)
        Image.open(stream).verify()
        stream.seek(0)
        return True
    except Exception:
        return False


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_contents_dict():
    """Return all contents as {key: (value, type)} dict."""
    db = get_db()
    rows = db.execute("SELECT key, value, type FROM contents").fetchall()
    return {r["key"]: (r["value"], r["type"]) for r in rows}


def get_setting(key, default=""):
    db = get_db()
    row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


ISTATISTIK_ETIKET = (
    ("yil", "Yıllık Tecrübe"),
    ("proje", "Tamamlanan Proje"),
    ("musteri", "Mutlu Müşteri"),
    ("ekip", "Uzman Ekip"),
)


def _istatistikler():
    """Yalnızca admin panelinden gerçekten girilmiş istatistikleri döndürür.
    Boş bırakılan sayı uydurulmaz — ilgili kart hiç gösterilmez."""
    sonuc = {}
    for key, etiket in ISTATISTIK_ETIKET:
        deger = (get_content(f"istatistik_{key}", "") or "").strip()
        if deger:
            sonuc[key] = {"deger": deger, "etiket": etiket}
    return sonuc


def get_content(key, default=""):
    db = get_db()
    row = db.execute("SELECT value FROM contents WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


class SiteNamespace:
    """Template'lerde {{ site.xxx }} diye erişilebilen namespace."""
    def __getattr__(self, name):
        return None  # attribute yoksa None dönsün, UndefinedError vermesin


@app.before_request
def _guard():
    # Her istek için tek kullanımlık CSP nonce'u üret (inline script'ler bunu taşır)
    g.csp_nonce = secrets.token_urlsafe(16)

    # Statik dosyalar sayılmaz
    if request.path.startswith("/static/"):
        return None

    ip = client_ip()
    if not _is_private(ip):
        now = time.time()
        bucket = [t for t in rate_buckets[ip] if now - t < RATE_WINDOW]
        if len(bucket) >= RATE_LIMIT:
            rate_buckets[ip] = bucket
            resp = (
                "Çok fazla istek. Lütfen bir dakika sonra tekrar deneyin.",
                429,
                {"Retry-After": str(RATE_WINDOW), "Content-Type": "text/plain; charset=utf-8"},
            )
            return resp
        bucket.append(now)
        rate_buckets[ip] = bucket
        if len(rate_buckets) > 5000:  # bellek şişmesini engelle
            for k in [k for k, v in rate_buckets.items() if not v or now - v[-1] > RATE_WINDOW]:
                rate_buckets.pop(k, None)

    # CSRF katmanı: tarayıcıdan gelen POST isteklerinde Origin/Referer aynı host olmalı
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("Origin") or request.headers.get("Referer")
        if origin:
            host = request.host.split(":")[0]
            if urlparse(origin).hostname not in (host, "www." + host, "onhas.com.tr", "www.onhas.com.tr"):
                return ("Geçersiz istek kaynağı.", 403)
    return None


def _asset_surumu():
    """CSS/JS için önbellek kırıcı sürüm: ilgili dosyaların en son değişim zamanı."""
    try:
        import os as _os
        kok = app.static_folder or "static"
        deger = 0
        for rel in ("css/style.css", "js/main.js", "js/hero-logo.js"):
            try:
                deger = max(deger, int(_os.path.getmtime(_os.path.join(kok, rel))))
            except OSError:
                pass
        return str(deger or "1")
    except Exception:
        return "1"


ASSET_V = _asset_surumu()


@app.context_processor
def inject_site():
    """Tüm template'lere 'site' değişkenini enjekte et."""
    try:
        db = get_db()
    except Exception:
        return {"site": SiteNamespace()}
    
    # Settings ve contents'i birleştir
    attrs = {}
    for row in db.execute("SELECT key, value FROM settings").fetchall():
        attrs[row["key"]] = row["value"]
    for row in db.execute("SELECT key, value FROM contents").fetchall():
        attrs[row["key"]] = row["value"]
    
    class DynamicSite:
        def __getattr__(self, name):
            return attrs.get(name)
    
    # Harita: admin ham iframe yapıştırsa bile yalnız Google Maps embed URL'si kabul edilir
    harita_url = _harita_url(attrs.get("harita_embed"))

    return {
        "site": DynamicSite(),
        "now": datetime.now(),
        "asset_v": ASSET_V,
        "url_href": url_href,
        "csp_nonce": getattr(g, "csp_nonce", ""),
        "harita_url": harita_url,
    }


# ---------------------------------------------------------------------------
# FRONTEND ROUTES (Ziyaretçi)
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    contents = get_contents_dict()
    db = get_db()
    projects = db.execute(
        "SELECT * FROM projects ORDER BY order_num ASC, id DESC"
    ).fetchall()
    one_cikan = [p for p in projects if p["featured"]] or projects[:6]
    return render_template(
        "index.html",
        contents=contents,
        projects=projects,
        get_content=get_content,
        get_setting=get_setting,
        istatistikler=_istatistikler(),
        one_cikan_projeler=one_cikan,
        hizmetler=[
            {"icon": "buildings", "title": "Kat Karşılığı İnşaat",
             "description": "Arsanızı birlikte değerlendiriyor, sözleşmeyle belirlenen daire payı üzerinden anahtar teslim inşa ediyoruz."},
            {"icon": "house-check", "title": "Anahtar Teslim Konut",
             "description": "Ruhsattan iskâna kadar tüm süreci yönetiyor, daireleri kullanıma hazır teslim ediyoruz."},
            {"icon": "rulers", "title": "Projelendirme",
             "description": "Arsanın imar durumuna uygun mimari ve statik projeleri çözüm ortaklarımızla hazırlıyoruz."},
            {"icon": "clipboard-check", "title": "Ruhsat ve Resmi Süreçler",
             "description": "Belediye, tapu ve yapı denetim süreçlerini takip ediyor, evrak yükünü üzerimizden alıyoruz."},
            {"icon": "geo-alt", "title": "Zemin Etüdü",
             "description": "Yapı güvenliği için zemin etüdü ve statik değerlendirme yaptırıyoruz."},
            {"icon": "cash-coin", "title": "Arsa Değerlendirme",
             "description": "Arsanızın konumuna göre kat karşılığı oranını ve yapılabilecek projeyi önceden hesaplıyoruz."},
        ],
    )


@app.route("/hakkimizda")
def hakkimizda():
    contents = get_contents_dict()
    return render_template(
        "hakkimizda.html",
        contents=contents,
        get_content=get_content,
        get_setting=get_setting,
    )


@app.route("/projeler")
def projeler():
    db = get_db()
    projects = db.execute(
        "SELECT * FROM projects ORDER BY order_num ASC"
    ).fetchall()
    contents = get_contents_dict()
    return render_template(
        "projeler.html",
        projects=projects,
        contents=contents,
        get_content=get_content,
        get_setting=get_setting,
    )


@app.route("/neler-yaptik")
def neler_yaptik():
    db = get_db()
    # Show completed projects
    projects = db.execute(
        "SELECT * FROM projects WHERE status = 'bitti' ORDER BY order_num ASC"
    ).fetchall()
    contents = get_contents_dict()
    return render_template(
        "neler-yaptik.html",
        projects=projects,
        contents=contents,
        get_content=get_content,
        get_setting=get_setting,
    )


@app.route("/iletisim", methods=["GET", "POST"])
def iletisim():
    contents = get_contents_dict()
    if request.method == "POST":
        # 1) bal küpü (honeypot): botlar bu gizli alanı doldurur
        if (request.form.get("website") or "").strip():
            return redirect(url_for("iletisim"))
        # 2) form çok hızlı gönderildiyse bot
        try:
            gecen = time.time() - float(request.form.get("ts") or 0)
        except ValueError:
            gecen = 0
        if gecen < 3:
            flash("Formu gönderirken bir sorun oluştu, lütfen tekrar deneyin.", "warning")
            return redirect(url_for("iletisim"))

        ad = (request.form.get("ad") or "").strip()[:120]
        telefon = (request.form.get("telefon") or "").strip()[:40]
        eposta = (request.form.get("eposta") or "").strip()[:120]
        mesaj = (request.form.get("mesaj") or "").strip()[:4000]

        hatalar = []
        if len(ad) < 2:
            hatalar.append("Adınızı yazın.")
        if not re.fullmatch(r"[0-9+()\s.-]{10,25}", telefon or ""):
            hatalar.append("Geçerli bir telefon numarası girin.")
        if eposta and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", eposta):
            hatalar.append("Geçerli bir e-posta adresi girin.")
        if len(mesaj) < 10:
            hatalar.append("Mesajınızı biraz daha açın (en az 10 karakter).")

        if hatalar:
            for h in hatalar:
                flash(h, "danger")
            return render_template("iletisim.html", contents=contents, get_content=get_content,
                                   get_setting=get_setting, form=request.form)

        db = get_db()
        db.execute(
            """INSERT INTO messages (name, phone, email, message, ip, user_agent)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (ad, telefon, eposta, mesaj, client_ip(), (request.user_agent.string or "")[:250]),
        )
        db.commit()
        mesaj_id = db.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]

        govde = (
            f"Onhas İnşaat — web sitesi iletişim formu\n\n"
            f"Ad Soyad : {ad}\nTelefon  : {telefon}\nE-posta  : {eposta or '-'}\n"
            f"IP       : {client_ip()}\nTarih    : {datetime.now():%d.%m.%Y %H:%M}\n\n"
            f"Mesaj:\n{mesaj}\n"
        )
        gitti = mail_gonder("[Onhas] Yeni iletişim mesajı", govde, eposta or None)
        if gitti:
            db.execute("UPDATE messages SET sent_mail = 1 WHERE id = ?", (mesaj_id,))
            db.commit()

        flash("Mesajınız bize ulaştı. En kısa sürede dönüş yapacağız.", "success")
        return redirect(url_for("iletisim"))

    return render_template(
        "iletisim.html",
        contents=contents,
        get_content=get_content,
        get_setting=get_setting,
        form={},
    )


@app.route("/projeler/<slug>")
def proje_detay(slug):
    db = get_db()
    proje = db.execute("SELECT * FROM projects WHERE slug = ?", (slug,)).fetchone()
    if not proje:
        abort(404)
    digerleri = db.execute(
        "SELECT * FROM projects WHERE id <> ? ORDER BY order_num ASC, id DESC LIMIT 3",
        (proje["id"],),
    ).fetchall()
    galeri = []
    if proje["gallery"]:
        try:
            galeri = json.loads(proje["gallery"]) or []
        except (TypeError, ValueError):
            galeri = []
    return render_template(
        "proje_detay.html", proje=proje, galeri=galeri, digerleri=digerleri,
        get_setting=get_setting, get_content=get_content,
    )


# ---------------------------------------------------------------------------
# ADMIN ROUTES (/yonetim)
# ---------------------------------------------------------------------------

@app.route("/yonetim", methods=["GET", "POST"])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for("admin_panel"))

    if request.method == "POST":
        ip = client_ip()
        
        # Brute-force kontrolü
        now = time.time()
        attempts = [t for t in login_attempts.get(ip, []) if now - t < BRUTE_FORCE_WINDOW]
        login_attempts[ip] = attempts
        if len(attempts) >= BRUTE_FORCE_MAX:
            flash("Çok fazla başarısız deneme. Lütfen 1 dakika sonra tekrar deneyin.", "danger")
            return render_template("admin/login.html", get_setting=get_setting)

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        db = get_db()
        row = db.execute(
            "SELECT id, username, password FROM users WHERE username = ?", (username,)
        ).fetchone()

        if row and bcrypt.checkpw(
            password.encode("utf-8"), row["password"].encode("utf-8")
        ):
            user = User(row["id"], row["username"], row["password"])
            login_attempts.pop(ip, None)
            login_user(user, remember=request.form.get("remember"))
            flash("Başarıyla giriş yaptınız.", "success")
            
            # Open redirect önlemi — yalnız site içi yollar kabul edilir.
            # urlparse(urljoin(...)) denetimi "//evil.com" ve "/\\evil.com"
            # varyantlarını kaçırdığı için sabit kural: "/" ile başlar, "//"
            # ve ters bölü içermez.
            next_page = request.args.get("next") or ""
            if not (next_page.startswith("/") and not next_page.startswith("//") and "\\" not in next_page):
                next_page = None
            
            return redirect(next_page or url_for("admin_panel"))
        else:
            login_attempts[ip].append(time.time())
            # bellek şişmesini engelle: eski IP kayıtlarını ara sıra temizle
            if len(login_attempts) > 2000:
                for k in [k for k, v in login_attempts.items() if not v or now - v[-1] > BRUTE_FORCE_WINDOW]:
                    login_attempts.pop(k, None)
            flash("Kullanıcı adı veya şifre hatalı.", "danger")

    return render_template(
        "admin/login.html",
        get_setting=get_setting,
    )


@app.route("/yonetim/cikis", methods=["POST"])
@login_required
def admin_logout():
    logout_user()
    flash("Çıkış yaptınız.", "info")
    return redirect(url_for("admin_login"))


@app.route("/yonetim/panel")
@login_required
def admin_panel():
    db = get_db()
    content_count = db.execute("SELECT COUNT(*) as cnt FROM contents").fetchone()["cnt"]
    project_count = db.execute("SELECT COUNT(*) as cnt FROM projects").fetchone()["cnt"]
    setting_count = db.execute("SELECT COUNT(*) as cnt FROM settings").fetchone()["cnt"]
    devam_eden = db.execute("SELECT COUNT(*) as cnt FROM projects WHERE status='devam'").fetchone()["cnt"]
    tamamlanan = db.execute("SELECT COUNT(*) as cnt FROM projects WHERE status='bitti'").fetchone()["cnt"]
    fotolu = db.execute(
        "SELECT COUNT(*) as cnt FROM projects WHERE image IS NOT NULL AND TRIM(image) <> ''"
    ).fetchone()["cnt"]

    return render_template(
        "admin/dashboard.html",
        content_count=content_count,
        project_count=project_count,
        setting_count=setting_count,
        get_setting=get_setting,
        okunmamis=int(db.execute("SELECT COUNT(*) AS c FROM messages WHERE is_read = 0").fetchone()["c"] or 0),
        istatistikler={
            "toplam_proje": project_count,
            "devam_eden": devam_eden,
            "tamamlanan": tamamlanan,
            "toplam_foto": fotolu,
        },
    )


@app.route("/yonetim/panel/icerik", methods=["GET", "POST"])
@login_required
def admin_icerik():
    db = get_db()

    if request.method == "POST":
        skip = {"csrf_token", "submit", "action"}
        saved = 0
        for key, value in request.form.items():
            if key in skip or key.startswith("type_"):
                continue
            content_key = key[len("content_"):] if key.startswith("content_") else key
            if not content_key or content_key in skip:
                continue
            content_type = request.form.get(f"type_{content_key}", "text")

            if content_key in SETTING_KEYS:
                db.execute(
                    """INSERT INTO settings (key, value) VALUES (?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                    (content_key, value),
                )
            else:
                db.execute(
                    """INSERT INTO contents (key, value, type) VALUES (?, ?, ?)
                       ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                           type = excluded.type, updated_at = datetime('now','localtime')""",
                    (content_key, value, content_type),
                )
            saved += 1
        db.commit()
        flash(f"İçerikler kaydedildi ({saved} alan güncellendi).", "success")
        return redirect(url_for("admin_icerik"))

    contents = db.execute(
        "SELECT * FROM contents ORDER BY key ASC"
    ).fetchall()

    return render_template(
        "admin/icerik.html",
        contents=contents,
        get_setting=get_setting,
    )


@app.route("/yonetim/panel/projeler", methods=["GET", "POST"])
@login_required
def admin_projeler():
    db = get_db()

    if request.method == "POST":
        proje_id = (request.form.get("proje_id") or "").strip()
        baslik = (request.form.get("baslik") or "").strip()
        if not baslik:
            flash("Proje başlığı zorunlu.", "danger")
            return redirect(url_for("admin_projeler"))

        durum = request.form.get("durum", "bitti")
        kategori = request.form.get("kategori", "kat_karsiligi")
        konum = (request.form.get("konum") or "").strip()
        yil = (request.form.get("yil") or "").strip()
        aciklama = (request.form.get("aciklama") or "").strip()
        detay = (request.form.get("detay") or "").strip()
        ozellikler = (request.form.get("ozellikler") or "").strip()
        onecikar = 1 if request.form.get("onecikar") else 0
        sira = request.form.get("sira") or "0"
        try:
            sira = int(sira)
        except ValueError:
            sira = 0

        mevcut = None
        if proje_id:
            mevcut = db.execute("SELECT * FROM projects WHERE id = ?", (int(proje_id),)).fetchone()

        # --- kapak görseli ---
        kapak = mevcut["image"] if mevcut else ""
        foto = request.files.get("foto")
        if foto and foto.filename:
            if allowed_file(foto.filename):
                ext = foto.filename.rsplit(".", 1)[1].lower()
                if not _gorsel_gecerli(foto.stream, ext):
                    flash("Kapak görseli okunamadı (geçerli bir resim dosyası değil).", "warning")
                else:
                    ad = f"{uuid.uuid4().hex}.{ext}"
                    foto.save(os.path.join(app.config["UPLOAD_FOLDER"], ad))
                    kapak = url_for("static", filename=f"uploads/{ad}")
            else:
                flash("Kapak görseli için geçersiz dosya türü.", "warning")

        # --- galeri ---
        galeri = []
        if mevcut and mevcut["gallery"]:
            try:
                galeri = json.loads(mevcut["gallery"]) or []
            except (TypeError, ValueError):
                galeri = []
        for dosya in request.files.getlist("galeri"):
            if dosya and dosya.filename and allowed_file(dosya.filename):
                ext = dosya.filename.rsplit(".", 1)[1].lower()
                if not _gorsel_gecerli(dosya.stream, ext):
                    flash(f"{dosya.filename} resim olarak okunamadı, atlandı.", "warning")
                    continue
                ad = f"{uuid.uuid4().hex}.{ext}"
                dosya.save(os.path.join(app.config["UPLOAD_FOLDER"], ad))
                galeri.append(url_for("static", filename=f"uploads/{ad}"))

        slug_temel = slugify(baslik)
        slug = benzersiz_slug(db, slug_temel, int(proje_id) if proje_id else None)

        if mevcut:
            db.execute(
                """UPDATE projects SET title=?, slug=?, description=?, long_description=?, image=?,
                          gallery=?, status=?, category=?, location=?, year=?, details=?,
                          featured=?, order_num=? WHERE id=?""",
                (baslik, slug, aciklama, detay, kapak, json.dumps(galeri, ensure_ascii=False),
                 durum, kategori, konum, yil, ozellikler, onecikar, sira, int(proje_id)),
            )
            flash("Proje güncellendi.", "success")
        else:
            db.execute(
                """INSERT INTO projects (title, slug, description, long_description, image, gallery,
                          status, category, location, year, details, featured, order_num)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (baslik, slug, aciklama, detay, kapak, json.dumps(galeri, ensure_ascii=False),
                 durum, kategori, konum, yil, ozellikler, onecikar, sira),
            )
            flash("Proje eklendi.", "success")
        db.commit()
        return redirect(url_for("admin_projeler"))

    projects = db.execute("SELECT * FROM projects ORDER BY order_num ASC, id DESC").fetchall()
    return render_template("admin/projeler.html", projeler=projects, get_setting=get_setting)


@app.route("/yonetim/panel/projeler/<int:proje_id>/json")
@login_required
def admin_proje_json(proje_id):
    db = get_db()
    row = db.execute("SELECT * FROM projects WHERE id = ?", (proje_id,)).fetchone()
    if not row:
        abort(404)
    return jsonify({
        "id": row["id"], "baslik": row["title"], "durum": row["status"],
        "kategori": row["category"] or "kat_karsiligi", "konum": row["location"] or "",
        "yil": row["year"] or "", "aciklama": row["description"] or "",
        "detay": row["long_description"] or "", "ozellikler": row["details"] or "",
        "onecikar": bool(row["featured"]), "sira": row["order_num"],
        "foto": row["image"] or "",
        "galeri": json.loads(row["gallery"]) if row["gallery"] else [],
    })


@app.route("/yonetim/panel/projeler/<int:proje_id>/sil", methods=["POST"])
@login_required
def admin_proje_sil(proje_id):
    db = get_db()
    db.execute("DELETE FROM projects WHERE id = ?", (proje_id,))
    db.commit()
    flash("Proje silindi.", "info")
    return redirect(url_for("admin_projeler"))


@app.route("/yonetim/panel/smtp-test", methods=["POST"])
@login_required
def admin_smtp_test():
    # Kullanıcı "Kaydet ve test et"e bastıysa formdaki (henüz kaydedilmemiş) ayarlar da işlenir
    if any(k.startswith("setting_") for k in request.form):
        _kaydet_ayarlar(get_db())
    ok, hata = mail_gonder_detay(
        "[Onhas] SMTP testi",
        "Bu mesaj yönetim panelindeki 'Test maili gönder' düğmesiyle gönderildi.\n"
        "Aldıysanız form bildirimleri de çalışıyor demektir.",
    )
    if ok:
        flash("Test maili gönderildi. Gelen kutusunu (ve spam klasörünü) kontrol edin.", "success")
    else:
        flash(f"Test maili gönderilemedi: {hata}", "danger")
    return redirect(url_for("admin_ayarlar"))


@app.route("/yonetim/panel/mesajlar", methods=["GET", "POST"])
@login_required
def admin_mesajlar():
    db = get_db()
    if request.method == "POST":
        islem = request.form.get("islem")
        mid = request.form.get("id")
        if islem == "okundu" and mid:
            db.execute("UPDATE messages SET is_read = 1 WHERE id = ?", (int(mid),))
        elif islem == "sil" and mid:
            db.execute("DELETE FROM messages WHERE id = ?", (int(mid),))
        db.commit()
        return redirect(url_for("admin_mesajlar"))
    mesajlar = db.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()
    okunmamis = db.execute("SELECT COUNT(*) AS c FROM messages WHERE is_read = 0").fetchone()["c"]
    return render_template("admin/mesajlar.html", mesajlar=mesajlar, okunmamis=okunmamis,
                           get_setting=get_setting)


def _kaydet_ayarlar(db):
    """Ayarlar formundaki `setting_*` alanlarını doğrulayıp kaydeder."""
    for key in request.form:
        if not key.startswith("setting_"):
            continue
        sk = key.replace("setting_", "", 1)
        if sk not in IZINLI_AYARLAR:
            continue   # beyaz liste dışındaki anahtar yazılmaz
        value = request.form.get(key, "")
        # SMTP şifresi: alan boş bırakıldıysa mevcut şifre korunur
        if sk == "smtp_pass" and not value.strip():
            continue
        if sk == "smtp_host":
            value = value.strip()
            for onek in ("smtp://", "smtps://", "http://", "https://"):
                if value.startswith(onek):
                    value = value[len(onek):]
            value = value.strip("/").strip()
            if value and ("@" in value or " " in value or "." not in value):
                flash("SMTP sunucusu bir alan adı olmalı (ör. smtp.purelymail.com) — e-posta adresi değil. Kaydedilmedi.", "warning")
                continue
        elif sk in ("smtp_user", "smtp_from", "smtp_to"):
            value = value.strip()
            if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
                etiket = {"smtp_user": "Kullanıcı", "smtp_from": "Gönderen", "smtp_to": "Alıcı"}[sk]
                flash(f"{etiket} tam bir e-posta adresi olmalı (ör. info@onhas.com.tr) — kaydedilmedi.", "warning")
                continue
        elif sk in ("instagram_url", "facebook_url", "youtube_url"):
            value = value.strip()
            if value and not value.startswith(("http://", "https://")):
                value = ""
        db.execute(
            """INSERT INTO settings (key, value) VALUES (?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (sk, value),
        )
    db.commit()


@app.route("/yonetim/panel/ayarlar", methods=["GET", "POST"])
@login_required
def admin_ayarlar():
    db = get_db()

    if request.method == "POST":
        _kaydet_ayarlar(db)

        # Change password
        new_password = request.form.get("new_password", "").strip()
        new_password_confirm = request.form.get("new_password_confirm", "").strip()

        if new_password:
            mevcut_sifre = request.form.get("current_password", "").strip()
            kendi = db.execute(
                "SELECT password FROM users WHERE id = ?", (int(current_user.id),)
            ).fetchone()
            if not mevcut_sifre or not bcrypt.checkpw(
                mevcut_sifre.encode("utf-8"), (kendi["password"] or "").encode("utf-8")
            ):
                flash("Mevcut şifreniz doğru değil.", "danger")
            elif new_password != new_password_confirm:
                flash("Yeni şifreler eşleşmiyor.", "danger")
            elif len(new_password) < 12:
                flash("Yeni şifre en az 12 karakter olmalıdır.", "danger")
            else:
                hashed = bcrypt.hashpw(
                    new_password.encode("utf-8"), bcrypt.gensalt()
                )
                db.execute(
                    "UPDATE users SET password = ? WHERE id = ?",
                    (hashed.decode("utf-8"), int(current_user.id)),
                )
                db.commit()
                logout_user()
                flash("Şifre güncellendi. Yeni şifrenizle tekrar giriş yapın.", "success")
                return redirect(url_for("admin_login"))

        db.commit()
        flash("Ayarlar güncellendi.", "success")
        return redirect(url_for("admin_ayarlar"))

    settings = db.execute("SELECT * FROM settings ORDER BY key ASC").fetchall()

    return render_template(
        "admin/ayarlar.html",
        settings=settings,
        get_setting=get_setting,
    )


@app.route("/yonetim/panel/upload", methods=["POST"])
@login_required
def admin_upload():
    if "file" not in request.files:
        return jsonify({"success": False, "message": "Dosya seçilmedi."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"success": False, "message": "Dosya seçilmedi."}), 400

    if file and allowed_file(file.filename):
        ext = file.filename.rsplit(".", 1)[1].lower()
        if not _gorsel_gecerli(file.stream, ext):
            return jsonify({"success": False, "message": "Dosya geçerli bir resim değil."}), 400
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
        file.save(filepath)
        file_url = url_for("static", filename=f"uploads/{unique_name}")
        return jsonify({"success": True, "url": file_url, "filename": unique_name})

    return jsonify({"success": False, "message": "Geçersiz dosya türü."}), 400


# Static files helper
@app.route("/static/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# ---------------------------------------------------------------------------
# robots.txt & sitemap.xml
# ---------------------------------------------------------------------------
AI_BOTS = (
    "GPTBot", "ChatGPT-User", "OAI-SearchBot", "CCBot", "ClaudeBot", "Claude-Web",
    "anthropic-ai", "Google-Extended", "PerplexityBot", "Bytespider", "Amazonbot",
    "Applebot-Extended", "meta-externalagent", "cohere-ai", "Diffbot", "YouBot",
    "Timpibot", "ImagesiftBot", "Omgilibot", "FacebookBot",
)


@app.route("/robots.txt")
def robots_txt():
    lines = ["# Onhas İnşaat — yapay zekâ kazıyıcılarına kapalı", ""]
    for bot in AI_BOTS:
        lines += [f"User-agent: {bot}", "Disallow: /", ""]
    lines += [
        "User-agent: *",
        "Allow: /",
        "Disallow: /yonetim",
        "Disallow: /static/uploads",
        "",
        f"Sitemap: {request.url_root.rstrip('/')}/sitemap.xml",
        "",
    ]
    return app.response_class("\n".join(lines), mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    pages = []
    for endpoint, priority in (
        ("index", "1.0"), ("hakkimizda", "0.8"), ("projeler", "0.9"),
        ("neler_yaptik", "0.8"), ("iletisim", "0.7"),
    ):
        pages.append(
            f"  <url><loc>{request.url_root.rstrip('/')}{url_for(endpoint)}</loc>"
            f"<changefreq>monthly</changefreq><priority>{priority}</priority></url>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(pages)
        + "\n</urlset>\n"
    )
    return app.response_class(xml, mimetype="application/xml")


# ---------------------------------------------------------------------------
# Security Headers
# ---------------------------------------------------------------------------
@app.after_request
def add_security_headers(response):
    """Her response'a güvenlik başlıkları ekle."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "0"   # modern tarayıcılarda kullanımdan kalktı
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=(), payment=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    # Yapay zekâ kazıyıcılarına "içeriği eğitim/derleme için kullanma" işareti
    if not request.path.startswith("/yonetim"):
        response.headers["X-Robots-Tag"] = "noai, noimageai"
    # Public sayfalar için sıkı CSP
    if request.path.startswith("/yonetim"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"script-src 'self' 'nonce-{getattr(g, 'csp_nonce', '')}' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "img-src 'self' data: https:; "
            "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; "
            "frame-src 'self' https://www.google.com; "
            "connect-src 'self' https://cdn.jsdelivr.net"
        )
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"script-src 'self' 'nonce-{getattr(g, 'csp_nonce', '')}' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
            "img-src 'self' data: https:; "
            "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; "
            "frame-src 'self' https://www.google.com; "
            "connect-src 'self' https://cdn.jsdelivr.net"
        )
    return response


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    init_db()
    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug_mode, host="0.0.0.0", port=5000)
else:
    # Initialize DB on import (for gunicorn/wsgi)
    with app.app_context():
        init_db()

# ---------------------------------------------------------------------------
# Statik dosyalar için gzip (CSS/JS/SVG) — 691 KB'lık three.js gibi dosyaları ~4x küçültür
# ---------------------------------------------------------------------------
import gzip as _gzip


@app.after_request
def static_sikistir(response):
    try:
        if (
            request.path.startswith("/static/")
            and response.status_code == 200
            and "gzip" in (request.headers.get("Accept-Encoding") or "")
            and response.mimetype in ("text/css", "text/javascript", "application/javascript",
                                      "image/svg+xml", "application/json")
        ):
            response.direct_passthrough = False   # stream yerine belleğe al (gzip için gerekli)
            veri = response.get_data()
            if len(veri) > 700:
                sikistirilmis = _gzip.compress(veri, 6)
                response.set_data(sikistirilmis)
                response.headers["Content-Encoding"] = "gzip"
                response.headers["Content-Length"] = str(len(sikistirilmis))
                response.headers["Vary"] = "Accept-Encoding"
    except Exception:
        pass
    return response
