'use strict';
/**
 * Onhas Yapı — Hero: üç boyutlu logo inşası (Three.js).
 *
 * Logo SVG'sinin 7 parçası (O, N, H, A, S + 2 kırmızı şevron) ekstrüde edilerek
 * "sıfırdan tasarlanıyor" gibi sırayla monte edilir, kısa süre sergilenir ve
 * çözülüp döngüye girer. 12 saniyelik döngü.
 *
 * Notlar:
 *  - WebGL yoksa / hareket azaltma (prefers-reduced-motion) açıksa statik
 *    tamamlanmış kare gösterilir (animasyon döngüsü çalışmaz).
 *  - Yalnız görünürken ve sekme öndeyken çalışır (pil/CPU dostu).
 */
import * as THREE from './vendor/three.module.min.js';
import { SVGLoader } from './vendor/SVGLoader.js';

const PATHS = [
  { f: "#2F2483", d: "M 794.792969 111.867188 L 794.84375 111.894531 C 804.675781 116.960938 813.136719 124.019531 818.117188 134.070312 C 826.785156 151.554688 824.574219 174.882812 810.40625 188.902344 C 795.101562 204.050781 772.949219 206.074219 752.578125 203.972656 L 752.511719 203.964844 L 752.441406 203.953125 C 733.757812 200.851562 719.859375 192.214844 707.335938 178.257812 L 705.875 176.628906 L 735.496094 148.082031 L 737.0625 149.875 C 742.0625 155.585938 747.957031 160.074219 755.171875 162.613281 C 763.414062 165.515625 777.132812 167.152344 782.121094 157.945312 C 782.421875 157.390625 782.667969 156.808594 782.851562 156.203125 C 783.902344 152.730469 782.652344 149.328125 780.433594 146.605469 C 777.21875 142.660156 771.9375 139.789062 767.328125 137.789062 C 762.320312 135.617188 757.347656 133.347656 752.460938 130.914062 C 739.34375 124.378906 725.402344 117.457031 717.675781 104.347656 C 709.230469 90.019531 709.65625 72.902344 718.511719 58.863281 C 727.644531 44.382812 739.675781 38.679688 756.261719 36.519531 C 769.019531 34.855469 782.183594 36.550781 794.003906 41.671875 C 803.105469 45.617188 811.488281 51.613281 817.804688 59.289062 L 819.144531 60.917969 L 789.640625 89 L 788.082031 87.257812 C 785.039062 83.851562 781.617188 80.707031 777.6875 78.355469 C 770.351562 73.960938 757.132812 70.707031 753.027344 80.996094 C 751.359375 85.171875 753.5625 89.464844 757.191406 91.730469 L 757.253906 91.769531 C 769.050781 99.660156 782.476562 104.730469 794.738281 111.835938 Z M 794.792969 111.867188 " },
  { f: "#2F2483", d: "M 602.453125 109.425781 L 554.949219 202.640625 L 515.109375 202.648438 L 601.988281 37.980469 L 692.734375 200.089844 L 652.449219 200.410156 Z M 602.453125 109.425781 " },
  { f: "#2F2483", d: "M 407.667969 108.125 L 452.132812 107.859375 L 452.195312 66.421875 L 492.117188 41.046875 L 492.40625 229.671875 L 452.078125 229.78125 L 452.136719 147.546875 L 407.59375 147.546875 L 407.59375 202.90625 L 367.257812 202.769531 L 367.316406 41.484375 L 407.421875 66.441406 Z M 407.667969 108.125 " },
  { f: "#B50D09", d: "M 314.460938 222.539062 L 293.289062 222.445312 L 246.929688 162.507812 L 246.882812 135.371094 Z M 314.460938 222.539062 " },
  { f: "#B50D09", d: "M 215.34375 3.253906 L 236.515625 3.347656 L 282.875 63.285156 L 282.921875 90.421875 Z M 215.34375 3.253906 " },
  { f: "#2F2483", d: "M 290.804688 118.160156 L 291.007812 40.335938 L 331.421875 40.359375 L 331.335938 229.496094 L 238.964844 108.644531 L 239.675781 202.929688 L 199.191406 202.882812 L 199.191406 1 Z M 290.804688 118.160156 " },
  { f: "#2F2483", d: "M 85.355469 37.601562 C 131.699219 37.601562 169.265625 75.167969 169.265625 121.511719 C 169.265625 167.855469 131.699219 205.421875 85.355469 205.421875 C 39.011719 205.421875 1.445312 167.855469 1.445312 121.511719 C 1.445312 75.167969 39.011719 37.601562 85.355469 37.601562 Z M 85.355469 78.09375 C 61.378906 78.09375 41.9375 97.535156 41.9375 121.511719 C 41.9375 145.488281 61.378906 164.925781 85.355469 164.925781 C 109.332031 164.925781 128.769531 145.488281 128.769531 121.511719 C 128.769531 97.535156 109.332031 78.09375 85.355469 78.09375 " }
];

const LOOP = 12.0;
const BUILD_START = 0.7, STAGGER = 0.40, BUILD_DUR = 1.05;
const HOLD_END = 9.4, DISSOLVE_DUR = 1.25, DISSOLVE_STAGGER = 0.06;
const VIEW_W = 824.84, VIEW_H = 386.51;
const CX = 414, CY = 115.5;            // ONHAS kelime markasının merkezi (SVG birimi)
const S = 0.0098;                       // SVG birimi -> sahne birimi

const canvas = document.getElementById('heroLogoCanvas');
const fallback = document.getElementById('heroLogoFallback');
const stage = canvas ? canvas.parentElement : null;

function statikKare() {
  if (fallback) fallback.hidden = false;
  if (canvas) canvas.style.display = 'none';
}

function baslat() {
  if (!canvas || !stage) return;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch (e) {
    statikKare();
    return;
  }
  if (fallback) fallback.hidden = true;

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.22;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
  camera.position.set(0, 0.35, 14.6);

  // --- Işıklar ---
  scene.add(new THREE.AmbientLight(0xa6b4ff, 0.6));
  const key = new THREE.DirectionalLight(0xffffff, 2.7); key.position.set(6, 9, 12); scene.add(key);
  const rim = new THREE.DirectionalLight(0xffb066, 2.2); rim.position.set(-9, -3, 6); scene.add(rim);
  const gold = new THREE.PointLight(0xffb347, 0, 26, 2); gold.position.set(-8, 2.4, 4.4); scene.add(gold);

  // --- Izgara (teknik resim hissi) ---
  const izgara = new THREE.GridHelper(46, 46, 0x3d54a8, 0x1b2a5e);
  izgara.rotation.x = Math.PI / 2;
  izgara.position.z = -3.4;
  izgara.material.transparent = true;
  izgara.material.opacity = 0;
  izgara.material.depthWrite = false;
  scene.add(izgara);

  // --- Logo grubu: SVG koordinatlarını merkeze al + y'yi çevir ---
  const fit = new THREE.Group();
  fit.scale.set(S, -S, S);
  fit.position.set(-CX * S, CY * S, 0);
  const logo = new THREE.Group();
  logo.add(fit);
  scene.add(logo);

  // --- Parçaları SVG'den üret ---
  const loader = new SVGLoader();
  const svgKaynak = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + VIEW_W + ' ' + VIEW_H + '">' +
    PATHS.map(p => '<path fill="' + p.f + '" d="' + p.d + '"/>').join('') + '</svg>';
  const svgData = loader.parse(svgKaynak);

  const parcalar = [];
  svgData.paths.forEach((yol, idx) => {
    const sekiller = yol.toShapes(true);
    if (!sekiller.length) return;
    const geo = new THREE.ExtrudeGeometry(sekiller, {
      depth: 20, curveSegments: 10,
      bevelEnabled: true, bevelThickness: 2.2, bevelSize: 2.0, bevelSegments: 2
    });
    geo.computeBoundingBox();
    const b = geo.boundingBox;
    const cx = (b.min.x + b.max.x) / 2, cy = (b.min.y + b.max.y) / 2;
    geo.translate(-cx, -cy, 0);

    const kirmizi = (PATHS[idx] && PATHS[idx].f.toUpperCase() === '#B50D09');
    const mat = new THREE.MeshStandardMaterial({
      color: kirmizi ? 0xd8221a : 0x473ac0,
      emissive: kirmizi ? 0x8f0a07 : 0x2f2483,
      emissiveIntensity: kirmizi ? 0.6 : 0.5,
      metalness: kirmizi ? 0.12 : 0.08,
      roughness: kirmizi ? 0.34 : 0.38,
      transparent: true,
      opacity: 0
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(cx, cy, 0);
    mesh.visible = false;

    // Tel kafes (inşa çizgileri)
    const cizgiler = new THREE.LineSegments(
      new THREE.EdgesGeometry(geo, 28),
      new THREE.LineBasicMaterial({ color: 0xf2b981, transparent: true, opacity: 0, depthWrite: false })
    );
    mesh.add(cizgiler);

    fit.add(mesh);
    parcalar.push({ mesh, cizgiler, mat, cx, yon: idx % 2 ? 1 : -1 });
  });

  // Soldan sağa sırala (O, N, şevronlar, H, A, S)
  parcalar.sort((a, b) => a.cx - b.cx);

  const yumusak = (x) => 1 - Math.pow(1 - x, 3);
  const geri = (x) => { const c1 = 1.25, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const kis = (x) => Math.min(1, Math.max(0, x));

  // --- Zaman çizelgesi ---
  function kare(t, durgun) {
    const n = parcalar.length;
    for (let i = 0; i < n; i++) {
      const p = parcalar[i];
      if (durgun) {
        p.mesh.visible = true; p.mat.opacity = 1;
        p.mesh.position.z = 0; p.mesh.scale.setScalar(1);
        p.mesh.rotation.set(0, 0, 0);
        p.cizgiler.material.opacity = 0.16;
        continue;
      }
      const bt = t - (BUILD_START + i * STAGGER);
      let op = 0, z = 0, sc = 1, ry = 0, rx = 0, cizgi = 0;
      if (bt > 0) {
        const u = kis(bt / BUILD_DUR), e = yumusak(u);
        op = kis(u * 1.7);
        z = -2.4 * (1 - e);
        ry = 1.15 * p.yon * (1 - e);
        rx = 0.38 * p.yon * (1 - e);
        sc = 0.55 + 0.45 * geri(u);
        cizgi = 0.85 * Math.pow(1 - u, 1.5);
      }
      const dt = t - (HOLD_END + i * DISSOLVE_STAGGER);
      if (dt > 0) {
        const q = kis(dt / DISSOLVE_DUR), q2 = q * q;
        op *= (1 - q2);
        z += 2.6 * q2;
        ry += 0.85 * p.yon * q2;
        sc *= 1 - 0.3 * q2;
        cizgi = Math.max(cizgi, 0.5 * q);
      }
      p.mesh.visible = op > 0.002;
      p.mat.opacity = op;
      p.mesh.position.z = z;
      p.mesh.rotation.set(rx, ry, 0);
      p.mesh.scale.setScalar(sc);
      p.cizgiler.material.opacity = cizgi;
    }

    // Izgara zarfı
    const gIn = kis(t / 0.9), gOut = kis((t - (HOLD_END - 0.4)) / 1.5);
    izgara.material.opacity = 0.15 * gIn * (1 - gOut);

    // Altın ışık süpürmesi (sergileme sırasında)
    const hold = kis((t - 4.6) / 0.8) * (1 - kis((t - (HOLD_END - 0.3)) / 0.8));
    gold.intensity = 2.6 * hold;
    gold.position.x = -7 + 14 * ((((t - 4.6) / 4.4) % 1) + 1) % 1;

    // Yumuşak süzülme + salınım
    const sallan = kis((t - 3.8) / 1.0);
    logo.rotation.y = Math.sin(t * 0.55) * 0.14 * sallan;
    logo.rotation.x = Math.sin(t * 0.4) * 0.035 * sallan;
    logo.position.y = Math.sin(t * 0.9) * 0.045 * sallan;
    // Şevronların kırmızı parıltısı
    const nabiz = 0.6 + 0.28 * Math.sin(t * 2.2) * hold;
    for (const p of parcalar) if (p.mat.emissive.r > 0.3) p.mat.emissiveIntensity = nabiz;
  }

  // --- Boyutlandırma ---
  let genislik = 1, yukseklik = 1;
  function boyutla() {
    genislik = stage.clientWidth || 1;
    yukseklik = stage.clientHeight || 1;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, genislik < 700 ? 1.6 : 2));
    renderer.setSize(genislik, yukseklik, false);
    camera.aspect = genislik / yukseklik;
    camera.updateProjectionMatrix();
  }
  boyutla();
  if (window.ResizeObserver) new ResizeObserver(boyutla).observe(stage);
  else window.addEventListener('resize', boyutla);

  // --- İşaretçi paralaksı ---
  let fx = 0, fy = 0, hx = 0, hy = 0;
  stage.addEventListener('pointermove', (ev) => {
    const r = stage.getBoundingClientRect();
    hx = ((ev.clientX - r.left) / r.width) * 2 - 1;
    hy = ((ev.clientY - r.top) / r.height) * 2 - 1;
  });
  stage.addEventListener('pointerleave', () => { hx = 0; hy = 0; });

  const azHareket = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  camera.lookAt(0, 0, 0);

  if (azHareket) {
    kare(5.0, true);
    renderer.render(scene, camera);
    window.addEventListener('resize', () => { boyutla(); renderer.render(scene, camera); });
    return;
  }

  // --- Görünürlük ---
  let gorunur = true, sekmeOn = !document.hidden;
  if (window.IntersectionObserver) {
    new IntersectionObserver((girisler) => {
      gorunur = girisler[0].isIntersecting;
    }, { threshold: 0.05 }).observe(stage);
  }
  document.addEventListener('visibilitychange', () => { sekmeOn = !document.hidden; });

  const saat = new THREE.Clock();
  let zaman = 0;

  function dongu() {
    requestAnimationFrame(dongu);
    const dt = Math.min(saat.getDelta(), 0.05);
    if (!gorunur || !sekmeOn) return;
    zaman = (zaman + dt) % LOOP;

    fx += (hx - fx) * 0.06;
    fy += (hy - fy) * 0.06;
    camera.position.x = fx * 0.9;
    camera.position.y = 0.35 - fy * 0.55;
    camera.lookAt(0, 0, 0);

    kare(zaman, false);
    renderer.render(scene, camera);
  }
  kare(0, false);
  dongu();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', baslat);
else baslat();
