#!/usr/bin/env python3
"""Regenerate still-thinking catalogues; migrate legacy articles without rewriting them."""
from argparse import ArgumentParser
from html import escape, unescape
from pathlib import Path
import re

BASE_STYLE = """
.site-nav{display:flex;gap:10px 18px;flex-wrap:wrap;margin-top:18px}
.site-nav a[aria-current]{color:var(--ink);text-decoration:none;font-weight:700}
.catalog{list-style:none;margin:0;padding:0}
.catalog .entry{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:baseline;gap:3px 12px;padding:12px 14px;background:var(--card);border:1px solid var(--line);border-radius:8px;margin-bottom:8px}
.catalog .entry a{font-weight:650;overflow-wrap:anywhere}
.catalog .time{font-size:12px}
.examples{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:520px){.catalog .entry{grid-template-columns:auto minmax(0,1fr)}.catalog .time{grid-column:2}.examples{grid-template-columns:minmax(0,1fr)}main{padding-inline:14px}}
"""
JS = """
(() => {
  const list = document.querySelector('.catalog');
  if (!list) return;
  const items = Array.from(list.querySelectorAll('.entry'));
  const legacy = () => {
    const link = document.getElementById(location.hash.slice(1))?.querySelector('a');
    if (link) location.replace(link.href);
  };
  if (document.body.dataset.home === 'true') {
    window.addEventListener('hashchange', legacy);
    if (/^#u\\d{3,}$/.test(location.hash)) {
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
"""
ART = re.compile(r'<article\b[^>]*>.*?</article>', re.S)
HEADER = re.compile(r'<header>.*?</header>', re.S)
STYLE = re.compile(r'<style>(.*?)</style>', re.S)
FOOTER = '<footer>still-thinking. · <a href="https://github.com/beet-aizu/still-thinking">GitHub</a></footer>'
DESCRIPTION = ('「未完答」は、Astra がこの試行で掲載の入力上限に対応する完全解を得られなかったという意味です。'
               '上限は探索時の設定です。人類にとって未解決であること、難易度、上限を満たす解法の存在は保証しません。')
TOOLBAR = """
<div class="toolbar" id="problem-tools" hidden>
<label>並び順<select id="problem-sort"><option value="long">所要時間が長い順</option><option value="short">所要時間が短い順</option><option value="published">掲載順（新しい順）</option></select></label>
<label class="search">問題を探す<input id="problem-search" type="search" autocomplete="off" placeholder="タイトル・問題番号"></label>
<span class="muted count" id="problem-count" role="status" aria-live="polite"></span>
</div>
<p id="no-problems" class="muted" hidden>該当する問題はありません。</p>
"""

def write(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding='utf-8')

def unpack(body):
    matches = ART.findall(body)
    if len(matches) != 1:
        raise ValueError("expected exactly one article")
    a = matches[0]
    tag = a[:a.index('>')+1]
    id = re.search(r'\bid="([pu]\d{3,})"', tag).group(1)
    title = re.search(r'<h2 class="problem-title">(.*?)</h2>', a, re.S).group(1)
    time = re.search(r'<span class="time">(.*?)</span>', a, re.S).group(1)
    sec = re.search(r'\bdata-seconds="(\d+)"', tag)
    if id[0]=='u' and sec:
        raise ValueError(f"{id}: unfinished entries cannot carry a solved time")
    return id, a, unescape(re.sub(r'<[^>]*>', '', title)), unescape(re.sub(r'<[^>]*>', '', time)), sec.group(1) if sec else None

def nav(prefix, current=''):
    items = [('完答した問題', prefix, 'solved'), ('Still thinking（未完答）', prefix+'open/', 'open')]
    return '<nav class="site-nav" aria-label="問題の区分">' + ''.join(
        '<a href="'+url+'"'+(' aria-current="page"' if current==kind else '')+'>'+label+'</a>'
        for label,url,kind in items) + '</nav>'

def page(title, html, prefix='./', js=False, home=False):
    script = f'<script defer src="{prefix}assets/site.js"></script>' if js else ''
    marker = ' data-home="true"' if home else ''
    return (f'<!doctype html>\n<html lang="ja"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title>'
            f'<link rel="stylesheet" href="{prefix}assets/site.css">{script}</head><body{marker}>'
            f'<main>{html}{FOOTER}</main></body></html>\n')

def install(root, body):
    id, a, title, _, _ = unpack(body)
    prefix = '../../'
    base = 'problems' if id.startswith('p') else 'open'
    caution = f'<p class="muted">{DESCRIPTION}</p>' if base=='open' else ''
    html = page(title+' | still-thinking', nav(prefix)+caution+a, prefix)
    write(root/base/id/'index.html', html)

def catalog(root, base):
    kind = 'p' if base=='problems' else 'u'
    records = []
    for path in (root/base).glob(kind+'*/index.html'):
        entry = unpack(path.read_text(encoding='utf-8'))
        if path.parent.name != entry[0]:
            raise ValueError(f'file name and article ID disagree: {path}')
        records.append(entry)
    if len({entry[0] for entry in records})!=len(records):
        raise ValueError('duplicate IDs')
    rows = []
    for id, _, title, time, sec in sorted(records, key=lambda x:int(x[0][1:]), reverse=True):
        stamp = f' data-seconds="{sec}"' if sec is not None else ''
        target = f'{base}/{id}/' if kind=='p' else f'{id}/'
        rows.append(f'<li class="entry" id="{id}"{stamp}><span class="number">#{id[1:] if kind=="p" else id}</span>'
                    f'<a href="{target}">{escape(title)}</a><span class="time">{escape(time)}</span></li>')
    return '<ul class="catalog">\n'+'\n'.join(rows)+'\n</ul>', len(rows)

def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('--legacy', type=Path, help='existing monolithic index.html (initial migration only)')
    ap.add_argument('--add', type=Path, action='append', default=[], help='one proposed article fragment; repeat for multiple')
    args=ap.parse_args()
    root=args.root
    if args.legacy:
        old=args.legacy.read_text(encoding='utf-8')
        original=ART.findall(old)
        if not original or len({unpack(a)[0] for a in original}) != len(original):
            raise ValueError('legacy article count or IDs invalid')
        write(root/'assets/site.css', STYLE.search(old).group(1).strip()+'\n'+BASE_STYLE)
        write(root/'assets/site.js', JS.lstrip())
        introduction = HEADER.search(old).group(0).removesuffix('</header>')
        introduction = introduction.replace('<p>AIに問題を作らせて、別のAIに解かせる。考え込んだものだけ残す。</p>',
            '<p>AIに問題を作らせて、別のAIに解かせる。</p>')
        write(root/'assets/introduction.html', introduction)
        for a in original:
            install(root,a)
            id=unpack(a)[0]
            assert unpack((root/'problems'/id/'index.html').read_text(encoding='utf-8'))[1]==a
    for p in args.add:
        body=p.read_text(encoding='utf-8')
        id,a,*_=unpack(body)
        if id.startswith('p') and (a.count('<details class="core-insight">')!=1 or a.index('<details class="core-insight">')>a.index('<summary>解説（ネタバレ）</summary>')):
            raise ValueError(f"{id}: add one core-insight disclosure before the editorial")
        install(root,body)
    solved, n = catalog(root,'problems')
    unfinished, m = catalog(root,'open')
    intro = (root/'assets/introduction.html').read_text(encoding='utf-8')
    write(root/'index.html',page('still-thinking',intro+nav('./','solved')+'</header>'
                                 +'<h2>完答した問題</h2>'+TOOLBAR+solved,
                                 js=True, home=True))
    empty = '<p class="muted">未完答の掲載問題はまだありません。</p>' if not m else ''
    write(root/'open/index.html',page('Still thinking（未完答） | still-thinking',
        '<header><h1>Still thinking</h1><p>'+DESCRIPTION+'</p>'+nav('../','open')
        +'</header><h2>未完答の問題</h2>'+empty+unfinished,'../',js=True))
    print(f'{n} solved problems, {m} unfinished problems')

if __name__=='__main__':
    main()
