#!/usr/bin/env python3
"""Build data/tiktok.json for the site from daily readings data/tiktok/YYYY-MM-DD.json.

Each daily file: {"date": "...", "items": [{"id","niche","n","sold","p"}]}
"sold" is TikTok Shop's public cumulative "sold" counter (rounded to 0.1K above 1,000).
Output items: a=id, n, niche, p=price today, s=sold counter today,
sd=units sold since previous reading, psd=same for the reading before,
hd=units sold per day (30 slots, None where unknown), hp=price per day (30 slots).
Usage: python3 tiktok_build.py <folder with daily files> <output json>
"""
import json, sys, glob, os, datetime as dt

src, out = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(os.path.join(src, '20??-??-??.json')))
days = {os.path.basename(f)[:10]: json.load(open(f)) for f in files}
dates = sorted(days)
last = dates[-1]
end = dt.date.fromisoformat(last)
slots = [(end - dt.timedelta(days=29 - k)).isoformat() for k in range(30)]
hist_start = slots[0]

def reading(d, i):
    for x in days.get(d, {}).get('items', []):
        if x['id'] == i:
            return x
    return None

items = []
for base in days[last]['items']:
    i = base['id']
    sold = {}
    price = {}
    for d in dates:
        r = reading(d, i)
        if r and r.get('sold') is not None:
            sold[d] = r['sold']
        if r and r.get('p'):
            price[d] = r['p']
    sd_by_day = {}
    prev = None
    for d in dates:
        if d in sold:
            if prev is not None and sold[d] >= sold[prev]:
                sd_by_day[d] = sold[d] - sold[prev]
            prev = d
    known = [d for d in dates if d in sd_by_day]
    sd = sd_by_day.get(last)
    psd = sd_by_day[known[-2]] if len(known) >= 2 and known[-1] == last else None
    items.append({
        'a': i, 'n': base['n'], 'niche': base['niche'],
        'p': base.get('p'), 's': base.get('sold'),
        'sd': sd, 'psd': psd,
        'hd': [sd_by_day.get(d) for d in slots],
        'hp': [price.get(d) for d in slots],
    })

json.dump({
    'source': 'TikTok Shop UK (shop.tiktok.com/gb), public "sold" counter, one reading a day',
    'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
    'date': last, 'prevDate': dates[-2] if len(dates) > 1 else None,
    'firstDate': dates[0], 'histStart': hist_start, 'days': len(dates),
    'items': items,
}, open(out, 'w'), separators=(',', ':'))
print(f'{len(items)} items, {len(dates)} day(s), last {last}')
