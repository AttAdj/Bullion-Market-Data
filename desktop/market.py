"""Public observations only. Unknown tax/delivery never treated as zero."""
import re,json,asyncio,sys,html,statistics
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin,urlparse
from targets import D
from collector import FINE,OZ
PRICE=r'£\s*([\d,]+\.\d{2})'
def num(s):return float(s.replace(',',''))
def prices(s):return [num(x) for x in re.findall(PRICE,s)]
def parse(dealer,r):
    url=r.get('requested_url',''); text=r.get('text',''); stamp=r.get('observed_at'); out=dict(dealer=dealer,url=url,observed_at=stamp,status='unverified',tiers=[],delivery=None,stock='unknown',vat_verified=False)
    if r.get('error') or r.get('http_status')!=200:return dict(out,status='failed')
    title=(r.get('headings') or [''])[0]; out['title']=title
    s=title.lower(); coin='sovereign' if 'sovereign' in s and not re.search('half|quarter|double',s) else 'quarter_britannia' if 'britannia' in s and 'gold' in s and re.search(r'1/4|quarter|¼|0\.25',s) else 'silver_britannia' if 'britannia' in s and 'silver' in s and re.search(r'1\s*oz|1 ounce',s) else None
    if not coin or re.search('proof|tube|box|set',s):return out
    out['coin']=coin; out['margin']='margin scheme' in s; out['condition']='pre-owned' if out['margin'] or '2010-2022' in s else 'new' if '2027' in s else 'unknown'
    head=text.split('Related Products')[0].split('Related products')[0]; stock=None; unit=None; vat=False; tiers=[]; spot={}
    for metal in ('gold','silver'):
        m=re.search(r'(?im)^'+metal+r'(?:\s*\(t oz\):|\s*Price)?\s*\n?\s*'+PRICE, text)
        if m:spot[metal]=num(m[1])
    if dealer=='baird':
        m=re.search(r'TOTAL PRICE\s*'+PRICE,head); unit=num(m[1]) if m else None; stock='in_stock' if re.search(r'\nIn stock\n',head) else 'unknown'; vat=coin!='silver_britannia'; tiers=[(int(q),num(v)) for q,v in re.findall(r'(?m)^(\d+)\+\s*\n'+PRICE,head)]
        if not vat and unit:out['indicative_vat_price']=round(unit*1.2,2)
    elif dealer in ('atkinsons','chards'):
        table='';
        for table in r.get('tables',[]):
            if 'QUANTITY' not in table.upper() or not re.search('PER ITEM|Each',table,re.I):continue
            for line in table.splitlines():
                m=re.match(r'\s*(\d+)\s*(?:\+| - \d+)?\t',line); pp=prices(line)
                if m and len(pp)>=(2 if dealer=='atkinsons' else 1):tiers.append((int(m[1]),pp[-2] if dealer=='atkinsons' else pp[-1]))
            if tiers:break
        unit=next((v for q,v in tiers if q==1),None)
        if dealer=='atkinsons':stock='out_of_stock' if 'Notify Me When Available' in head else 'in_stock' if 'Add To Basket' in head else 'unknown'; vat=('Each (Inc Vat)' in table if coin=='silver_britannia' else 'VAT Free' in head); out['delivery']=0 if 'Free fully insured delivery on all UK orders' in head else None
        else:stock='out_of_stock' if re.search(r'(?im)^OUT OF STOCK$',head) else 'in_stock' if re.search(r'(?im)^IN STOCK$',head) and 'ADD TO BASKET' in head else 'unknown'; vat=coin!='silver_britannia' or 'PER ITEM INC VAT' in table or (out['margin'] and '(Special Scheme)' in head)
    elif dealer=='bleyer':
        segment=head.split(title,1)[-1]; m=re.search(PRICE+r'\s*\((VAT Exempt|ex\. VAT|Margin Scheme inc\. VAT)\)',segment,re.I)
        if m and not re.search(r'From:\s*$',segment[:m.start()]):
            unit=num(m[1]); factor=1.2 if m[2].lower()=='ex. vat' else 1; unit=round(unit*factor,2); vat=True
            tiers=[(1,unit)]+[(int(q),round(num(v)*factor,2)) for q,v in re.findall(r'(?m)^(\d+)\s*(?:-\s*\d+|\+)\s*\t£[\d,.]+\t'+PRICE,segment)]
        m=re.search(r'(\d+) in stock',segment); stock='in_stock' if m and int(m[1])>0 else 'unknown'; out['stock_count']=int(m[1]) if m else None
        if unit and unit>20 and 'Free UK Delivery if you spend over £20' in head:out['delivery']=0
    out.update(unit_price=unit,vat_verified=vat,stock=stock,tiers=tiers,spots=spot,status='observed' if unit and vat and stock=='in_stock' and out['condition']!='unknown' else 'unverified')
    return out
async def collect(dealer):
    from playwright.async_api import async_playwright
    base,seeds=D[dealer]; seeds=seeds[:{'baird':3,'atkinsons':3,'chards':4,'bleyer':6}[dealer]]; rows=[]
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
                url=urljoin(base,seed); r=dict(requested_url=url,observed_at=datetime.now(timezone.utc).isoformat()); print(dealer,url,flush=True)
                try:
                    resp=await page.goto(url,wait_until='domcontentloaded',timeout=12000); r['http_status']=resp.status if resp else None
                    if r['http_status']!=200:raise RuntimeError('HTTP '+str(r['http_status']))
                    await page.wait_for_timeout(1000); r['text']=await page.locator('body').inner_text(timeout=5000); r['headings']=await page.locator('h1,h2').all_inner_texts(); r['tables']=await page.locator('table').all_inner_texts()
                    if re.search('verify you are human|access denied|just a moment|captcha',r['text'][:1000],re.I):raise RuntimeError('access restriction')
                except Exception as e:r['error']=str(e)
                rows.append(parse(dealer,r));
                if r.get('error'):break
        finally:await browser.close()
    return rows
if __name__=='__main__':
    dealer=sys.argv[1]; dest=Path(sys.argv[2]); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_text(json.dumps(asyncio.run(asyncio.wait_for(collect(dealer),150)),indent=2))
