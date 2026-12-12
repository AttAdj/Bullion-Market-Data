"""Standalone public archive job. No accounts or desktop dependencies."""
import json
import sys
import time
import urllib.request
from datetime import datetime,timezone,timedelta,date
from pathlib import Path

FX='https://api.frankfurter.dev/v1/latest?base=USD&symbols=GBP'
PRICE='https://api.gold-api.com/price/'


def require(ok):
    if not ok:
        raise ValueError('Missing, inconsistent or expired observation')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def fetch(url):
    with urllib.request.build_opener(NoRedirect).open(url,timeout=15) as response:
        raw=response.read(16385)
        require(response.status==200 and 0<len(raw)<=16384)
        return json.loads(raw.decode('utf8'))


def collect():
    fx=fetch(FX)
    require(fx['base']=='USD' and fx['amount']==1 and not isinstance(fx['amount'],bool))
    row=dict(fx_date=fx['date'],gbp_per_usd=fx['rates']['GBP'])
    for m,symbol in [('gold','XAU'),('silver','XAG')]:
        if m=='silver':
            time.sleep(1.1)
        quote=fetch(PRICE+symbol)
        require(quote['symbol']==symbol and quote['currency']=='USD')
        row[m]=dict(usd=quote['price'],at=quote['updatedAt'])
    return row


def validate(row,now):
    require(type(row) is dict and set(row)=={'gold','silver','gbp_per_usd','fx_date'})
    require(type(row['gbp_per_usd']) in (float,int) and 0.1<row['gbp_per_usd']<5)
    fx=date.fromisoformat(row['fx_date'])
    require(fx.isoformat()==row['fx_date'])
    times=[]
    for m in ('gold','silver'):
        item=row[m]
        require(type(item) is dict and set(item)=={'usd','at'})
        require(type(item['usd']) in (int,float) and 0<item['usd']<=10000000)
        at=datetime.fromisoformat(item['at'])
        require(at.utcoffset()==timedelta(0) and timedelta(0)<=now-at<=timedelta(minutes=20))
        require(0<=(at.date()-fx).days<=4)
        times.append(at)
    require(abs(times[0]-times[1])<=timedelta(minutes=5) and row['gold']['usd']>row['silver']['usd'])
    return max(times)


def save(row,folder,now):
    observed=validate(row,now)
    folder.mkdir(exist_ok=True)
    output=folder/(observed.strftime('%Y%m%dT%H%M%SZ')+'-spot.json')
    if output.exists():
        require(json.loads(output.read_bytes())==row)
    else:
        with output.open('x',encoding='utf8') as file:
            json.dump(row,file,sort_keys=True,allow_nan=False)
    return output


if __name__=='__main__':
    if sys.argv[1:]==['collect']:
        data=collect()
        validate(data,datetime.now(timezone.utc))
        print('data='+json.dumps(data,separators=(',',':'),allow_nan=False))
    elif sys.argv[1:]==['save']:
        import os
        print(save(json.loads(os.environ['BATCH']),Path('market-data'),datetime.now(timezone.utc)).as_posix())
    else:
        raise SystemExit('Expected collect or save')
