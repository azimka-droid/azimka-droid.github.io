// Opens a photo on top of the page. The address gets #photo-<name>, so the
// browser's Back button closes the photo and a reload keeps it open.
// Previous and Next, or the left and right arrow keys, move between the photos on the page.
(() => {
  const links = [...document.querySelectorAll('.photo-grid a')];
  if (!links.length || !window.HTMLDialogElement) return;   // old browsers just follow the link to the photo

  document.body.insertAdjacentHTML('beforeend',
    '<dialog class="viewer" aria-label="Photo"><div class="viewer-bar">' +
    '<button type="button" autofocus>&larr; Back to photos</button><a href="index.html">Main page</a></div>' +
    '<img alt=""><div class="viewer-foot"><button type="button">&larr; Previous</button>' +
    '<p aria-live="polite"></p><button type="button">Next &rarr;</button></div></dialog>');
  const viewer = document.querySelector('.viewer');
  const image = viewer.querySelector('img');
  const caption = viewer.querySelector('p');
  const [previous, next] = viewer.querySelectorAll('.viewer-foot button');
  const hashOf = link => '#photo-' + link.getAttribute('href').split('/').pop().replace(/\.jpg$/, '');
  const current = () => links.find(link => hashOf(link) === location.hash);
  let shown = false;   // true from opening a photo until the first sign of closing it

  function sync() {
    const link = current();
    shown = Boolean(link);
    if (!link) {
      if (viewer.open) viewer.close();
      image.removeAttribute('src');
      return;
    }
    image.src = link.href;
    image.alt = link.querySelector('img').alt;
    const place = links.indexOf(link);
    const words = link.parentElement.querySelector('.caption')?.textContent;
    caption.textContent = (words ? words + ' · ' : '') + `${place + 1} of ${links.length}`;
    previous.setAttribute('aria-disabled', place === 0);
    next.setAttribute('aria-disabled', place === links.length - 1);
    viewer.querySelector('.viewer-foot').classList.toggle('alone', links.length === 1);
    if (!viewer.open) viewer.showModal();
  }

  // Replaces the address instead of adding to it, so Back still closes the photo in one step.
  function step(by) {
    const link = links[links.indexOf(current()) + by];
    if (!link || !viewer.open) return;
    history.replaceState(history.state, '', hashOf(link));
    sync();
  }
  previous.addEventListener('click', () => step(-1));
  next.addEventListener('click', () => step(1));
  viewer.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (event.key === 'ArrowLeft') step(-1);
    if (event.key === 'ArrowRight') step(1);
  });

  for (const link of links) {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      history.pushState({ photo: true }, '', hashOf(link));
      sync();
    });
  }
  viewer.querySelector('button').addEventListener('click', () => viewer.close());
  viewer.addEventListener('click', event => { if (event.target === viewer) viewer.close(); });
  // Close events arrive late and can pile up, so only the first one may step back.
  viewer.addEventListener('close', () => {
    if (!shown || viewer.open) return;
    shown = false;
    if (history.state?.photo) {
      history.back();
    } else {
      history.replaceState(null, '', location.pathname + location.search);
      sync();
    }
  });
  addEventListener('popstate', sync);
  sync();
})();
