"""Bounded public sync. The only dashboard entry point is desktop.py."""
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from targets import D

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'private'
DATA.mkdir(exist_ok=True)
REPO = 'AttAdj/Bullion-Market-Data'
PRODUCTS = {}
for dealer, coins in {
    'baird': 'gqs', 'chards': 'gqss', 'atkinsons': 'gqs', 'bleyer': 'qssssg'
}.items():
    base, paths = D[dealer]
    for i, code in enumerate(coins):
        PRODUCTS[urljoin(base, paths[i])] = (dealer, 'sovereign' if code == 'g' else 'quarter_britannia' if code == 'q' else 'silver_britannia')


def require(ok):
    if not ok:
        raise ValueError('Invalid public data')


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def decode(raw):
    return json.loads(raw.decode('utf8'), object_pairs_hook=unique,
                      parse_constant=lambda _: require(False))


def price(x):
    require(type(x) in (int, float) and 0.0001 <= x <= 10_000_000)


def validate(r):
    require(type(r) is dict and not set(r) - set(
        'dealer url observed_at status tiers delivery stock vat_verified title coin margin condition unit_price spots indicative_vat_price stock_count'.split()))
    dealer, coin = PRODUCTS[r['url']]
    require(r['dealer'] == dealer and r.get('coin', coin) == coin)
    stamp = datetime.fromisoformat(r['observed_at'])
    require(stamp.tzinfo and 2000 <= stamp.year and stamp <= datetime.now(timezone.utc))
    require(r['status'] in ('observed', 'failed', 'unverified'))
    require(r['stock'] in ('unknown', 'in_stock', 'out_of_stock'))
    require(type(r['vat_verified']) is bool and type(r.get('margin', False)) is bool)
    require(r.get('condition', 'unknown') in ('unknown', 'new', 'pre-owned'))
    title = r.get('title', '')
    require(type(title) is str and len(title) <= 300 and title.isprintable())
    for field in ('unit_price', 'indicative_vat_price', 'delivery'):
        v = r.get(field)
        if v is not None and not (field == 'delivery' and type(v) in (int,float) and v == 0):
            price(v)
    count = r.get('stock_count')
    require(count is None or type(count) is int and 0 <= count <= 10**7)
    spots = r.get('spots', {})
    require(type(spots) is dict and set(spots) <= {'gold', 'silver'})
    for v in spots.values():
        price(v)
    require(type(r['tiers']) is list and len(r['tiers']) <= 64)
    for pair in r['tiers']:
        require(type(pair) in (tuple, list) and len(pair) == 2)
        q, v = pair
        require(type(q) is int and 1 <= q <= 1000000)
        price(v)
    if r.get('margin') and 'margin scheme' not in title.lower():
        r = dict(r, margin=False, status='unverified')
    if r['status'] == 'observed':
        require(r['coin'] == coin and r['unit_price'] and r['vat_verified']
                and r['stock'] == 'in_stock' and r['condition'] != 'unknown')
    return dict(r, observed_at=stamp.astimezone(timezone.utc).isoformat(timespec='microseconds'))


def ingest(db, rows, sha=None):
    require(type(rows) is list and len(rows) <= 32)
    clean = [validate(r) for r in rows]
    db.execute('CREATE TABLE IF NOT EXISTS observations (url TEXT, stamp TEXT, payload TEXT, PRIMARY KEY(url,stamp))')
    with db:
        for r in clean:
            db.execute('INSERT OR IGNORE INTO observations VALUES(?,?,?)',
                       (r['url'], r['observed_at'], json.dumps(r)))
        if sha:
            db.execute('INSERT OR IGNORE INTO synced VALUES(?)', (sha,))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit):
    with urllib.request.build_opener(NoRedirect).open(url, timeout=15) as response:
        raw = response.read(limit + 1)
        require(response.status == 200 and 0 < len(raw) <= limit)
        return raw


def sync(db, repo=REPO, limit=45):
    require(repo == REPO)
    rev = decode(fetch(f'https://api.github.com/repos/{repo}/commits/main', 2000000))['sha']
    require(re.fullmatch('[a-f0-9]{40}', rev))
    tree = decode(fetch(f'https://api.github.com/repos/{repo}/git/trees/{rev}?recursive=1', 8_000_000))
    require(tree['truncated'] is False and type(tree['tree']) is list)
    db.execute('CREATE TABLE IF NOT EXISTS synced (sha TEXT PRIMARY KEY)')
    db.execute('CREATE TABLE IF NOT EXISTS rejected (sha TEXT PRIMARY KEY, retry INTEGER)')
    errors = attempts = 0
    now=int(datetime.now(timezone.utc).timestamp())
    pending=False
    for item in reversed(tree['tree']):
        path, sha = item['path'], item['sha']
        match = re.fullmatch(r'market-data/[0-9]{8}T[0-9]{6}Z-(baird|chards|atkinsons|bleyer|spot|bids|royal-mint|tavex|sharps-pixley|bullionbypost)\.json', path)
        if not match or item['type'] != 'blob' or db.execute('SELECT 1 FROM synced WHERE sha=?', (sha,)).fetchone():
            continue
        if db.execute('SELECT 1 FROM rejected WHERE sha=? AND retry>?',(sha,now)).fetchone():
            errors+=1
            continue
        if attempts >= limit:
            pending=True
            break
        attempts += 1
        digest=None
        try:
            require(re.fullmatch('[a-f0-9]{40}', sha) and 0 < item['size'] <= 256000)
            raw = fetch(f'https://raw.githubusercontent.com/{repo}/{rev}/{path}', item['size'])
            digest = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
            require(digest == sha)
            rows = decode(raw)
            if match[1] in ('spot','bids'):
                import monitoring
                handler=monitoring.store if match[1]=='spot' else monitoring.record_bids
                handler(db,rows,datetime.now(timezone.utc),sha)
                continue
            require(type(rows) is list and rows and all(r['dealer'] == match[1] for r in rows))
            ingest(db, rows, sha)
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            errors += 1
            if isinstance(sha,str) and re.fullmatch('[a-f0-9]{40}',sha) and digest==sha:
                with db:
                    db.execute('INSERT OR REPLACE INTO rejected VALUES(?,?)',(sha,now+86400))
    if errors:
        raise ValueError('Rejected public snapshots')
    return pending
