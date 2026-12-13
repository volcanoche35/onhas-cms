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
