#!/usr/bin/env python3
"""Compile each published C++17 reference and check its displayed sample cases."""
from argparse import ArgumentParser
from html import unescape
from pathlib import Path
import re
import subprocess
import tempfile

CODE = re.compile(r'<pre><code>(.*?)</code></pre>', re.S)
PAIR = re.compile(r'<div class="examples"><div class="sample"><h4>入力</h4><pre>(.*?)</pre></div><div class="sample"><h4>出力</h4><pre>(.*?)</pre></div></div>', re.S)
SEPARATE = re.compile(r'<h3>入力例\s*(\d+)</h3>\s*<pre>(.*?)</pre>\s*<h3>出力例\s*\1</h3>\s*<pre>(.*?)</pre>', re.S)


def samples(source):
    statement = source.split('<details', 1)[0]
    pairs = PAIR.findall(statement)
    if pairs:
        return [(unescape(i), unescape(o)) for i, o in pairs]
    return [(unescape(i), unescape(o)) for _, i, o in SEPARATE.findall(statement)]


REGRESSIONS = {
    "p012": [("2 1\n1 2", "2 2"), ("2 2\n1 2", "2 1")],
    "p017": [("4\n0001\n1101", "4")],
    "p018": [("10\n0101010101\n1001100110", "4")],
    "p028": [("5 1\n1 2 3 5 4", "1")],
}


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path, nargs='?', default=Path(__file__).resolve().parents[1])
    ap.add_argument('--compiler', default='g++')
    ap.add_argument('--stress', action='store_true', help='also compare the published constraint-audit cases')
    ap.add_argument('--problem', action='append', help='limit to pNNN (repeatable)')
    args = ap.parse_args()
    pages = sorted((args.root/'problems').glob('p*/index.html'))
    if args.problem:
        pages = [p for p in pages if p.parent.name in args.problem]
        assert len(pages) == len(set(args.problem)), 'unknown problem ID'
    total = 0
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for page in pages:
            s = page.read_text(encoding='utf-8')
            cases = samples(s)
            assert cases, f'{page}: no samples'
            count_samples = len(cases)
            cases += REGRESSIONS.get(page.parent.name, [])
            if args.stress:
                for f in sorted((args.root/'tests'/'constraint-audit'/page.parent.name).glob('*.in')):
                    cases.append((f.read_text(),f.with_suffix('.ans').read_text()))
            sources = [unescape(c) for c in CODE.findall(s) if '#include' in unescape(c)]
            assert sources, f'{page}: C++17 reference missing'
            for number, code in enumerate(sources, 1):
                src, exe = folder/'main.cpp', folder/'main'
                src.write_text(code, encoding='utf-8')
                subprocess.run([args.compiler, '-std=c++17', '-O2', str(src), '-o', str(exe)], check=True, timeout=90)
                for i, (inp, expected) in enumerate(cases, 1):
                    r = subprocess.run([str(exe)], input=inp+'\n', text=True, capture_output=True, check=True, timeout=30)
                    assert r.stdout.split() == expected.split(), f'{page.parent.name} reference{number} sample{i}: expected {expected!r}, got {r.stdout!r}'
                    total += 1
            print(f'{page.parent.name}: {len(sources)} reference(s), {count_samples} samples + {len(cases)-count_samples} extra regressions passed', flush=True)
    print(f'{len(pages)} problems, {total} successful comparisons')


if __name__ == '__main__':
    main()
