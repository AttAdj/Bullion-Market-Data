"""Generate one static public-only artifact from an archive checkout."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import base64, hashlib, json, re, sys, time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'public-preview' if (HERE.parent/'public-preview/access8.py').exists() else HERE.parent))
import access8
CAT=json.loads((HERE/'catalog.json').read_text())
UK=ZoneInfo('Europe/London')

def require(ok):
    if not ok: raise ValueError('Invalid public observation')

def load(path):
    require(not path.is_symlink() and path.stat().st_size<500000)
    return json.loads(path.read_bytes())

def sharp(packet):
    require(type(packet)==list and 1<=len(packet)<=3)
    seen=set()
    for p in packet:
        require(type(p)==list and len(p)==4 and all(type(v)==int for v in p))
        i,t,cents,stock=p
        require(i in range(3) and i not in seen and 1700000000<t<=time.time() and stock in (0,1))
        seen.add(i)
        require((not stock and not cents) or (1000<=cents<=30000 if i==0 else 20000<=cents<=400000))
        r=dict(index=i,at=t,stock='in_stock' if stock else 'out_of_stock',status='ok',
               basis='basket_label',vat='inclusive' if i==0 else 'exempt',delivery=0)
        if cents:r.update(unit=cents/100,gross=cents/100,tiers=[[1,cents/100]])
        yield r

def collect(root):
    rows={d+str(i):[] for d,items in CAT.items() for i in range(len(items))}
    health={}
    spots=[]
    runs=[]
    now=int(time.time())
    def record(d,r):
        i=r['index']
        require(type(i)==int and 0<=i<len(CAT[d]))
        require(r.pop('url',None)==CAT[d][i][1])
        access8.validate_row(r)
        require(1700000000<r['at']<=now)
        r.pop('evidence',None)
        rows[d+str(i)].append(r)
    for f in sorted((root/'dealer-evidence').glob('????????T??????Z.json')):
        a=load(f)
        require(type(a['stamp'])==int and 1700000000<a['stamp']<=now)
        runs.append(a['stamp'])
        for d,g in a['dealers'].items():
            require(d in CAT and g['status'] in access8.STATUSES and type(g['next'])==int)
            health[d]=[g['status'],g['next'],a['stamp']]
            for r in g['rows']:record(d,r)
    for f in sorted((root/'public-observations').glob('????????T??????Z.json')):
        stamp=int(datetime.strptime(f.stem,'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).timestamp())
        batch=list(sharp(load(f)))
        require(len(batch)==3 and all(stamp<=r['at']<=stamp+600 for r in batch))
        for r in batch:
            r['local']=True
            rows['sharps-pixley'+str(r['index'])].append(r)
    for f in sorted((root/'market-data').glob('????????T??????Z-*.json')):
        a=load(f)
        at=datetime.strptime(f.name[:16],'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
        if f.name.endswith('-spot.json'):
            rate=a['gbp_per_usd']
            fx=datetime.strptime(a['fx_date'],'%Y-%m-%d').date()
            require(type(rate) in (int,float) and .3<rate<2 and 0<=(at.date()-fx).days<=4)
            point=[int(at.timestamp())]
            for m in ('gold','silver'):
                q=a[m]
                t=datetime.fromisoformat(q['at'])
                require(abs((at-t).total_seconds())<=1200 and type(q['usd']) in (float,int) and 0<q['usd']<100000)
                point.extend([round(q['usd']*rate,5),int(t.timestamp())])
            spots.append(point+[fx.isoformat()])
        elif isinstance(a,list):
            for q in a:
                d=q.get('dealer')
                price=q.get('unit_price')
                if d not in CAT or type(price) not in (int,float) or not 0<price<100000:continue
                for i,(_,url) in enumerate(CAT[d]):
                    if q.get('url')==url:
                        t=datetime.fromisoformat(q['observed_at'])
                        require(t.tzinfo and t.timestamp()<=now)
                        seq=rows[d+str(i)]
                        if not any(abs(r['at']-t.timestamp())<60 for r in seq):
                            seq.append(dict(at=int(t.timestamp()),unit=price,basis='indexed',status='historical'))
    for seq in rows.values():seq.sort(key=lambda r:r['at'])
    reports=[]
    for t in sorted(set(runs+[p[0] for p in spots])):
        dt=datetime.fromtimestamp(t,UK).replace(hour=15,minute=0,second=0)
        if dt.timestamp()<=now and int(dt.timestamp()) not in reports:reports.append(int(dt.timestamp()))
    return dict(cat=CAT,rows=rows,health=health,spots=spots,runs=runs,reports=reports,built=now)

def build(root,out):
    data=collect(root)
    js=(HERE/'view.js').read_text(encoding='utf8')
    digest=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    html=(HERE/'dashboard.html').read_text(encoding='utf8').replace('@HASH@',digest).replace('@CSS@',(HERE/'style.css').read_text()).replace('@JS@',js)
    html=html.replace('@DATA@',json.dumps(data,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
    require(len(data['spots'])>0 and len(data['runs'])>0)
    require(not re.search(r'AppData|portfolio|transaction|localhost|127\.0\.0\.1|github_pat_|ghp_|password|bearer |[A-Z]:\\\\',html,re.I))
    out.mkdir(exist_ok=True)
    (out/'index.html').write_bytes(html.encode())
    print(len(data['spots']),len(data['runs']),len(html))

if __name__=='__main__':
    build(HERE.parent if '--hosted' in sys.argv else HERE/'samples',HERE/'site')
