"""The light/dark switch: the moon slides over the sun, and the page darkens under star trails.
Back to light, daylight spreads from the sun while the moon leaves it: every spot goes slowly from black to full brightness,
the near ones first.

Streamlit has no Python call to change the theme of one browser. Its own (hidden) menu can, without a reload, so the agent stays
signed in. This switch presses that menu. If a new Streamlit version changes the menu, the switch does nothing and the page still works.
People who ask their computer for less motion get the new colours at once, without the animation.
"""
import streamlit as st

HTML = '<button type="button" role="switch" aria-checked="false"><span class="sun"></span><span class="moon"></span></button>'

CSS = """
button{position:relative;display:block;width:76px;height:44px;padding:0;border:0;background:none;cursor:pointer;user-select:none;-webkit-tap-highlight-color:transparent;}
button::before{content:"";position:absolute;inset:4px 0;border-radius:18px;background:#E4E3E0;transition:background .5s,box-shadow .5s;
  box-shadow:inset 0 2px 5px rgba(0,0,0,.28),inset 0 -1px 2px rgba(255,255,255,.9),0 0 0 1px #85837E;}
button:focus-visible{outline:3px solid #14A095;outline-offset:2px;border-radius:22px;}
span{position:absolute;top:8px;width:28px;height:28px;border-radius:50%;}
.sun{right:4px;background:radial-gradient(circle,#FFFBE0 30%,#FFE873 75%,#FFD83D);box-shadow:0 0 10px 3px rgba(255,214,61,.65);transition:box-shadow .5s;}
.moon{left:4px;transition:transform 1.5s linear,filter 1.5s linear,box-shadow .5s;box-shadow:0 1px 3px rgba(0,0,0,.45);
  background:radial-gradient(circle at 30% 34%,#7F838B 0 11%,transparent 13%),radial-gradient(circle at 62% 24%,#8B8F97 0 8%,transparent 10%),
  radial-gradient(circle at 56% 66%,#7A7E87 0 15%,transparent 17%),radial-gradient(circle at 24% 70%,#90949B 0 7%,transparent 9%),
  linear-gradient(100deg,#8F939B,#D9DADD);}
[aria-checked=true]::before{background:#08090D;box-shadow:inset 0 2px 5px #000,0 0 0 1px #6B7080;}
[aria-checked=true] .moon{transition:transform .5s cubic-bezier(.5,0,.3,1),filter .5s,box-shadow .5s;transform:translateX(40px);filter:brightness(.3);box-shadow:none;}
[aria-checked=true] .sun{box-shadow:0 0 0 2px #FFF6E5,0 0 12px 4px rgba(255,236,205,.6);}
@media (prefers-reduced-motion:reduce){button::before,span{transition:none !important;}}
"""

JS = """
const KEY = 'shopnova-theme';
// The progress of the daylight must be a declared number, or the browser cannot animate it.
try { CSS.registerProperty({name: '--nova-p', syntax: '<number>', inherits: false, initialValue: '0'}); } catch (e) { /* already declared */ }
const app = () => document.querySelector('[data-testid="stApp"]');
const isDark = () => {
  const c = (getComputedStyle(app()).backgroundColor.match(/[\\d.]+/g) || [255, 255, 255]).map(Number);
  return c[0] * .299 + c[1] * .587 + c[2] * .114 < 128;
};
const wait = ms => new Promise(r => setTimeout(r, ms));
const find = async id => {
  for (let i = 0; i < 300; i++) {
    const el = document.querySelector(`[data-testid="${id}"]`);
    if (el) return el;
    await wait(5);
  }
  throw new Error(`${id} not found`);
};
async function setTheme(dark) {
  if (isDark() === dark) return;
  (await find('stMainMenuButton')).click();
  (await find(`stMainMenuItem-theme-${dark ? 'Dark' : 'Light'}`)).click();
  for (let i = 0; i < 200 && isDark() !== dark; i++) await wait(5);
  const menu = document.querySelector('[data-testid="stMainMenuButton"][aria-expanded="true"]');
  if (menu) menu.click();
}

const LENGTH = 2400, SWAP = 800;              // milliseconds; the page is fully covered when the colours change
const ease = x => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
const mix = (stops, x) => {
  const i = Math.min(stops.length - 2, Math.floor(x * (stops.length - 1))), f = x * (stops.length - 1) - i;
  return stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * f)).join(',');
};
function eclipse(box) {
  const canvas = document.createElement('canvas'), g = canvas.getContext('2d');
  const W = innerWidth, H = innerHeight, scale = Math.min(devicePixelRatio || 1, 2);
  canvas.width = W * scale; canvas.height = H * scale;
  canvas.setAttribute('aria-hidden', 'true'); canvas.dataset.eclipse = '';
  canvas.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:9999999';
  document.body.append(canvas);
  g.scale(scale, scale); g.lineCap = 'round';
  const x = box.right - 18, y = box.top + box.height / 2, reach = Math.hypot(Math.max(x, W - x), Math.max(y, H - y));
  const stars = Array.from({length: Math.min(1400, Math.round(W * H / 800))}, () => ({
    r: 50 + reach * Math.sqrt(Math.random()), a: Math.random() * 6.283, v: .7 + Math.random() * .8, w: .6 + Math.random() * 1.3, l: Math.random()}));
  const sky = [[150, 156, 188], [40, 42, 62], [8, 9, 13], [14, 16, 21], [14, 16, 21]];
  const ink = [[255, 150, 120], [255, 110, 110], [190, 140, 255], [225, 225, 255]];
  const start = performance.now();
  const draw = now => {
    if (!canvas.isConnected) return;
    const p = Math.min(1, Math.max(0, (now - start) / LENGTH));      // the first frame can carry a time before the click
    const cover = ease(p / .28) * (1 - ease((p - .5) / .5));
    g.clearRect(0, 0, W, H);
    g.globalAlpha = cover; g.fillStyle = `rgb(${mix(sky, p)})`; g.fillRect(0, 0, W, H);
    const turn = 1.5 * (1 - (1 - p) ** 2.4), tail = .02 + .2 * (1 - p) ** 1.5;
    g.strokeStyle = `rgb(${mix(ink, p)})`;
    const shown = ease((p - .1) / .2) * (1 - ease((p - .6) / .4));
    for (const s of stars) {
      const a = s.a + turn * s.v, d = tail * s.v * Math.min(1, 260 / s.r);
      g.globalAlpha = shown * (.35 + .65 * s.l); g.lineWidth = s.w;
      g.beginPath(); g.arc(x, y, s.r, a - d, a + d); g.stroke();
    }
    const near = ease((p - .12) / .2) * (1 - ease((p - .55) / .4)), r = 14 + 34 * near;       // the black disc and its ring of light
    g.globalAlpha = near;
    const glow = g.createRadialGradient(x, y, r, x, y, r * 2.6);
    glow.addColorStop(0, 'rgba(255,244,228,.75)'); glow.addColorStop(1, 'rgba(255,220,180,0)');
    g.fillStyle = glow; g.beginPath(); g.arc(x, y, r * 2.6, 0, 7); g.fill();
    g.fillStyle = '#050609'; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
    g.strokeStyle = '#FFF8EC'; g.lineWidth = 2; g.stroke();
    if (p < 1) requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
  setTimeout(() => canvas.remove(), LENGTH + 60);      // a timer, so a hidden tab cannot leave the page covered
}

export default function ({parentElement, data}) {
  const button = parentElement.querySelector('button');
  const show = dark => {
    button.setAttribute('aria-checked', dark);
    document.documentElement.classList.toggle('nova-dark', dark);
  };
  button.setAttribute('aria-label', data.label);
  button.title = data.label;
  if (!window.novaThemeBusy) {
    show(isDark());
    // Streamlit remembers the theme for each page address; this keeps one choice for all pages.
    const kept = localStorage.getItem(KEY);
    if (kept && (kept === 'dark') !== isDark()) {
      window.novaThemeBusy = true;
      setTheme(kept === 'dark').catch(e => console.warn('Theme:', e.message)).finally(() => { window.novaThemeBusy = false; show(isDark()); });
    }
  }
  button.onclick = async () => {
    if (window.novaThemeBusy) return;
    window.novaThemeBusy = true;
    document.documentElement.classList.add('nova-busy');         // quick clicks must not select the text
    const dark = !isDark(), calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    try {
      if (calm) {
        await setTheme(dark);
      } else if (dark) {
        button.setAttribute('aria-checked', true);
        eclipse(button.getBoundingClientRect());
        await wait(SWAP);
        await setTheme(true);
        await wait(LENGTH - SWAP);
      } else {
        // Daylight spreads from the sun (the styles are in app.py) while the moon slides away.
        const box = button.getBoundingClientRect(), x = box.right - 18, y = box.top + box.height / 2, root = document.documentElement.style;
        root.setProperty('--nova-x', `${x}px`);
        root.setProperty('--nova-y', `${y}px`);
        root.setProperty('--nova-reach', `${Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))}px`);
        if (document.startViewTransition) {
          const light = document.startViewTransition(async () => { await setTheme(false); button.setAttribute('aria-checked', false); });
          await light.updateCallbackDone;
          await light.finished;
        } else {
          await setTheme(false);
        }
      }
      localStorage.setItem(KEY, dark ? 'dark' : 'light');
    } catch (e) {
      console.warn('Theme:', e.message);
    } finally {
      window.novaThemeBusy = false;
      document.documentElement.classList.remove('nova-busy');
      show(isDark());
      button.focus({preventScroll: true});
    }
  };
  const watch = new MutationObserver(() => { if (!window.novaThemeBusy) show(isDark()); else document.documentElement.classList.toggle('nova-dark', isDark()); });
  watch.observe(app(), {attributes: true, attributeFilter: ['class']});
  return () => watch.disconnect();
}
"""

_switch = st.components.v2.component("shopnova_theme_toggle", html=HTML, css=CSS, js=JS)


def theme_toggle(label: str) -> None:
    _switch(data={"label": label}, key="theme_toggle", width=76)
