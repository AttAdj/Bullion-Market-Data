"""Public data only. Retain source timestamps for both exchange legs."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json
import app
from collector import FINE, OZ

UK=ZoneInfo('Europe/London')
METALS={'gold':'XAU','silver':'XAG'}
FX='https://api.frankfurter.dev/v1/latest?base=USD&symbols=GBP'
SOURCE='https://api.gold-api.com/price/'


def snapshot():
    fx=app.decode(app.fetch(FX,8192))
    app.require(fx['base']=='USD' and fx['amount']==1 and type(fx['amount']) is not bool)
    result={'fx_date':fx['date'],'gbp_per_usd':fx['rates']['GBP']}
    for metal,symbol in METALS.items():
        quote=app.decode(app.fetch(SOURCE+symbol,8192))
        app.require(quote['symbol']==symbol and quote['currency']=='USD')
        result[metal]={'usd':quote['price'],'at':quote['updatedAt']}
    validate(result,datetime.now(timezone.utc))
    return result


def validate(row,now):
    app.require(set(row)=={'fx_date','gbp_per_usd','gold','silver'})
    fx=date.fromisoformat(row['fx_date'])
    rate=row['gbp_per_usd']
    app.price(rate)
    app.require(0.1<rate<5 and fx<=now.date())
    for metal in METALS:
        item=row[metal]
        app.require(set(item)=={'usd','at'})
        app.price(item['usd'])
        at=datetime.fromisoformat(item['at'])
        app.require(at.tzinfo and at.utcoffset()==timedelta(0) and at<=now and 0<=(at.date()-fx).days<=4)


def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS benchmarks(metal TEXT,stamp TEXT,gbp REAL,fx TEXT,PRIMARY KEY(metal,stamp))')
    db.execute('CREATE TABLE IF NOT EXISTS bids(dealer TEXT,coin TEXT,stamp TEXT,bid REAL,PRIMARY KEY(dealer,coin,stamp))')


def store(db,row,now,sha=None):
    validate(row,now)
    schema(db)
    with db:
        for m in METALS:
            stamp=datetime.fromisoformat(row[m]['at']).isoformat()
            db.execute('INSERT OR IGNORE INTO benchmarks VALUES(?,?,?,?)',
                       (m,stamp,row[m]['usd']*row['gbp_per_usd'],row['fx_date']))
        if sha:
            db.execute('INSERT OR IGNORE INTO synced VALUES(?)',(sha,))


def series(db,now):
    schema(db)
    spots={}
    intraday={m:{} for m in METALS}
    daily={m:{} for m in METALS}
    for m,stamp,value,fx in db.execute('SELECT * FROM benchmarks WHERE stamp<=? ORDER BY stamp DESC',(now.isoformat(),)):
        at=datetime.fromisoformat(stamp)
        if at>now:
            continue
        daily[m].setdefault(at.astimezone(UK).date().isoformat(),value)
        if now-at<=timedelta(hours=24):
            intraday[m][stamp]=value
        if now-at<=timedelta(minutes=30) and 0<=(now.date()-date.fromisoformat(fx)).days<=3:
            spots.setdefault(m,(value,stamp,'Gold API / Frankfurter FX '+fx))
    return spots,intraday,daily


def premiums(db,now):
    result={c:{} for c in FINE}
    rows=db.execute("""SELECT payload,stamp FROM observations WHERE stamp<=?
                       ORDER BY stamp DESC LIMIT 4000""",(now.isoformat(),))
    for raw,stamp in rows:
        try:
            r=app.validate(json.loads(raw))
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
            continue
        if r['status']!='observed' or r.get('delivery') is None or r.get('condition')!='new':
            continue
        coin=r['coin']
        metal='silver' if coin=='silver_britannia' else 'gold'
        at=datetime.fromisoformat(stamp)
        point=db.execute("""SELECT gbp FROM benchmarks WHERE metal=? AND stamp BETWEEN ? AND ?
                            ORDER BY stamp DESC LIMIT 1""",(metal,(at-timedelta(minutes=30)).isoformat(),stamp)).fetchone()
        if point:
            pct=100*((r['unit_price']+r['delivery'])/(point[0]*FINE[coin]/OZ)-1)
            day=at.astimezone(UK).date().isoformat()
            result[coin][day]=min(result[coin].get(day,pct),pct)
    return result


def bids(db,now):
    schema(db)
    return dict(db.execute("""SELECT coin,max(bid) FROM
        (SELECT coin,bid,row_number() OVER(PARTITION BY dealer,coin ORDER BY stamp DESC) n
         FROM bids WHERE stamp BETWEEN ? AND ?) WHERE n=1 GROUP BY coin""",
        ((now-timedelta(hours=2)).isoformat(),now.isoformat())))


def record_bids(db,rows,now,sha=None):
    schema(db)
    app.require(type(rows) is list and 0<len(rows)<=32)
    with db:
        for row in rows:
            app.require(set(row)=={'dealer','coin','observed_at','gbp_per_coin','url','basis'})
            app.require(row['basis']=='single_coin_gbp' and row['coin'] in FINE)
            app.require(app.PRODUCTS[row['url']]==(row['dealer'],row['coin']))
            at=datetime.fromisoformat(row['observed_at'])
            app.require(at.tzinfo and at<=now)
            app.price(row['gbp_per_coin'])
            db.execute('INSERT OR IGNORE INTO bids VALUES(?,?,?,?)',
                       (row['dealer'],row['coin'],at.astimezone(timezone.utc).isoformat(),row['gbp_per_coin']))
        if sha:
            db.execute('INSERT OR IGNORE INTO synced VALUES(?)',(sha,))
