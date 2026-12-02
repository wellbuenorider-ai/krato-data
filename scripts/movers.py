"""Daily 'what went up / down' for kratoglobal.com.

Reads 25 tracked Amazon.co.uk products from the Keepa API once a day and
writes data/movers.json with today's price and sales rank next to the
previous reading. The website compares the two. No third-party packages.
"""
import gzip, json, os, sys, datetime, urllib.request

PRODUCTS = [
    # (ASIN, niche, short name)
    ("B0F9GSLT41", "Sports & Outdoors", "Water bottle with straw (2-pack)"),
    ("B07GJDZ6LR", "Sports & Outdoors", "Microfibre towel, quick dry"),
    ("B0BY39P2YK", "Sports & Outdoors", "LifeStraw Go filter bottle"),
    ("B0CNTPLZYK", "Sports & Outdoors", "Portable camping toilet"),
    ("B0G8HRB2QL", "Sports & Outdoors", "Waterproof dry bag set"),
    ("B0BG7KGR8M", "Home & Garden", "Round garden table cover"),
    ("B0B9RK2T2N", "Home & Garden", "Seedling heat mat"),
    ("B0F8HRZN69", "Home & Garden", "Waterproof chef apron (2-pack)"),
    ("B0DF2GS677", "Home & Garden", "12W grow light bulb"),
    ("B07KQBFCCY", "Home & Garden", "Waterproof mattress protector"),
    ("B0DJTGV2BV", "Beauty", "Manucurist nail concealer"),
    ("B081BBMFL4", "Beauty", "Garnier serum sheet masks (5)"),
    ("B0GTR4MFQ9", "Beauty", "Organic beeswax body butter"),
    ("B01HNCO7AQ", "Beauty", "Blephaclean eyelid wipes"),
    ("B01ABXDQZ6", "Beauty", "Maybelline SuperStay lipstick"),
    ("B0GL1M2PSD", "Health & Personal Care", "Oil diffuser with salt lamp"),
    ("B0FS13J86W", "Health & Personal Care", "Ceramic aroma diffuser"),
    ("B0FSXCXCNX", "Health & Personal Care", "Massage lacrosse ball"),
    ("B0CTGSXSQD", "Health & Personal Care", "Eucalyptus mint soy candles"),
    ("B07RWSKFW3", "Health & Personal Care", "Copper bracelet for women"),
    ("B09BMJ149P", "Business & Industry", "Aligner & retainer case"),
    ("B0C9W11SLG", "Business & Industry", "Food-grade polythene bags (1,000)"),
    ("B0H5CMDGYZ", "Business & Industry", "XXXL double-wall boxes"),
    ("B0BZ591T1R", "Business & Industry", "10 L stackable jerry cans (6)"),
    ("B0F8QFMSHK", "Business & Industry", "Soft sleep caps (4-pack)"),
]
OUT = "data/movers.json"


def fetch(key):
    asins = ",".join(p[0] for p in PRODUCTS)
    url = f"https://api.keepa.com/product?key={key}&domain=2&stats=1&history=0&asin={asins}"
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "krato-data"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    try:
        raw = gzip.decompress(raw)
    except OSError:
        pass
    return json.loads(raw)


def main():
    key = os.environ.get("KEEPA_KEY", "").strip()
    if not key:
        sys.exit("KEEPA_KEY secret is missing")
    data = fetch(key)
    if "products" not in data:
        sys.exit("Keepa error: " + json.dumps(data)[:300])
    found = {}
    for p in data["products"] or []:
        st = p.get("stats") or {}
        cur = st.get("current") or []
        bb = st.get("buyBoxPrice")
        price = bb if isinstance(bb, int) and bb > 0 else (cur[1] if len(cur) > 1 else -1)
        rank = cur[3] if len(cur) > 3 else -1
        found[p.get("asin")] = (
            round(price / 100, 2) if isinstance(price, int) and price > 0 else None,
            rank if isinstance(rank, int) and rank > 0 else None,
        )

    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    prev = {}
    try:
        with open(OUT) as f:
            old = json.load(f)
        if old.get("date") == today:  # re-run on the same day: keep the earlier comparison
            prev = {i["a"]: (i.get("pp"), i.get("pr")) for i in old["items"]}
            prev_date = old.get("prevDate")
        else:
            prev = {i["a"]: (i.get("p"), i.get("r")) for i in old["items"]}
            prev_date = old.get("date")
    except (OSError, ValueError, KeyError):
        prev_date = None

    items = []
    for asin, niche, name in PRODUCTS:
        p, r = found.get(asin, (None, None))
        pp, pr = prev.get(asin, (None, None))
        items.append({"a": asin, "n": name, "niche": niche, "p": p, "r": r, "pp": pp, "pr": pr})

    out = {
        "source": "Amazon.co.uk via Keepa",
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
        "date": today,
        "prevDate": prev_date,
        "items": items,
    }
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.makedirs("data/history", exist_ok=True)
    with open(f"data/history/{today}.json", "w") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"ok: {sum(1 for i in items if i['r'])} of {len(items)} read, tokensLeft={data.get('tokensLeft')}")


if __name__ == "__main__":
    main()
