#!/usr/bin/env python3
"""Regenerate still-thinking catalogues; migrate legacy articles without rewriting them."""
from argparse import ArgumentParser
from html import escape, unescape
from pathlib import Path
import re
import json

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
JS = "(() => {\n  const list = document.querySelector('.catalog');\n  if (!list) return;\n  const items = Array.from(list.querySelectorAll('.entry'));\n  const legacy = () => {\n    const link = document.getElementById(location.hash.slice(1))?.querySelector('a');\n    if (link) location.replace(link.href);\n    else if (document.body.dataset.home === 'true' && /^#p\\d{3,}$/.test(location.hash)) {\n      location.replace(new URL('problems/' + location.hash.slice(1) + '/', location.href));\n    }\n  };\n  if (document.body.dataset.home === 'true') {\n    window.addEventListener('hashchange', legacy);\n    if (/^#u\\d{3,}$/.test(location.hash)) {\n      location.replace(new URL('open/' + location.hash, location.href));\n      return;\n    }\n  }\n  legacy();\n  const form = document.getElementById('problem-tools');\n  if (!form) return;\n  const sort = document.getElementById('problem-sort');\n  const search = document.getElementById('problem-search');\n  if (!items.some(p => p.dataset.coreSeconds)) { for (const o of Array.from(sort.options)) if (o.value.startsWith('core-')) o.remove(); }\n  const count = document.getElementById('problem-count');\n  const empty = document.getElementById('no-problems');\n  const normalize = s => s.normalize('NFKC').toLocaleLowerCase().trim();\n  const id = p => Number(p.id.slice(1));\n  const seconds = (p, order) => { const v = order.startsWith('core-') ? p.dataset.coreSeconds : p.dataset.seconds; return v ? Number(v) : null; };\n  const render = () => {\n    const query = normalize(search.value);\n    const order = sort.value;\n    let visible = 0;\n    items.sort((a,b) => {\n      if (order === 'published') return id(b) - id(a);\n      const x=seconds(a, order), y=seconds(b, order);\n      if (x===null || y===null) return x===null && y===null ? id(b)-id(a) : x===null ? 1 : -1;\n      return (order.endsWith('short') ? x-y : y-x) || id(b)-id(a);\n    });\n    for (const p of items) {\n      const title = p.querySelector('a').textContent;\n      p.hidden = !normalize(title + ' #' + p.id.slice(1) + ' ' + id(p)).includes(query);\n      if (!p.hidden) visible++;\n      list.append(p);\n    }\n    count.textContent = visible + ' / ' + items.length + ' 問';\n    empty.hidden = visible !== 0;\n  };\n  const key = 'still-thinking-sort';\n  try {\n    const saved = localStorage.getItem(key);\n    if (Array.from(sort.options).some(o => o.value === saved)) sort.value = saved;\n  } catch {}\n  sort.addEventListener('change', () => { try { localStorage.setItem(key, sort.value); } catch {} render(); });\n  search.addEventListener('input', render);\n  form.hidden = false;\n  render();\n})();\n"

ART = re.compile(r'<article\b[^>]*>.*?</article>', re.S)
HEADER = re.compile(r'<header>.*?</header>', re.S)
STYLE = re.compile(r'<style>(.*?)</style>', re.S)
FOOTER = '<footer>still-thinking. · <a href="https://github.com/beet-aizu/still-thinking">GitHub</a></footer>'
DESCRIPTION = ('「未完答」は、Astra がこの試行で掲載の入力上限に対応する完全解を得られなかったという意味です。'
               '上限は探索時の設定です。人類にとって未解決であること、難易度、上限を満たす解法の存在は保証しません。')
TOOLBAR = """
<div class="toolbar" id="problem-tools" hidden>
<label>並び順<select id="problem-sort"><option value="core-long">核心時間が長い順</option><option value="core-short">核心時間が短い順</option><option value="long">連続完答時間が長い順</option><option value="short">連続完答時間が短い順</option><option value="published">掲載順（新しい順）</option></select></label>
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
    items = [('厳選', prefix, 'selected'), ('短時間の良問', prefix+'quick/', 'quick'), ('全完答', prefix+'all/', 'all'), ('Still thinking（未完答）', prefix+'open/', 'open')]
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

MEASUREMENT_NOTE = re.compile(r'<p class="(?:small(?: timing-retest)?|revision|muted)">.*?</p>', re.S)
MEASUREMENT_SUMMARY = '<summary>計測・改訂・検証の詳細（ネタバレ）</summary>'
SAFE_NOTES = {'<p class="muted">解答時間は掲載サンプル改訂前の問題文での計測です。</p>', '<p class="muted">探索は掲載サンプル改訂前の問題文で実施しました。</p>'}

def disclosure_parts(article):
    """Split into outer-level visible chunks and complete disclosure chunks."""
    depth = pos = begin = 0
    for match in re.finditer(r'<details\b[^>]*>|</details>', article):
        if match.group().startswith('</'):
            depth -= 1
            if depth < 0:
                raise ValueError('unexpected details closing tag')
            if depth == 0:
                yield True, article[begin:match.end()]
                pos = match.end()
        else:
            if depth == 0:
                yield False, article[pos:match.start()]
                begin = match.start()
            depth += 1
    if depth:
        raise ValueError('unclosed spoiler disclosure')
    yield False, article[pos:]

def hide_measurement_notes(article):
    """Keep timings in metadata; move detailed notes anywhere outside a fold."""
    notes = []
    def move(match):
        if match.group() in SAFE_NOTES:
            return match.group()
        notes.append(match.group())
        return ''
    parts = []
    for hidden, chunk in disclosure_parts(article):
        if hidden and chunk.startswith('<details class="measurement-details">'):
            notes.append(re.sub(r'^<details class="measurement-details"><summary>.*?</summary>|</details>$', '', chunk, flags=re.S))
        elif hidden:
            parts.append(chunk)
        else:
            parts.append(MEASUREMENT_NOTE.sub(move,chunk))
    out = ''.join(parts)
    if notes:
        block = '<details class="measurement-details">' + MEASUREMENT_SUMMARY + ''.join(notes) + '</details>'
        out = out.replace('</article>', block + '</article>', 1)
    return out

def check_disclosures(article):
    for hidden, chunk in disclosure_parts(article):
        if not hidden and any(m.group() not in SAFE_NOTES for m in MEASUREMENT_NOTE.finditer(chunk)):
            raise ValueError('visible detailed measurement, revision or validation notes')
    if re.search(r'<details\b[^>]*\bopen(?:\s|=|>)', article):
        raise ValueError('spoiler disclosure is open by default')

def install(root, body):
    id, a, title, _, _ = unpack(body)
    a = hide_measurement_notes(a)
    check_disclosures(a)
    prefix = '../../'
    base = 'problems' if id.startswith('p') else 'open'
    caution = f'<p class="muted">{DESCRIPTION}</p>' if base=='open' else ''
    html = page(title+' | still-thinking', nav(prefix)+caution+a, prefix)
    write(root/base/id/'index.html', html)

def catalog(root, base, tier=None, prefix='./'):
    kind = 'p' if base=='problems' else 'u'
    records = []
    selection_path = root/'assets'/'selection.json'
    selection = json.loads(selection_path.read_text()) if selection_path.exists() else {}
    for path in (root/base).glob(kind+'*/index.html'):
        entry = unpack(path.read_text(encoding='utf-8'))
        if path.parent.name != entry[0]:
            raise ValueError(f'file name and article ID disagree: {path}')
        records.append(entry)
    if len({entry[0] for entry in records})!=len(records):
        raise ValueError('duplicate IDs')
    rows = []
    for id, article, title, time, sec in sorted(records, key=lambda x:int(x[0][1:]), reverse=True):
        stamp = f' data-seconds="{sec}"' if sec is not None else ''
        target = f'{prefix}{base}/{id}/' if kind=='p' else f'{id}/'
        detail = ''
        if kind == 'p':
            tag = article.split('>', 1)[0]
            c = re.search(r'\bdata-core-seconds="([0-9.]+)"', tag)
            meta = selection.get(id, {})
            core = float(c.group(1)) if c else meta.get('core_seconds')
            trials = re.search(r'\bdata-core-trials="(\d+)"', tag)
            scope = ('first' if trials and int(trials.group(1)) == 1 else 'min') if c else meta.get('scope')
            variant = re.search(r'\bdata-variant-of="(p\d{3,})"', tag)
            automatic = 'quick' if core is not None and core < 45 else 'provisional'
            override = meta.get('editorial_tier')
            if override and override not in ('selected','quick','archive','provisional'):
                raise ValueError(f'{id}: invalid editorial_tier')
            # v4 needs explicit editorial judgement; old entries are migrated by audit.
            collection = 'variant' if variant else (override or ('archive' if 'data-protocol="v4"' in tag else automatic))
            if collection == 'selected' and 'data-protocol="v4"' in tag:
                if core is None or core < 45 or not trials or int(trials.group(1)) != 2:
                    raise ValueError(f'{id}: v4 selected entry lacks two eligible core trials')
            if tier and tier != 'all' and tier != collection:
                continue
            if meta.get("measurement_scope") == "prior_constraints":
                stamp = ""
                detail = f'<small class="core-time">旧制約の核心 約{round(core)}秒（現制約は未計測）</small>' if core is not None else '<small class="core-time">現制約の核心未計測</small>'
            elif core is not None:
                stamp += f' data-core-seconds="{core}"'
                label = {'min':'最短核心','first':'初回核心（1試行）'}.get(scope,'第2試行のみの核心')
                detail = f'<small class="core-time">{label} 約{round(core)}秒</small>'
            else:
                detail = '<small class="core-time">核心未計測（難度評価の対象外）</small>'
            if tier == 'all':
                detail += '<small class="core-time">' + {'quick':'短時間の良問','selected':'厳選','variant':'同型変種','archive':'通常完答','provisional':'再確認待ち'}[collection] + '</small>'
        rows.append(f'<li class="entry" id="{id}"{stamp}><span class="number">#{id[1:] if kind=="p" else id}</span>'
                    f'<a href="{target}">{escape(title)}</a><span class="time">{escape(time)}{detail}</span></li>')
    return '<ul class="catalog">\n'+'\n'.join(rows)+'\n</ul>', len(rows)

def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('--legacy', type=Path, help='existing monolithic index.html (initial migration only)')
    ap.add_argument('--add', type=Path, action='append', default=[], help='one proposed article fragment; repeat for multiple')
    args=ap.parse_args()
    root=args.root
    if not args.legacy:
        write(root/'assets/site.js',JS.lstrip())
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
            assert unpack((root/'problems'/id/'index.html').read_text(encoding='utf-8'))[1]==hide_measurement_notes(a)
    for p in args.add:
        body=p.read_text(encoding='utf-8')
        id,a,*_=unpack(body)
        if id.startswith('p') and (a.count('<details class="core-insight">')!=1 or a.index('<details class="core-insight">')>a.index('<summary>解説（ネタバレ）</summary>')):
            raise ValueError(f"{id}: add one core-insight disclosure before the editorial")
        install(root,body)
    selected, n = catalog(root,'problems','selected','./')
    quick, q = catalog(root,'problems','quick','../')
    all_solved, total = catalog(root,'problems','all','../')
    unfinished, m = catalog(root,'open')
    _, variants = catalog(root,'problems','variant','../')
    _, archived = catalog(root,'problems','archive','../')
    _, provisional = catalog(root,'problems','provisional','../')
    assert total == n+q+variants+archived+provisional
    intro = (root/'assets/introduction.html').read_text(encoding='utf-8')
    split = '<p class="muted">明快で意外な核心をもつ問題を、計測と編集上の品質を別々に確認して厳選します。短時間の良問・通常完答・再確認待ち・同型変種は全完答でも探せます。核心時間と連続完答時間は別指標であり、人間の難易度とは異なります。</p>'
    counts = f'<p class="muted">厳選 {n}問・<a href="quick/">短時間の良問 {q}問</a>・<a href="open/">未完答 {m}問</a> · <a href="all/">全完答 {total}問（通常 {archived}・再確認待ち {provisional}・同型 {variants}）</a></p>'
    write(root/'index.html',page('still-thinking',intro+nav('./','selected')+'</header>'
                                +'<h2>厳選した問題</h2>'+split+counts+TOOLBAR+selected,js=True,home=True))
    for folder,title,body,current,desc in [
        ('quick','短時間の良問',quick,'quick','Astra が短時間で核心に至ったものの、問題設定や発見に価値がある完答問題。'),
        ('all','全完答問題',all_solved,'all','厳選・短時間の良問・通常完答・再確認待ち・同型変種をまとめて検索・並べ替えできます。')]:
        write(root/folder/'index.html',page(title+' | still-thinking',
            f'<header><h1>{title}</h1><p>{desc}</p>'+nav('../',current)+'</header>'+split+TOOLBAR+body,'../',js=True))
    empty = '<p class="muted">未完答の掲載問題はまだありません。</p>' if not m else ''
    write(root/'open/index.html',page('Still thinking（未完答） | still-thinking',
        '<header><h1>Still thinking</h1><p>'+DESCRIPTION+'</p>'+nav('../','open')
        +'</header><h2>未完答の問題</h2>'+empty+unfinished,'../',js=True))
    # Keep every spoiler-bearing disclosure closed and migrate detailed metadata.
    for base in ('problems','open'):
        for path in (root/base).glob('[pu]*/index.html'):
            old=path.read_text(encoding='utf-8')
            a=unpack(old)[1]
            hidden=hide_measurement_notes(a)
            check_disclosures(hidden)
            new=old.replace(a,hidden,1)
            new=re.sub(r'<nav class="site-nav"[^>]*>.*?</nav>',nav('../../'),new,count=1,flags=re.S)
            if old != new:
                assert unpack(new)[1]==hidden
                write(path,new)
    print(f'{n} selected, {q} quick, {variants} variants, {total} solved total, {m} unfinished problems')

if __name__=='__main__':
    main()
