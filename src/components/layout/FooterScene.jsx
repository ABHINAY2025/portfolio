import React from 'react';
import landscape from '../../../assets/footer/landscape-2400.webp';
import landscapeSmall from '../../../assets/footer/landscape-1400.webp';
import truckSheet from '../../../assets/footer/truck.webp';
import truck from '../../data/footer-truck.json';

/* Blender-rendered dunes with a truck driving through them. The landscape is a
   still with a transparent sky; the truck is a sprite sequence rendered with the
   same camera, so it lines up with the road and goes behind the hills.
   Re-render with scripts/blender/footer_scene.py + scripts/pack_footer.py. */

const { frames } = truck;
const PAUSE = 1.6; // seconds of empty road between trips
const TRIP = frames.length / truck.fps;
const STILL = Math.round(frames.length * 0.45); // shown when motion is reduced

/* pollen drifting on the breeze: position, size, speed and phase, all in 0..1 */
const MOTES = Array.from({ length: 26 }, (_, i) => {
  const r = (n) => { const s = Math.sin(i * 127.1 + n * 311.7) * 43758.5453; return s - Math.floor(s); };
  return { x: r(1), y: 0.3 + r(2) * 0.7, size: 0.6 + r(3) * 1.3, speed: 0.006 + r(4) * 0.012, phase: r(5) * 6.28 };
});

export default function FooterScene({ className = '', style }) {
  const boxRef = React.useRef(null);
  const canvasRef = React.useRef(null);

  React.useEffect(() => {
    const box = boxRef.current;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
    let sheet = null;
    let ready = false;
    let visible = false;
    let raf = 0;
    let clock = 0; // only advances on screen, so the truck never jumps
    let last = 0;

    const draw = () => {
      const { width: W, height: H } = canvas;
      ctx.clearRect(0, 0, W, H);
      const t = clock % (TRIP + PAUSE);
      const f = reduce.matches ? frames[STILL] : frames[Math.floor(t * truck.fps)];
      if (ready && f) {
        const k = W / truck.w;
        ctx.drawImage(sheet, f[0], f[1], f[2], f[3], f[4] * k, f[5] * k, f[2] * k, f[3] * k);
      }
      if (reduce.matches) return;
      ctx.fillStyle = '#fff1e4';
      const unit = W / 1400;
      for (const m of MOTES) {
        const x = ((m.x + clock * m.speed) % 1.04) - 0.02;
        const y = m.y + Math.sin(clock * 0.6 + m.phase) * 0.018;
        ctx.globalAlpha = 0.35 + 0.35 * Math.sin(clock * 0.9 + m.phase * 2);
        ctx.beginPath();
        ctx.arc(x * W, y * H, m.size * unit, 0, 6.2832);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    };

    const tick = (now) => {
      clock += Math.min(0.1, (now - last) / 1000);
      last = now;
      draw();
      raf = requestAnimationFrame(tick);
    };
    const sync = () => {
      cancelAnimationFrame(raf);
      raf = 0;
      if (visible && ready && !reduce.matches) {
        last = performance.now();
        raf = requestAnimationFrame(tick);
      } else draw();
    };

    const load = () => {
      if (sheet) return;
      sheet = new Image();
      sheet.src = truckSheet;
      sheet.decode().then(() => { ready = true; sync(); }, () => {});
    };

    const resize = new ResizeObserver(() => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.min(2400, Math.round(box.clientWidth * dpr));
      canvas.height = Math.round(canvas.width * (truck.h / truck.w));
      draw();
    });
    resize.observe(box);

    // fetch the sprites a little early; animate only while actually on screen
    const near = new IntersectionObserver(([e]) => { if (e.isIntersecting) { load(); near.disconnect(); } }, { rootMargin: '900px' });
    const seen = new IntersectionObserver(([e]) => { visible = e.isIntersecting; sync(); });
    near.observe(box);
    seen.observe(box);
    reduce.addEventListener('change', sync);

    return () => {
      ready = false;
      visible = false;
      cancelAnimationFrame(raf);
      resize.disconnect();
      near.disconnect();
      seen.disconnect();
      reduce.removeEventListener('change', sync);
    };
  }, []);

  return (
    <div ref={boxRef} aria-hidden="true" className={`pointer-events-none select-none ${className}`} style={{ aspectRatio: '12 / 5', ...style }}>
      <img
        src={landscape}
        srcSet={`${landscapeSmall} 1400w, ${landscape} 2400w`}
        sizes="max(100vw, 900px, 120vh)"
        alt=""
        loading="lazy"
        decoding="async"
        draggable="false"
        className="absolute inset-0 h-full w-full max-w-none"
      />
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" />
    </div>
  );
}
