/* ==========================================================================
   Homepage interaction layer.
   Ported from the approved light build. No auto-rotation, no unsolicited
   model or video downloads: both the 3D viewer and the film clips load only
   after an explicit visitor action.
   ========================================================================== */

const MODEL_PATH = '/models/';
const POSTER_PATH = '/products/';
/* Kept as a runtime URL so the bundler leaves the vendor bundle alone. */
const VIEWER_MODULE_URL = '/vendor/model-viewer-4.1.0.min.js';

type Product = { name: string; file: string; text: string; poster: string; link: string };

const PRODUCTS: Record<string, Product> = {
  dvr: { name: 'In-car DVR', file: 'in-car-dvr', text: 'Multi-channel HD recording on solid-state storage with automatic Wi-Fi offload back to the station.', poster: 'in-car-dvr-hero.webp', link: '/products/arsenal-in-car' },
  body: { name: 'Arsenal MK2', file: 'body-camera', text: 'Full-shift 1080p body camera with hot-swappable battery power and weather-sealed housing.', poster: 'body-camera-hero.webp', link: '/products/arsenal-mk2-body-camera' },
  front: { name: 'Front camera', file: 'front-camera', text: 'Low-profile forward windshield camera engineered for crisp daytime and night patrol capture.', poster: 'front-camera-hero.webp', link: '/products/arsenal-in-car' },
  rear: { name: 'Rear IR camera', file: 'rear-camera-ir', text: 'Wide-angle infrared backseat camera that captures clear cabin footage in zero ambient light.', poster: 'rear-camera-ir-hero.webp', link: '/products/arsenal-in-car' },
  mirror: { name: 'Mirror monitor', file: 'mirror-monitor', text: 'Integrated rearview mirror display for live camera status and quick playback without cluttering the dash.', poster: 'mirror-monitor-hero.webp', link: '/products/arsenal-in-car' },
  charger: { name: 'Body-camera charger', file: 'body-camera-charger', text: 'Drop-in shift dock that recharges the MK2 and preps it for the next watch without fuss.', poster: 'body-camera-charger-hero.webp', link: '/products/arsenal-mk2-body-camera' },
};

(() => {
  'use strict';

  const poster = document.querySelector<HTMLImageElement>('#product-poster');
  const host = document.querySelector<HTMLElement>('#viewer-host');
  const launch = document.querySelector<HTMLButtonElement>('#enable-3d');
  const reset = document.querySelector<HTMLButtonElement>('#reset-view');
  const close = document.querySelector<HTMLButtonElement>('#close-3d');
  const status = document.querySelector<HTMLElement>('#viewer-status');
  const title = document.querySelector<HTMLElement>('#selected-title');
  const description = document.querySelector<HTMLElement>('#selected-description');
  const link = document.querySelector<HTMLAnchorElement>('#selected-link');
  const picker = document.querySelector<HTMLElement>('.product-picker');
  const choices = Array.from(document.querySelectorAll<HTMLButtonElement>('[data-product]'));

  if (!poster || !host || !launch || !reset || !close || !status || !picker) return;

  let selected = 'dvr';
  let viewer: HTMLElement | null = null;
  let viewerModule: Promise<unknown> | null = null;
  let request = 0;
  let timeout: number | undefined;

  launch.hidden = false;
  picker.hidden = false;

  function showImage({ focus = false } = {}) {
    request += 1;
    window.clearTimeout(timeout);
    if (viewer) { viewer.removeAttribute('src'); viewer.remove(); viewer = null; }
    host!.hidden = true;
    poster!.hidden = false;
    launch!.hidden = false;
    launch!.disabled = false;
    reset!.hidden = true;
    close!.hidden = true;
    status!.textContent = '';
    if (focus) launch!.focus({ preventScroll: true });
  }

  function fail(message: string) {
    showImage();
    status!.textContent = message;
  }

  async function showModel() {
    const token = ++request;
    window.clearTimeout(timeout);
    launch!.disabled = true;
    status!.textContent = 'Loading 3D view…';
    reset!.hidden = true;
    close!.hidden = false;

    timeout = window.setTimeout(() => {
      if (token === request) fail('3D is taking too long. The product image is still available. Try again.');
    }, 25000);

    try {
      if (!viewerModule) {
        viewerModule = import(/* @vite-ignore */ VIEWER_MODULE_URL).catch((error) => {
          viewerModule = null;
          throw error;
        });
      }
      await viewerModule;
      await customElements.whenDefined('model-viewer');
      if (token !== request) return;

      const product = PRODUCTS[selected];
      if (viewer) { viewer.removeAttribute('src'); viewer.remove(); }

      viewer = document.createElement('model-viewer');
      viewer.setAttribute('alt', `Interactive visualization of ${product.name}. Drag or use arrow keys to rotate.`);
      viewer.setAttribute('camera-controls', '');
      viewer.setAttribute('touch-action', 'pan-y');
      viewer.setAttribute('interaction-prompt', 'none');
      viewer.setAttribute('shadow-intensity', '0.6');
      viewer.setAttribute('exposure', '1');
      viewer.setAttribute('src', `${MODEL_PATH}${product.file}.glb`);

      viewer.addEventListener('load', () => {
        if (token !== request) return;
        window.clearTimeout(timeout);
        host!.hidden = false;
        poster!.hidden = true;
        launch!.disabled = false;
        reset!.hidden = false;
        status!.textContent = `${product.name}. Drag to rotate.`;
      });
      viewer.addEventListener('error', () => {
        if (token === request) fail('The 3D model did not load. The product image is still available.');
      });

      host!.appendChild(viewer);
    } catch {
      if (token === request) fail('The 3D model did not load. The product image is still available.');
    }
  }

  function select(key: string, { focus = false } = {}) {
    if (!PRODUCTS[key]) return;
    selected = key;
    showImage();
    const product = PRODUCTS[key];
    poster!.src = `${POSTER_PATH}${product.poster}`;
    poster!.alt = `Studio visualization of the ${product.name}`;
    if (title) title.textContent = product.name;
    if (description) description.textContent = product.text;
    if (link) link.href = product.link;
    choices.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.product === key));
      if (focus && button.dataset.product === key) button.focus({ preventScroll: true });
    });
  }

  choices.forEach((button) => {
    button.addEventListener('click', () => select(button.dataset.product!));
  });

  launch.addEventListener('click', showModel);
  reset.addEventListener('click', showModel);
  close.addEventListener('click', () => showImage({ focus: true }));

  // Esc returns from 3D to the image instead of leaving the viewer stuck.
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && viewer && !document.querySelector('dialog[open]')) {
      showImage({ focus: true });
    }
  });

  // Arrow keys step through hardware when the picker has focus.
  picker.addEventListener('keydown', (event) => {
    if (!['ArrowRight', 'ArrowLeft'].includes(event.key)) return;
    const keys = Object.keys(PRODUCTS);
    const index = keys.indexOf(selected);
    const next = event.key === 'ArrowRight'
      ? keys[(index + 1) % keys.length]
      : keys[(index - 1 + keys.length) % keys.length];
    event.preventDefault();
    select(next, { focus: true });
  });

  /* ----------------------------------------------------------------- film */
  const dialog = document.querySelector<HTMLDialogElement>('#field-film');
  const video = document.querySelector<HTMLVideoElement>('#field-video');
  const trigger = document.querySelector<HTMLElement>('.film-trigger');
  const closeFilm = document.querySelector<HTMLButtonElement>('#close-film');
  const filmPicker = document.querySelector<HTMLElement>('.film-picker');
  const FILMS: Record<string, string> = { dvr: '/vid/dvr.mp4', mk2: '/vid/mk2.mp4', server: '/vid/server.mp4' };

  if (dialog && video && trigger && typeof dialog.showModal === 'function') {
    trigger.hidden = false;

    trigger.addEventListener('click', () => {
      dialog.showModal();
      video.src = FILMS.dvr;
    });

    filmPicker?.addEventListener('click', (event) => {
      const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-film]');
      if (!button) return;
      const key = button.dataset.film!;
      video.src = FILMS[key];
      filmPicker.querySelectorAll('button').forEach((b) => {
        b.setAttribute('aria-pressed', String(b === button));
      });
    });

    const shut = () => {
      video.pause();
      video.removeAttribute('src');
      video.load();
      dialog.close();
    };

    closeFilm?.addEventListener('click', shut);
    dialog.addEventListener('close', () => {
      video.pause();
      video.removeAttribute('src');
      video.load();
    });
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) shut();
    });
  }
})();
