/**
 * Onhas Yapı CMS — Ana JavaScript
 * CSP uyumlu (harici dosya, inline yok)
 */

// === Navbar Scroll Efekti ===
window.addEventListener('scroll', function() {
    const nav = document.getElementById('mainNav');
    if (!nav) return;
    if (window.scrollY > 50) {
        nav.classList.add('nav-scrolled');
    } else {
        nav.classList.remove('nav-scrolled');
    }
});

// === TEMA YÖNETİMİ ===
(function() {
    const THEME_KEY = 'onhas-theme';
    
    function getTheme() {
        var saved = localStorage.getItem(THEME_KEY);
        if (saved) return saved;
        return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    }
    
    function setTheme(theme) {
        document.body.setAttribute('data-theme', theme);
        localStorage.setItem(THEME_KEY, theme);
        var icon = document.getElementById('themeIcon');
        if (icon) {
            icon.className = theme === 'light' ? 'bi bi-moon-fill' : 'bi bi-sun-fill';
        }
        var meta = document.querySelector('meta[name="theme-color"]');
        if (meta) meta.content = theme === 'light' ? '#f5f0e8' : '#1a1a2e';
    }
    
    // Başlangıç
    setTheme(getTheme());
    
    // Toggle fonksiyonu (butondan çağrılır)
    window.toggleTheme = function() {
        var current = document.body.getAttribute('data-theme');
        setTheme(current === 'light' ? 'dark' : 'light');
    };
})();

// === Telefon bağlantıları (kazıyıcılara karşı JS ile kurulur) ===
document.querySelectorAll('a.tel-link[data-tel]').forEach(function (a) {
    var t = a.getAttribute('data-tel');
    if (t) { a.setAttribute('href', t); }
});

// === Proje slider'ı ===
document.querySelectorAll('[data-slider-prev], [data-slider-next]').forEach(function (btn) {
    btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-slider-prev') || btn.getAttribute('data-slider-next');
        var el = document.getElementById(id);
        if (!el) return;
        var slide = el.querySelector('.proj-slide');
        var step = slide ? slide.getBoundingClientRect().width + 22 : 320;
        el.scrollBy({ left: btn.hasAttribute('data-slider-next') ? step : -step, behavior: 'smooth' });
    });
});

// === Proje fotoğraf slider'ı (sayfa içinde, sekme açmadan) ===
document.querySelectorAll('.gal-wrap').forEach(function (wrap) {
    var track = wrap.querySelector('.gal-slider');
    if (!track) return;
    var slides = track.querySelectorAll('.gal-slide');
    var counter = wrap.querySelector('.gal-index');
    var thumbs = wrap.querySelectorAll('.gal-thumb');
    var total = slides.length;
    if (total < 2) return;

    function current() { return Math.round(track.scrollLeft / track.clientWidth); }
    function go(i) {
        i = Math.max(0, Math.min(total - 1, i));
        track.scrollTo({ left: i * track.clientWidth, behavior: 'smooth' });
    }
    function sync() {
        var i = current();
        if (counter) counter.textContent = i + 1;
        thumbs.forEach(function (t, j) { t.classList.toggle('active', j === i); });
        if (thumbs[i] && thumbs[i].scrollIntoView) {
            thumbs[i].scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
        }
    }

    wrap.querySelectorAll('.gal-btn').forEach(function (btn) {
        btn.addEventListener('click', function () {
            go(current() + (btn.getAttribute('data-gal') === 'next' ? 1 : -1));
        });
    });
    thumbs.forEach(function (t) {
        t.addEventListener('click', function () { go(parseInt(t.getAttribute('data-i'), 10)); });
    });
    track.addEventListener('scroll', function () { window.clearTimeout(track._t); track._t = window.setTimeout(sync, 90); }, { passive: true });
    track.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowRight') { e.preventDefault(); go(current() + 1); }
        if (e.key === 'ArrowLeft') { e.preventDefault(); go(current() - 1); }
    });
});

// === Hero çizim döngüsü (varsayılan 2 sn) ===
document.querySelectorAll('.hero-slides[data-rotate]').forEach(function (wrap) {
    var slides = wrap.querySelectorAll('.hero-slide');
    if (slides.length < 2) return;
    var sure = parseInt(wrap.getAttribute('data-rotate'), 10) || 2000;
    var i = 0, timer = null;
    var azHareket = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (azHareket) return;   // hareket hassasiyeti varsa döndürme

    function goster(n) {
        slides[i].classList.remove('is-active');
        i = (n + slides.length) % slides.length;
        slides[i].classList.add('is-active');
    }
    function basla() { if (!timer) timer = window.setInterval(function () { goster(i + 1); }, sure); }
    function dur() { window.clearInterval(timer); timer = null; }

    basla();
    document.addEventListener('visibilitychange', function () {
        if (document.hidden) { dur(); } else { basla(); }
    });
    wrap.addEventListener('mouseenter', dur);
    wrap.addEventListener('mouseleave', basla);
});
