"""Public observations only. Unknown tax/delivery never treated as zero."""
import re,json,asyncio,sys,html,statistics
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin,urlparse
import os,base64
URLS={"baird": ["https://www.bairdmint.com/product/sovereign-coin-kciii-2027-uk", "https://www.bairdmint.com/product/14oz-gold-coin-britannia-king-charles-iii-2027-uk", "https://www.bairdmint.com/product/1oz-silver-coin-britannia-king-charles-iii-2027-uk"], "atkinsons": ["https://atkinsonsbullion.com/gold/gold-coins/gold-sovereign-coins/2027-uk-full-sovereign-gold-coin", "https://atkinsonsbullion.com/gold/gold-coins/1-4oz-gold-coins/2027-uk-britannia-1-4oz-gold-coin", "https://atkinsonsbullion.com/silver/silver-coins/1oz-silver-coins/2027-uk-britannia-1oz-silver-coin"], "chards": ["https://www.chards.co.uk/2027-uk-full-gold-sovereign-bullion-coin/22584", "https://www.chards.co.uk/2027-gold-britannia-quarter-oz-bullion-coin/23409", "https://www.chards.co.uk/2027-silver-britannia-1-oz-bullion-coin/22594", "https://www.chards.co.uk/silver-britannia-coin-minty/12651"]}
PRICE=r'£\s*([\d,]+\.\d{2})'
def num(s):return float(s.replace(',',''))
def prices(s):return [num(x) for x in re.findall(PRICE,s)]
def item_tiers(table, silver):
    """Read one labelled unit column only. Never infer from the position of a total."""
    lines=[[x.strip() for x in line.split('\t')] for line in table.splitlines() if line.strip()]
    for i,fields in enumerate(lines):
        labels=[re.sub(r'[^a-z0-9]+',' ',x.lower()).strip() for x in fields]
        qty=[n for n,v in enumerate(labels) if v in ('qty','quantity','qty coins','quantity coins')]
        units=[n for n,v in enumerate(labels) if re.fullmatch(r'(each|per item|unit price|price each|price per coin|per coin)( (inc|incl|including) vat)?',v)]
        inclusive=[n for n in units if 'vat' in labels[n]]
        if inclusive or silver:
            units=inclusive
        if len(qty)!=1 or len(units)!=1:
            continue
        tiers={}
        for cells in lines[i+1:]:
            if max(qty[0],units[0])>=len(cells):
                continue
            q=re.fullmatch(r'([1-9][0-9]*)(?:\s*\+|\s*[-–]\s*[0-9]+)?',cells[qty[0]])
            p=re.fullmatch(r'£\s*((?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2})',cells[units[0]])
            if not q or not p:
                continue
            count=int(q[1])
            value=num(p[1])
            if count in tiers and tiers[count]!=value:
                return [],False
            tiers[count]=value
        if tiers:
            return sorted(tiers.items()),bool(inclusive)
    return [],False


def parse(dealer,r):
    url=r.get('requested_url',''); text=r.get('text',''); stamp=r.get('observed_at'); out=dict(dealer=dealer,url=url,observed_at=stamp,status='unverified',tiers=[],delivery=None,stock='unknown',vat_verified=False)
    if r.get('error') or r.get('http_status')!=200:return dict(out,status='failed')
    title=(r.get('headings') or [''])[0]; out['title']=title
    s=title.lower(); coin='sovereign' if 'sovereign' in s and not re.search('half|quarter|double',s) else 'quarter_britannia' if 'britannia' in s and 'gold' in s and re.search(r'1/4|quarter|¼|0\.25',s) else 'silver_britannia' if 'britannia' in s and 'silver' in s and re.search(r'(?<![0-9./])1\s*oz\b|\b1 ounce\b',s) else None
    if not coin or re.search(r'proof|tube|box|\bset\b|bundle|multipack|\b[2-9]\s*x\s*',s):return out
    out['coin']=coin; out['margin']='margin scheme' in s; out['condition']='pre-owned' if out['margin'] or '2010-2022' in s else 'new' if '2027' in s and not re.search('pre.owned|mixed|secondary',s) else 'unknown'
    head=text.split('Related Products')[0].split('Related products')[0]; stock=None; unit=None; vat=False; tiers=[]; spot={}
    for metal in ('gold','silver'):
        m=re.search(r'(?im)^'+metal+r'(?:\s*\(t oz\):|\s*Price)?\s*\n?\s*'+PRICE, text)
        if m:spot[metal]=num(m[1])
    if dealer=='baird':
        totals=re.findall(r'TOTAL PRICE\s*'+PRICE,head,re.I)
        unit=num(totals[0]) if len(totals)==1 else None
        stock='out_of_stock' if re.search(r'(?im)^out of stock$',head) else 'in_stock' if re.search(r'(?im)^in stock$',head) else 'unknown'
        vat=coin!='silver_britannia'
        tiers=[(int(q),num(v)) for q,v in re.findall(r'(?m)^(\d+)\+\s*\n'+PRICE,head)]
        if not vat and unit:out['indicative_vat_price']=round(unit*1.2,2)
    elif dealer in ('atkinsons','chards'):
        parsed=[item_tiers(t,coin=='silver_britannia') for t in r.get('tables',[])]
        choices=[item for item in parsed if item[0]]
        tiers,inclusive=choices[0] if choices and all(c==choices[0] for c in choices) else ([],False)
        unit=next((v for q,v in tiers if q==1),None)
        if dealer=='atkinsons':stock='out_of_stock' if 'Notify Me When Available' in head else 'in_stock' if 'Add To Basket' in head else 'unknown'; vat=(inclusive if coin=='silver_britannia' else 'VAT Free' in head); out['delivery']=0 if 'Free fully insured delivery on all UK orders' in head else None
        else:stock='out_of_stock' if re.search(r'(?im)^OUT OF STOCK$',head) else 'in_stock' if re.search(r'(?im)^IN STOCK$',head) and 'ADD TO BASKET' in head else 'unknown'; vat=coin!='silver_britannia' or inclusive
    out.update(unit_price=unit,vat_verified=vat,stock=stock,tiers=tiers,spots=spot,status='observed' if unit and vat and stock=='in_stock' and out['condition']!='unknown' else 'unverified')
    return out
async def collect(dealer):
    from playwright.async_api import async_playwright
    base,seeds='',URLS[dealer]; rows=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(); page=await browser.new_page(locale='en-GB',service_workers='block',java_script_enabled=False)
        async def guard(route):
            req=route.request; u=urlparse(req.url)
            if req.method!='GET' or req.url not in [urljoin(base,x) for x in seeds] or not req.is_navigation_request():await route.abort()
            else:
                response=await route.fetch(max_redirects=0,timeout=10000)
                if 300<=response.status<400:await route.abort()
                else:await route.fulfill(response=response)
        await page.route('**/*',guard)
        try:
            for seed in seeds:
                url=urljoin(base,seed); r=dict(requested_url=url,observed_at=datetime.now(timezone.utc).isoformat()); print(dealer,url,flush=True,file=sys.stderr)
                try:
                    resp=await page.goto(url,wait_until='domcontentloaded',timeout=12000); r['http_status']=resp.status if resp else None
                    if r['http_status']!=200:raise RuntimeError('HTTP '+str(r['http_status']))
                    await page.wait_for_timeout(1000); r['text']=await page.locator('body').inner_text(timeout=5000); r['headings']=await page.locator('h1,h2').all_inner_texts(); r['tables']=await page.locator('table').evaluate_all(r"""tables => tables.map(t => Array.from(t.rows, row => Array.from(row.cells, c => c.innerText.replace(/\s+/g,' ').trim()).join('\t')).join('\n'))""")
                    for table in r['tables']:
                        if re.search(r'quantity|per item|each',table,re.I):
                            labels=[re.sub('[^a-z ]',' ',v.lower())[:90] for v in table.splitlines()[:2]]
                            print('Public price columns',dealer,labels,file=sys.stderr)
                    if re.search('verify you are human|access denied|just a moment|captcha',r['text'][:1000],re.I):raise RuntimeError('access restriction')
                except Exception as e:r['error']=str(e)
                row=parse(dealer,r)
                if row.get('condition')=='new':
                    text=r.get('text','')
                    matches=re.findall(r'(?im)^(?:we buy|buyback price|sell to us)\s*(?:per coin|each)\s*:?\s*'+PRICE+r'[ \t]*$',text)
                    print('Explicit single coin bid labels',dealer,len(matches),file=sys.stderr)
                row.pop('title',None)
                if row.get('coin'):
                    row['title']=' '.join(r['headings'][0].split())[:250]
                rows.append(row)
                if r.get('error'):break
        finally:await browser.close()
    return rows

async def batch():
    return dict(zip(URLS,await asyncio.gather(*(collect(d) for d in URLS))))


def validate_row(row,index):
    expected=('sovereign','quarter_britannia','silver_britannia','silver_britannia')[index]
    if row.get('coin',expected)!=expected or row.get('condition','unknown') not in ('new','pre-owned','unknown'):
        raise ValueError('Product mismatch')
    if row['stock'] not in ('unknown','in_stock','out_of_stock') or type(row['vat_verified'])!=bool or type(row.get('margin',False))!=bool:
        raise ValueError('Invalid stock or tax')
    title=row.get('title','')
    if type(title)!=str or len(title)>250 or not title.isprintable():
        raise ValueError('Invalid product title')
    def price(value):
        if type(value) not in (int,float) or not 0<value<=10000000:
            raise ValueError('Invalid price')
    if row.get('delivery') is not None and (type(row['delivery'])!=int or row['delivery']!=0):
        raise ValueError('Unexpected delivery')
    for key in ['unit_price','indicative_vat_price']:
        if row.get(key) is not None:
            price(row[key])
    spots=row.get('spots',{})
    if type(spots)!=dict or set(spots)-{'gold','silver'}:
        raise ValueError('Invalid metals')
    for value in spots.values():
        price(value)
    if type(row['tiers'])!=list or len(row['tiers'])>64:
        raise ValueError('Invalid tiers')
    for count,value in row['tiers']:
        if type(count)!=int or not 1<=count<=1000000:
            raise ValueError('Invalid quantity')
        price(value)
    if row['status']=='observed':
        if not (row.get('coin') and row.get('unit_price') and row['vat_verified'] and row['stock']=='in_stock' and row.get('condition') in ('new','pre-owned')):
            raise ValueError('Missing price evidence')
        if row['tiers'] and [v for q,v in row['tiers'] if q==1]!=[row['unit_price']]:
            row['status']='unverified'


def save(data,folder,now):
    if set(data)!=set(URLS):
        raise ValueError('Unexpected dealer')
    folder.mkdir(exist_ok=True)
    for dealer,urls in URLS.items():
        rows=data[dealer]
        if not 1<=len(rows)<=len(urls):
            raise ValueError('Incomplete batch')
        for url,row in zip(urls,rows):
            if row['dealer']!=dealer or row['url']!=url or row['status'] not in ('failed','observed','unverified'):
                raise ValueError('Unexpected observation')
            if set(row)-set('dealer url observed_at status tiers delivery stock vat_verified title coin margin condition unit_price spots indicative_vat_price'.split()):
                raise ValueError('Unexpected field')
            validate_row(row,urls.index(url))
            stamp=datetime.fromisoformat(row['observed_at'])
            if not timedelta(0)<=now-stamp<=timedelta(minutes=20):
                raise ValueError('Expired observation')
        name=datetime.fromisoformat(rows[0]['observed_at']).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        path=folder/(name+'-'+dealer+'.json')
        raw=json.dumps(rows,sort_keys=True,allow_nan=False)
        if len(raw)>64000:
            raise ValueError('Oversized snapshot')
        if path.exists():
            if path.read_text()!=raw:
                raise ValueError('Conflicting snapshot')
        else:
            with path.open('x') as output:
                output.write(raw)
        print(path.as_posix())


if __name__=='__main__':
    if sys.argv[1:]==['collect']:
        data=asyncio.run(batch())
        print('data='+base64.b64encode(json.dumps(data,allow_nan=False).encode()).decode())
    elif sys.argv[1:]==['save']:
        save(json.loads(base64.b64decode(os.environ['BATCH'],validate=True)),Path('market-data'),datetime.now(timezone.utc))
    else:
        raise SystemExit('Expected collect or save')
