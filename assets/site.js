(() => {
  const list = document.querySelector('.catalog');
  if (!list) return;
  const items = Array.from(list.querySelectorAll('.entry'));
  const legacy = () => {
    const link = document.getElementById(location.hash.slice(1))?.querySelector('a');
    if (link) location.replace(link.href);
    else if (document.body.dataset.home === 'true' && /^#p\d{3,}$/.test(location.hash)) {
      location.replace(new URL('problems/' + location.hash.slice(1) + '/', location.href));
    }
  };
  if (document.body.dataset.home === 'true') {
    window.addEventListener('hashchange', legacy);
    if (/^#u\d{3,}$/.test(location.hash)) {
      location.replace(new URL('open/' + location.hash, location.href));
      return;
    }
  }
  legacy();
  const form = document.getElementById('problem-tools');
  if (!form) return;
  const sort = document.getElementById('problem-sort');
  const search = document.getElementById('problem-search');
  const count = document.getElementById('problem-count');
  const empty = document.getElementById('no-problems');
  const normalize = s => s.normalize('NFKC').toLocaleLowerCase().trim();
  const id = p => Number(p.id.slice(1));
  const seconds = p => p.dataset.seconds ? Number(p.dataset.seconds) : null;
  const render = () => {
    const query = normalize(search.value);
    const order = sort.value;
    let visible = 0;
    items.sort((a,b) => {
      if (order === 'published') return id(b) - id(a);
      const x=seconds(a), y=seconds(b);
      if (x===null || y===null) return x===null && y===null ? id(b)-id(a) : x===null ? 1 : -1;
      return (order==='short' ? x-y : y-x) || id(b)-id(a);
    });
    for (const p of items) {
      const title = p.querySelector('a').textContent;
      p.hidden = !normalize(title + ' #' + p.id.slice(1) + ' ' + id(p)).includes(query);
      if (!p.hidden) visible++;
      list.append(p);
    }
    count.textContent = visible + ' / ' + items.length + ' 問';
    empty.hidden = visible !== 0;
  };
  const key = 'still-thinking-sort';
  try {
    const saved = localStorage.getItem(key);
    if (['long','short','published'].includes(saved)) sort.value = saved;
  } catch {}
  sort.addEventListener('change', () => { try { localStorage.setItem(key, sort.value); } catch {} render(); });
  search.addEventListener('input', render);
  form.hidden = false;
  render();
})();
