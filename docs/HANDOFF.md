# Onhas Yapı — Devir / Handoff (VS Code)

> Canlı: https://www.onhas.com.tr · Kod: bu repo (`volcanoche35/onhas-cms`) · Hazırlayan: Hermes · 2026-12-12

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
