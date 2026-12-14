# Onhas Yapı — Devir / Handoff (VS Code)

> Canlı: https://www.onhas.com.tr · Kod: bu repo (`volcanoche35/onhas-cms`) · Hazırlayan: Hermes · Güncelleme: 2026-12-13

## 1. Site kimliği
- **Onhas Yapı** — İzmir / Güzelbahçe merkezli inşaat firması.
- **Stack:** Python Flask + SQLite + Jinja2 (SSR), Bootstrap 5, koyu + altın tema.
- **Sayfalar:** `/` Anasayfa · `/hakkimizda` · `/projeler` · `/neler-yaptik` · `/iletisim`
- **Admin:** `/yonetim` (giriş) → `/yonetim/panel` (içerik / projeler / ayarlar / upload)
- **Kod:** `app.py` (~660 satır, tüm rotalar + CMS), `templates/`, `static/{css,js,img,uploads}`

## 2. Çalışma & yayın
- **Veri:** `instance/onhas.db` (SQLite). Container'a mount → **DB değişikliği ANINDA canlı.**
  - mount: `/var/www/onhas-cms/instance -> /app/instance` · `static/uploads -> /app/static/uploads`
- **Kod değişikliği:** imaj rebuild + **Coolify deploy** gerekir (push ≠ canlı). Container `onhas-cms:latest` (Flask/Gunicorn :5000); Traefik `onhas.com.tr` + `www.onhas.com.tr` → `onhas-cms:5000`.
- **Lokal:** `pip install -r requirements.txt && python app.py` → http://localhost:5000

## 3. Açık sorunlar (öncelik sırası)
1. 🔴 **Demo verisi canlıda** — `projects` tablosu seed: "Villa Projesi / Toplu Konut / Ofis Binası" (hepsi görselsiz). İstatistikler (20+ yıl / 150+ proje / 200+ müşteri / 50+ ekip) varsayılan **ve admin'den düzenlenemiyor** (bu key'ler `contents`'te yok). Gerçek içerikle değiştirilmeli.
2. 🔴 **Proje görsel + rozet bug'ı** — `templates/index.html` proje kartı `proje.foto` / `proje.durum` kullanıyor; DB kolonları `image` / `status`. → Görsel çıkmıyor, tüm projeler hep "Gelecek" rozeti. **Düzelt:** `proje.foto`→`proje.image`, `proje.durum`→`proje.status`.
3. 🟠 **Hero başlığı CMS'ten gelmiyor** — `index.html` H1 sabit ("Geleceğe Sağlam Temeller Atıyoruz"); `site.hero_title` / `site.hero_subtitle` kullanılmıyor.
4. 🟡 Küçük — footer `tel:` linki WhatsApp numarasını kullanıyor (`+` yok); `settings.telefon` değerinde baş boşluk.
5. 🔒 **Güvenlik:** admin, `app.py`'deki **seed varsayılan parolasıyla** gelebilir → `/yonetim/panel/ayarlar`'dan **hemen değiştir** (parolayı bu dosyaya yazmıyorum).

## 4. İyileştirme fikirleri
- Gerçek proje + fotoğraflar, gerçek referans/istatistik
- SEO: Open Graph + `LocalBusiness` JSON-LD, canonical, sitemap/robots → yerel Google görünürlüğü
- İletişim formu (şu an yalnız tel / WhatsApp / mail), Google Maps gömme
- Görsel optimizasyon (lazy-load, WebP)

## 5. Bekleyen kararlar (Volkan)
- Gerçek müşteri mi, demo/portfolyo mu? Elde gerçek proje + fotoğraf var mı?
- İlk hamle: **(A)** kod bug'larını düzelt + deploy · **(B)** admin'den gerçek veri gir · **(C)** SEO/marka rötuşu

## 6. VS Code'da araçlar
- `hermes` (terminal) → Hermes ajanı, **DeepSeek** (varsayılan, çalışıyor)
- `claude` (terminal) → Claude Code, **Pro abonelik** ile Opus/Sonnet (API'siz)
- `codex` → kuruldu (v0.177.1); `codex login` (ChatGPT hesabı) bekliyor

---
Ek: tam konuşma için `docs/SOHBET-vscode-onhas.md`.

---

## 8. Güvenlik katmanı (2026-12-13 eklendi)

| Katman | Nerede | Ne yapıyor |
|---|---|---|
| AI bot engeli (bildirim) | `/robots.txt` | GPTBot, ChatGPT-User, OAI-SearchBot, CCBot, ClaudeBot, anthropic-ai, Google-Extended, PerplexityBot, Bytespider, Amazonbot, Applebot-Extended, meta-externalagent vb. → `Disallow: /` |
| İçerik kullanım işareti | yanıt başlığı `X-Robots-Tag: noai, noimageai` | Desteğe uyan kazıyıcılara "eğitim/derleme için kullanma" der |
| Telefon kazıma zorlaştırma | `templates/_macros.html` + `static/js/main.js` | Numara HTML'de bitişik string olarak durmaz (parçalı span), `tel:` bağlantısı JS ile kurulur; JSON-LD'de `telephone` alanı kaldırıldı |
| Hız sınırı | `app.py` → `_guard()` | IP başına 90 istek/60 sn, aşınca 429 + `Retry-After` (IP `X-Forwarded-For`'dan; özel ağ adresleri muaf) |
| CSRF katmanı | `app.py` → `_guard()` | POST/PUT/PATCH/DELETE'te `Origin`/`Referer` host kontrolü |
| Brute-force kilidi | `app.py` → `admin_login()` | 5 hatalı deneme/60 sn; başarılı girişte sayaç sıfırlanır |
| Güvenlik başlıkları | `after_request` | CSP, HSTS (1 yıl), X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, COOP |
| Yükleme kısıtı | `ALLOWED_EXTENSIONS` | svg kaldırıldı (same-origin serviste stored XSS riski), 16 MB sınır |
| Oturum çerezi | `app.config` | Secure + HttpOnly + SameSite=Lax; `SECRET_KEY` kalıcı: değer `.secret_key` dosyasında saklanır, konteynere `-e SECRET_KEY=$(cat .secret_key)` ile geçirilir (uygulama dosyayı doğrudan okumaz; env yoksa üretimde açılmaz) |

⚠️ **Yapılmayan / müşteriye kalan:** admin parolası hâlâ koddaki seed değeri → `/yonetim/panel/ayarlar`'dan değiştirilmeli. Görünür telefon numarası herkese açıktır; tam gizlilik isteniyorsa iletişim formu + captcha/honeypot gerekir (form henüz yok).

## 9. Güncel iletişim bilgisi
- Telefon (ayarlar.telefon): **+90 532 476 10 56**
- WhatsApp (ayarlar.whatsapp): 905336400937 — **güncellenmedi**, müşteri onayı bekliyor

---

## 10. Proje yönetimi + iletişim formu (2026-12-13)

### Proje ekleme (admin)
`/yonetim/panel/projeler` → **Yeni Proje Ekle**. Alanlar:
- **Başlık** (slug otomatik üretilir: `guzelbahce-deniz-villasi`)
- **Model**: Kat Karşılığı / Kendi Arsamız / Anahtar Teslim
- **Durum**: Devam Ediyor / Tamamlandı / Yakında
- **Konum**, **Teslim Yılı**
- **Kapak fotoğrafı** (tek) + **Galeri fotoğrafları** (çoklu, mevcuda eklenir)
- **Kısa açıklama** (kartlarda, 240 karakter) + **Genel açıklama** (detay sayfasında)
- **Künye / Özellikler**: her satır `Etiket: Değer`
  ```
  Daire Tipleri: 2+1, 3+1
  2+1 Daire: 95 m²
  3+1 Daire: 145 m²
  Toplam İnşaat Alanı: 4.200 m²
  Denize Uzaklık: 1,2 km
  Merkeze Uzaklık: 800 m
  ```
- **Sıra No** (küçük önce) + **anasayfada öne çıkar** kutusu

Görseller `static/uploads` (mount) → yükleme anında canlı. Kod değişikliği deploy ister.

### Görünen yerler
- **Anasayfa**: "Öne Çıkan Projeler" yatay slider (öne çıkar işaretliler; yoksa ilk 6)
- **/projeler**: slider + grid, kart → detay
- **/projeler/&lt;slug&gt;**: kapak, genel açıklama, galeri, sağda yapışkan künye + CTA

### İletişim formu
`/iletisim#mesaj` → ad, telefon, e-posta, mesaj, KVKK onayı.
- Her mesaj **`messages` tablosuna** yazılır (kaybolmaz), `/yonetim/panel/mesajlar`'dan okunur
- Bot koruması: honeypot alanı + 3 saniyeden hızlı gönderim reddi + IP hız sınırı
- **E-posta gönderimi SMTP ayarı ister.** Container'a şu env'ler verilmeli:
  `SMTP_HOST`, `SMTP_PORT` (587), `SMTP_USER`, `SMTP_PASS`, `CONTACT_TO` (varsayılan: settings.email), `SMTP_FROM`
- SMTP yoksa form yine çalışır; mesaj panelde görünür ama mail gitmez (`sent_mail=0`)

## 11. Güncel iletişim
- Telefon: **+90 532 476 10 56** · WhatsApp: **905324761056** (ikisi de güncel)
- Görünen e-posta: `info@onhasyapi.com.tr` — müşteri `info@onhas.com.tr` dedi, **teyit bekliyor**

---

## 12. Eklenen örnek projeler (2026-12-13)
`projeler /Biten_projeler/` altındaki gerçek fotoğraflardan iki proje girildi:

| Proje | Konum | Fotoğraf | Künye |
|---|---|---|---|
| Yelki Villa | Yelki, Güzelbahçe / İzmir | 9 (kapak: havuzlu dış cephe) | Özel Havuz: Var |
| Seferihisar Konut Projesi | Seferihisar / İzmir | 4 | Daire Sayısı: 6 · Daire Tipi: 2+1 |

- Fotoğraflar `static/uploads/` içine **1600 px / kalite 82, EXIF temizlenmiş** olarak işlendi (WhatsApp görsellerinde konum verisi kalmasın).
- Yıl bilgisi müşteriden gelmedi → boş bırakıldı, uydurulmadı.
- `/projeler` sayfasında slider tek başına gösteriliyor (grid tekrarı kaldırıldı).
- Görseller mount'ta → yeni fotoğraf yüklemek deploy gerektirmez; kod değişikliği gerektirir.

## 13. E-posta
Görünen ve form alıcısı: **info@onhas.com.tr** (müşteri teyit etti).
SMTP bilgileri hâlâ eksik; form mesajları `messages` tablosunda birikiyor.

---

## 14. Güvenlik sıkılaştırması (2026-12-14)

### Yapılanlar
- **Sabit şifre koddan çıktı.** İlk kurulumda `ADMIN_PASSWORD` ortam değişkeni okunur; yoksa
  rastgele şifre üretilip `instance/.ilk-yonetici-sifresi` (0600) dosyasına yazılır. Depoda şifre yok.
- **`instance/onhas.db` git takibinden çıkarıldı** (+ .gitignore). Müşteri mesajları artık depoya girmiyor.
  Not: eski commit'lerde duruyor; geçmişten silmek için `git filter-repo` + force-push gerekir.
- **CSRF koruması** (Flask-WTF `CSRFProtect`) tüm POST formlarında; 8 form gizli token taşıyor.
  HTTPS'te Referer zorunlu (`WTF_CSRF_SSL_STRICT`).
- **Açık yönlendirme kapatıldı:** `next` yalnız `/...` (// ve \ yok) kabul ediyor.
- **Oturum geçersizleştirme:** oturum kimliği şifre özetinin son 12 karakterini taşıyor →
  şifre değişince eski çerezler düşer. Şifre değiştirmek mevcut şifreyi sorar, en az 12 karakter ister.
- **IP sahteciliği:** `client_ip()` X-Forwarded-For'un SON değerini alır (Traefik'in eklediği gerçek IP).
- **Görsel doğrulama:** yüklenen resimler Pillow `verify()` ile kontrol edilir (uzantıya güvenilmez).
- **XSS:** admin modal başlığı `innerHTML` yerine DOM API; bağlantı alanlarında yalnız http(s).
- **SECRET_KEY** üretimde zorunlu (yoksa uygulama açılmaz).
- `.dockerignore`: `.secret_key`, `instance/`, `.env*`, `docs/`, `projeler*/` imaja girmiyor.
- `X-XSS-Protection: 0`, `login_attempts` bellek temizliği.

### Açık kalanlar (bilinçli)
- CSP'de admin tarafında `'unsafe-inline'` ve CDN genişliği; CDN dosyalarına SRI eklenebilir.
- `/yonetim/cikis` GET; POST+CSRF'ye çevrilebilir.
- Harita (`harita_embed`) escape ediliyor → kullanılırsa iframe görünmez; güvenli render için
  yalnız Google Maps embed URL'si saklanmalı.
- Yedekleme: `instance/onhas.db` için günlük kopya cron'u yok (önerilir).

---

## 15. Sertleştirme turu 2 (2026-12-14)

- **SRI (Subresource Integrity):** Bootstrap CSS/JS ve Bootstrap Icons CDN'den alınıyor ama
  `integrity="sha384-..."` + `crossorigin="anonymous"` ile sabitlendi; CDN'deki dosya değişirse
  tarayıcı yüklemez. Google Fonts dinamik CSS döndürdüğü için SRI konamaz (kabul edilen istisna).
- **CSP nonce:** inline `<script>` blokları artık her istekte üretilen tek kullanımlık
  `nonce="{{ csp_nonce }}"` taşıyor; `script-src` hem public hem admin tarafında `'unsafe-inline'`
  olmadan çalışıyor. `style-src` hâlâ `'unsafe-inline'` (156 satır içi `style=` özniteliği var;
  büyük refactor, düşük risk).
- **Konteyner kök değil:** Dockerfile `USER app` (uid 1001), `HOME=/app`. Host'ta `instance/` ve
  `static/uploads/` 1001:1001 sahipliğinde olmalı (chown yapıldı, yedek: `/root/backups/`).
- **Ayar beyaz listesi:** `admin_ayarlar` yalnız `IZINLI_AYARLAR` anahtarlarını yazar.
- **Harita güvenli:** `harita_embed` alanına ham iframe yapıştırılsa bile yalnız Google Maps
  `src` adresi çıkarılıp bizim iframe'imiz kurulur (`harita_url`), host doğrulanır.
- Doğrulama: canlıda CSP başlığındaki nonce = HTML'deki nonce; CDP ile 0 CSP/SRI ihlali;
  Bootstrap ve ikon fontu gerçekten yüklendi.
- **Kalan:** yok. Git geçmişi `git filter-repo` ile temizlendi (force-push yapıldı).

---

## 16. Kapanış (2026-12-14)

- `/yonetim/cikis` artık **POST + CSRF** (GET 405). Sidebar'daki bağlantı form butonuna döndü; görünüm aynı.
- Git geçmişinden `instance/` tamamen çıkarıldı (`git filter-repo --path instance/ --invert-paths`,
  force-push). Repo yedeği: `/root/backups/onhas-repo-yedek-*.git`. Commit hash'leri değişti.
- Tek seferlik DB yedeği: `/root/backups/onhas-son-*.db` (otomatik yedek cron'u bilinçli olarak yok).
- `instance/` ve `static/uploads/` sahipliği 1001:1001 (konteyner `USER app`).

## 17. Hero: Three.js ile 3B logo inşası (2026-12-14)

Ana sayfa hero'sundaki 4 parçalı SVG slayt galerisi kaldırıldı; yerine logo sıfırdan inşa ediliyormuş gibi 3B animasyon geldi.

- Dosyalar: `static/js/hero-logo.js` (sahne + zaman çizelgesi), `static/js/vendor/three.module.min.js` (0.170, yerel kopya — CDN bağımlılığı yok), `static/js/vendor/SVGLoader.js` (import satırı yerel kopyaya yönlendirildi).
- Logo geometrisi: `onhas-logo.svg`'nin 7 kelime-markası path'i (O, N, H, A, S + 2 kırmızı şevron) `SVGLoader` ile ekstrüde edilir; tagline path'i dahil edilmez.
- Döngü 12 sn: 0-0.7 ızgara → 0.7-4.6 sırayla (soldan sağa) parçalar tel kafes→katı olarak uçar/kilitlenir → 4.6-9.4 sergileme (salınım + altın ışık süpürmesi) → 9.4-11.4 çözülme → baştan.
- `prefers-reduced-motion: reduce` → tek statik kare; WebGL yoksa `heroLogoFallback` (hero-vinc.svg) görünür; IntersectionObserver + `document.hidden` ile görünmezken durur.
- İşaretçi (pointer) paralaksı camera'da; tema sabit koyu (`data-theme="dark"`).
- **Renk kalibrasyonu:** `toneMapping = NoToneMapping` (ACES filmic maviyi pastelleştiriyordu), ışıklar ambient `0xa8b6ff` 0.95 / key 1.9 / rim `0xffc48a` 0.7, `metalness 0.04`, `roughness 0.5`, emissive 0.18 (indigo) / 0.32 (kırmızı). Ölçülen median: mavi (52,43,129) ≈ marka `#2F2483` (47,36,131); kırmızı (169,28,26) ≈ marka `#B50D09` (181,13,9).
- `app.py`: `/static/` altındaki metin tabanlı dosyalar için **gzip** eklendi (`static_sikistir`) — three.js 691 KB → 171 KB. Cache-Control hâlâ no-cache (ETag ile 304).
- Ölçümler (canlı, headless Chrome): canvas 544×470, 7. saniye parlak piksel ~7.2k, JS/CSP hatası 0, yatay taşma yok; mobil 390px'te canvas 364×310 aynı kadraj.

## 18. Logo standardizasyonu (2026-12-14, sonrası)

Tek standart: **indigo `#2F2483` + kırmızı `#B50D09` (açık zemin) / ivory `#F5EFE6` + kırmızı `#B50D09` (koyu zemin)**. Tüm logo dosyaları aynı 8 path'i kullanır (geometri birebir).

- **Düzeltilen renk:** `onhas-logo-light.svg`, `onhas-mark-light.svg`, `onhas-wordmark-light.svg` ve bunların raster kopyaları + `og-image.png` kırmızıyı `#E0312A` kullanıyordu → marka kırmızısı `#B50D09`'a çekildi (SVG'de string değişimi; PNG'lerde alfa çözümlemeli piksel dönüşümü, og 13.755 px).
- **Bozuk ikonlar onarıldı:** `icon-512.png` (içerik 425/512 px'te kesiliyordu) ve `apple-touch-icon.png` (93/180 px) yeniden üretildi — Chrome headless ile `onhas-mark-light.svg`'ten, tam kare opaque (iOS/PWA maskesi kendi köşe yuvarlamasını uygular); `favicon-32.png` yuvarlatılmış köşeli. ⚠️ Chrome headless'te `window-size` yetmiyor: `Emulation.setDeviceMetricsOverride` ile boyut vermezsen görüntü ~457 px yükseklikte kesiliyor (eski ikonların bozukluk sebebi buydu).
- **Admin paneli:** sidebar/login'deki `◎` metin simgesi (`&#9678;`) gerçek logo markı (`onhas-mark-light.svg`) ile değiştirildi (6 şablon).
- **Hero (three.js):** zaten `#2f2483` / `#b50d09`; renk kalibrasyonu §17'de.
- **Kalan (bilinçli):** `onhas-wordmark-ivory.svg` (tamamen ivory) ve `onhas-wordmark-red.svg` (tamamen kırmızı) hiçbir şablonda kullanılmıyor; `onhas-logo.png`, `onhas-wordmark.png`, `onhas-logo-light.png` da kullanılmıyor (yedek varyantlar). Açık tema kapalı olduğu için `*-on-light` / `ph-ink-dark` görselleri indirilse de hiç görünmüyor (ileride açık tema gerekirse hazır).
- **Müşteri PDF'i:** logonun renk referansı olarak PDF istendi ama dosya sunucuya ulaşmadı; standart mevcut SVG'lerin hex'leri (`#2F2483` / `#B50D09` / `#F5EFE6`) baz alınarak uygulandı. PDF gelirse renkler birebir karşılaştırılmalı.

## 19. Tek renk standardı — PDF doğrulaması (2026-12-14)

Müşteri logonun orijinal PDF'ini repoya koydu: `onhas logo.pdf` (824.84 × 386.51 pt, CorelDRAW, 1 sayfa, 8 dolgu yolu, CMYK).

- **PDF ile SVG birebir:** `onhas-logo.svg` ile PDF rasteri IoU = **0.991**; renkler PDF'ten ölçüldü: **indigo `#2F2483`, kırmızı `#B50D09`** (tagline yolu `#B30D09`, 2/255 fark — ihmal). Yani mevcut hex'ler doğru standart.
- **Palet tek standarda indirildi (CSS):** Sanzo Wada'dan gelen ek renkler kaldırıldı →
  - `--accent-hover` `#CC1236` → `#C4100B` (marka kırmızısının açığı)
  - `--accent-soft` `#EEB480` (altın) → `#F5EFE6` (ivory) — 39 kullanım (hero başlık vurgusu, ikonlar, ince çizgiler, etiketler)
  - `--text-secondary` `#B5B1D8` → `rgba(245,239,230,0.72)`; `--text-muted` `#7B789C` → `rgba(245,239,230,0.46)`; `--soft-rgb` → `245,239,230`
  - Palet artık: **#051230 (zemin) + tonları, #2F2483, #B50D09, #F5EFE6**. Üçüncü taraf renkleri (WhatsApp yeşili, Instagram gradyanı) bilinçli korundu.
- **Hero (three.js) PDF rengine kalibre:** açık ışık (beyaz/ivory), `metalness 0`, `roughness 0.95`, emissive `0.37`/`0.5`, ızgara & tel kafes & tarama ışığı ivory. Ölçüm (canlı): mavi median (49,40,127) ≈ (47,36,131); kırmızı (183,24,22) ≈ (181,13,9).
- **Kalan bilinçli istisnalar:** admin paneli (Bootstrap gri/mavi/yeşil/kırmızı durum renkleri) ve iletişim sayfasındaki WhatsApp/Instagram marka renkleri.

## 20. Marka adı kararı: **Onhas İnşaat** (2026-12-14)

Volkan kararı: site adı "Onhas Yapı" → **"Onhas İnşaat"** (logo PDF'indeki tagline ile uyumlu: ONHAS İNŞAAT).
17 dosyada (tüm şablonlar, admin başlıkları, `app.py` sabitleri, JS başlıkları) + DB'de 6 kayıt (`settings.site_title`, `site_description`; `contents.hero_title`, `about_text`, `footer_text`, `hakkimizda_ozet`) güncellendi. Türkçe ek uyumu: `Onhas Yapı'yı` → `Onhas İnşaat'ı`. "ticari yapı" gibi cins isimler dokunulmadı.
Deploy sonrası canlı: `<title>Onhas İnşaat — Güvenle İnşa Ediyoruz</title>`, JSON-LD `"name": "Onhas İnşaat"`. DB yedeği: `/root/backups/onhas-marka-oncesi-20261214-225238.db`. `og:site_name`, admin `<title>`'ları da güncel.
