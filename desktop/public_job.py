"""Read-only collector and separately invoked validating publisher. No portfolio imports."""
import base64
import json
import os
import re
import sys
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import app
import market
import monitoring

DEALERS=('baird','atkinsons','chards')
ALLOWED=set(DEALERS)|{'spot','bids'}


class PublicText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
        self.titles=[]
        self.tables=[]
        self.hidden=0
        self.title=None
        self.table=None

    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','template','noscript'):
            self.hidden+=1
        if self.hidden:
            return
        if tag in ('h1','h2'):
            self.title=[]
        if tag=='table':
            self.table=[]
        if tag in ('tr','br','div','p','li','h1','h2','button'):
            self.parts.append('\n')
        if self.table is not None and tag=='tr':
            self.table.append('\n')

    def handle_data(self,data):
        if self.hidden:
            return
        value=' '.join(data.split())
        if value:
            self.parts.append(value+' ')
            if self.title is not None:
                self.title.append(value)
            if self.table is not None:
                self.table.append(value)

    def handle_endtag(self,tag):
        if tag in ('script','style','template','noscript'):
            self.hidden=max(0,self.hidden-1)
        if self.hidden:
            return
        if tag in ('h1','h2') and self.title is not None:
            self.titles.append(' '.join(self.title))
            self.title=None
        if self.table is not None:
            if tag in ('th','td'):
                self.table.append('\t')
            if tag=='table':
                self.tables.append(''.join(self.table))
                self.table=None
        if tag in ('tr','div','p','li','h1','h2','button'):
            self.parts.append('\n')


def extract(dealer,url,body,stamp):
    parser=PublicText()
    parser.feed(body)
    text='\n'.join(line.strip() for line in ''.join(parser.parts).splitlines() if line.strip())
    app.require(not re.search('captcha|access denied|verify you are human|just a moment',text[:2500],re.I))
    record=dict(requested_url=url,observed_at=stamp,text=text,headings=parser.titles,
                tables=parser.tables,http_status=200)
    row=app.validate(market.parse(dealer,record))
    bid=None
    title=row.get('title','')
    if row.get('coin') and title and title in text:
        segment=text.split(title,1)[1].split('Related Products')[0][:2000]
        values=re.findall(r'(?im)^(?:we buy|buyback price|sell to us)\s*(?:per coin)?\s*:?\s*£([0-9]{1,3}(?:,[0-9]{3})*|[0-9]+)\.([0-9]{2})[ \t]*$',segment)
        if len(values)==1:
            whole,fraction=values[0]
            bid=dict(dealer=dealer,url=url,coin=row['coin'],observed_at=stamp,
                     gbp_per_coin=float(whole.replace(',','')+'.'+fraction),basis='single_coin_gbp')
    return row,bid


def collect(hourly):
    result={}
    try:
        spot=monitoring.snapshot()
        if all((datetime.now(timezone.utc)-datetime.fromisoformat(spot[m]['at'])).total_seconds()<=1800 for m in monitoring.METALS):
            result['spot']=spot
    except Exception:
        print('Benchmark unavailable',file=sys.stderr)
    if hourly:
        for dealer in DEALERS:
            for url,(name,coin) in app.PRODUCTS.items():
                if name!=dealer:
                    continue
                stamp=datetime.now(timezone.utc).isoformat()
                try:
                    body=app.fetch(url,3000000).decode('utf8')
                    row,bid=extract(dealer,url,body,stamp)
                except Exception:
                    result.setdefault(dealer,[]).append(market.parse(dealer,dict(requested_url=url,observed_at=stamp,error=True)))
                    break
                result.setdefault(dealer,[]).append(row)
                if bid:
                    result.setdefault('bids',[]).append(bid)
    return result


def publish(encoded,folder,now):
    import sqlite3
    from contextlib import closing
    app.require(0<len(encoded)<=100000)
    data=app.decode(base64.b64decode(encoded,validate=True))
    app.require(type(data) is dict and data and set(data)<=ALLOWED)
    clean={}
    with closing(sqlite3.connect(':memory:')) as db:
        for name,rows in data.items():
            if name=='spot':
                monitoring.validate(rows,now)
                for metal in monitoring.METALS:
                    app.require((now-datetime.fromisoformat(rows[metal]['at'])).total_seconds()<=1800)
            elif name=='bids':
                monitoring.record_bids(db,rows,now)
            else:
                app.require(type(rows) is list and 0<len(rows)<=4 and all(x['dealer']==name for x in rows))
                rows=[app.validate(r) for r in rows]
            if name!='spot':
                app.require(all(0<=(now-datetime.fromisoformat(x['observed_at'])).total_seconds()<900 for x in rows))
            clean[name]=json.dumps(rows,sort_keys=True)
    folder.mkdir(exist_ok=True)
    for name,raw in clean.items():
        with (folder/(now.strftime('%Y%m%dT%H%M%SZ-')+name+'.json')).open('x',encoding='utf8') as file:
            file.write(raw)


if __name__=='__main__':
    if sys.argv[1]=='collect':
        batch=collect(os.environ.get('SCHEDULE') in ('17 * * * *',''))
        print('batch='+base64.b64encode(json.dumps(batch).encode()).decode())
    elif sys.argv[1]=='publish':
        publish(os.environ['BATCH'],Path('market-data'),datetime.now(timezone.utc))
