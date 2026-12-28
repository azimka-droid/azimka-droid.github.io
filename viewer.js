// Opens a photo on top of the page. The address gets #photo-<name>, so the
// browser's Back button closes the photo and a reload keeps it open.
(() => {
  const links = [...document.querySelectorAll('.photo-grid a')];
  if (!links.length || !window.HTMLDialogElement) return;   // old browsers just follow the link to the photo

  document.body.insertAdjacentHTML('beforeend',
    '<dialog class="viewer" aria-label="Photo"><div class="viewer-bar">' +
    '<button type="button" autofocus>&larr; Back to photos</button><a href="index.html">Main page</a></div>' +
    '<img alt=""><p></p></dialog>');
  const viewer = document.querySelector('.viewer');
  const image = viewer.querySelector('img');
  const caption = viewer.querySelector('p');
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
    caption.textContent = link.parentElement.querySelector('.caption')?.textContent ?? '';
    if (!viewer.open) viewer.showModal();
  }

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
