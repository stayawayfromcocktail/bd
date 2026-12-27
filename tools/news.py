#!/usr/bin/env python3
"""Site data helper.
  python3 tools/news.py show            -> what the site already lists (last 3 days, roads, buses)
  python3 tools/news.py add items.json  -> check and add new items, set the update time

items.json (every key optional):
{"rows":[...], "news":[...], "roads":[full new list], "buses":[full new list], "trains":[full new list], "up":{"url":"YYYY-MM-DDTHH:MM"}}
row:  d, s(dhaka|dist), ty(omit=cocktail | bus | clash | gun | torch), pl, en, lat, lon, n, nt?, u?(vehicle, ty=bus),
      t(HH:MM) or tb(late|dawn|morn|noon|eve|night|dark), inj?, dead?, pol?, note, src, url
news: d, h, src, url      road: st(closed|open), nm, pt, note, src, url      bus: k, all?(1), note, src, url
alts: [full new list] of alternative routes shown while buses are stopped: nm, kind, boat?(1), for:[district names], line:[[lon,lat]..] (reported in use),
      line2?:[[lon,lat]..] (no clear report), stops:[[name,lon,lat]..], note, src, url, at(YYYY-MM-DDTHH:MM, or only YYYY-MM-DD when the time is unknown).
      Keep a route only while a news report says it is in use; refresh "at"/note/src/url from a newer report, drop it if reported blocked.

Scope: only political unrest (cocktails, arson, shootings, clashes, blockades, processions tied to it). The site owner does not want
private disputes (land, family, business, village feuds) or ordinary crime and road accidents: do not add them.
The owner removed the 27 Dec Jamalganj, Sunamganj land clash; do not add it again.
"""
import json, math, os, sys
from datetime import datetime, timedelta, timezone
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'index.html')
BD = timezone(timedelta(hours=6)); now = datetime.now(BD)
s = open(F, encoding='utf8').read()
def span(n):
    a, b = f'/*{n}-START*/', f'/*{n}-END*/'
    assert s.count(a) == 1 and s.count(b) == 1, n
    return s.index(a) + len(a), s.index(b)
def get(n): i, j = span(n); return json.loads(s[i:j])
def put(n, o, lines=True):
    global s
    i, j = span(n); t = json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    s = s[:i] + (t.replace('},{', '},\n{') if lines else t) + s[j:]
def day(k): return (now - timedelta(days=k)).strftime('%Y-%m-%d')
D, N, U = get('DATA'), get('NEWS'), get('UP')

if sys.argv[1:] == ['show']:
    print('now', now.strftime('%Y-%m-%d %H:%M'), '| site updated', D['updated'])
    for r in sorted(D['rows'], key=lambda r: r['d'], reverse=True):
        if r['d'] >= day(3):
            print(r['d'], r.get('ty') or 'cocktail', '|', r['pl'], '| n', r['n'], r.get('nt', ''), '|', r.get('t') or r.get('tb') or '', '| dead', r.get('dead', 0), 'inj', r.get('inj', 0), '|', r['src'])
    print('SCOPE: only political unrest. No land/family/village disputes, ordinary crime or accidents (owner removed the 27 Dec Sunamganj land clash; do not re-add).')
    print('ROADS'); [print(' ', r['st'], r['nm'], '|', r['note'], '|', r['src']) for r in N['roads']]
    print('BUSES'); [print(' ', b['k'], '(all)' if b.get('all') else '', '|', b['note'], '|', b['src']) for b in N['buses']]
    print('ALTS'); [print(' ', a['nm'], '| report', a['at'], '|', a['note'], '|', a['src']) for a in N.get('alts', [])]
    print('NEWS'); [print(' ', x['d'], x['h']) for x in N['news'][:15]]
    sys.exit()

assert sys.argv[1] == 'add' and len(sys.argv) == 3, __doc__
new = json.load(open(sys.argv[2], encoding='utf8')); err, done = [], []
def url_ok(o): 
    if not str(o.get('url', '')).startswith('https://') or not o.get('src'): err.append(f'needs src and https url: {o}')
def km(a, b): return math.hypot((a['lat'] - b['lat']) * 111, (a['lon'] - b['lon']) * 101)
for r in new.get('rows', []):
    r = dict(r)
    if r.get('ty') in ('', 'cocktail', 'ck'): r.pop('ty')
    miss = [k for k in ('d', 's', 'pl', 'en', 'lat', 'lon', 'n', 'note', 'src', 'url') if k not in r]
    if miss: err.append(f'missing {miss}: {r.get("pl")}'); continue
    url_ok(r)
    if 'জামালগঞ্জ' in r['pl'] or ('সুনামগঞ্জ' in r['pl'] and r['d'] == '2026-12-27' and 'জমি' in r['note']): err.append(f'removed by the site owner (land dispute): {r["pl"]}'); continue
    if r['s'] not in ('dhaka', 'dist') or r.get('ty', 'bus') not in ('bus', 'clash', 'gun', 'torch'): err.append(f'bad s or ty: {r["pl"]}')
    if not (day(10) <= r['d'] <= day(0)): err.append(f'date outside the last 10 days: {r["pl"]} {r["d"]}')
    if not (20.5 < r['lat'] < 26.7 and 88 < r['lon'] < 92.7): err.append(f'place outside Bangladesh: {r["pl"]}')
    if not (isinstance(r['n'], int) and 1 <= r['n'] <= 100): err.append(f'n must be 1..100: {r["pl"]}')
    dup = [x['pl'] for x in D['rows'] if x['d'] == r['d'] and x.get('ty', '') == r.get('ty', '') and km(x, r) < 1.5]
    if dup and not r.pop('separate', 0): err.append(f'already listed? {r["pl"]} ~ {dup} (set "separate":1 only if it is a different event)'); continue
    r.pop('separate', 0); D['rows'].insert(0, r); done.append(r['pl'])
for x in reversed(new.get('news', [])):
    url_ok(x)
    if any(y['url'] == x['url'] for y in N['news']): continue
    N['news'].insert(0, {k: x[k] for k in ('d', 'h', 'src', 'url')}); done.append(x['h'])
N['news'] = N['news'][:40]
for k in ('roads', 'buses', 'trains', 'alts'):
    if k in new:
        for x in new[k]: url_ok(x)
        if new[k] != N.get(k): N[k] = new[k]; done.append(k)
if err: print('NOT SAVED'); [print('-', e) for e in err]; sys.exit(1)
if not done: print('Nothing new, file unchanged'); sys.exit()
U.update(new.get('up', {})); D['updated'] = N['updated'] = now.strftime('%Y-%m-%dT%H:%M:00+06:00')
put('DATA', D); put('NEWS', N); put('UP', U, False); open(F, 'w', encoding='utf8').write(s)
print('SAVED', len(done)); [print('+', x) for x in done]
