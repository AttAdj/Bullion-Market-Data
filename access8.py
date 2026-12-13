"""Fixed public pages only. No credentials, cookies, checkout or redirects."""
import urllib.request as request, urllib.error, urllib.robotparser, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
import time,json,re,html
from pathlib import Path

URLS={
  "baird": [
    "https://www.bairdmint.com/product/sovereign-coin-kciii-2027-uk",
    "https://www.bairdmint.com/product/14oz-gold-coin-britannia-king-charles-iii-2027-uk",
    "https://www.bairdmint.com/product/1oz-silver-coin-britannia-king-charles-iii-2027-uk",
    "https://www.bairdmint.com/faq",
    "https://www.bairdmint.com/delivery"
  ],
  "atkinsons": [
    "https://atkinsonsbullion.com/gold/gold-coins/gold-sovereign-coins/2027-uk-full-sovereign-gold-coin",
    "https://atkinsonsbullion.com/gold/gold-coins/1-4oz-gold-coins/2027-uk-britannia-1-4oz-gold-coin",
    "https://atkinsonsbullion.com/silver/silver-coins/1oz-silver-coins/2027-uk-britannia-1oz-silver-coin",
    "https://atkinsonsbullion.com/sell-to-us/bullion-silver-coins",
    "https://atkinsonsbullion.com/sell-to-us/gold/gold-coins/gold-sovereign-coins/pre-owned-full-sovereign-gold-coin-mixed-dates",
    "https://atkinsonsbullion.com/sell-to-us/gold/gold-coins/1-4oz-gold-coins/pre-owned-uk-britannia-1-4oz-gold-coin-mixed-dates",
    "https://atkinsonsbullion.com/sell-to-us/silver/silver-coins/1oz-silver-coins/pre-owned-uk-britannia-1oz-silver-coin-mixed-dates-vat-free"
  ],
  "chards": [
    "https://www.chards.co.uk/2027-uk-full-gold-sovereign-bullion-coin/22584",
    "https://www.chards.co.uk/2027-gold-britannia-quarter-oz-bullion-coin/23409",
    "https://www.chards.co.uk/2027-silver-britannia-1-oz-bullion-coin/22594",
    "https://www.chards.co.uk/silver-britannia-coin-minty/12651",
    "https://www.chards.co.uk/info/delivery-and-collections"
  ],
  "tavex": [
    "https://tavexbullion.co.uk/gold-silver-pricelist/",
    "https://tavexbullion.co.uk/gold/king-charles-iii-sovereign-great-britain/",
    "https://tavexbullion.co.uk/gold/1-4-oz-british-britannia-gold-coin/",
    "https://tavexbullion.co.uk/silver/1-oz-british-britannia-silver-coin-tavex-uk-london/",
    "https://tavexbullion.co.uk/delivery/",
    "https://tavexbullion.co.uk/faq/payments-frequently-asked-questions-tavex-faq/"
  ],
  "sharps-pixley": [
    "https://www.sharpspixley.com/buy-bullion/buy-silver/silver-coins/1oz-silver-coins/2027-1oz-silver-britannia-coin-king-charles-iii",
    "https://www.sharpspixley.com/buy-bullion/buy-gold/buy-coins/gold-sovereign-coins/2027-sovereign-gold-coin-king-charles-iii",
    "https://www.sharpspixley.com/buy-bullion/buy-gold/buy-coins/gold-britannia-coins/2026-14oz-britannia-gold-coin-king-charles-iii"
  ],
  "bullionbypost": [
    "https://www.bullionbypost.co.uk/gold-coins/full-sovereign-gold-coin/2027-gold-sovereign-coin/",
    "https://www.bullionbypost.co.uk/new-bullion-products/2027-britannia-range/2027-14oz-gold-britannia-coin/",
    "https://www.bullionbypost.co.uk/silver-coins/britannia-silver-ounce/2027-1oz-silver-britannia-coin/",
    "https://www.bullionbypost.co.uk/info/delivery-options/"
  ],
  "royal-mint": [
    "https://www.royalmint.com/britannia/bullion/britannia-coins/britannia-2027-1oz-silver-bullion-coin/",
    "https://www.royalmint.com/britannia/bullion/britannia-coins/britannia-2027-quarter-oz-gold-bullion-coin/",
    "https://www.royalmint.com/sovereign/bullion/ukb27svbo-the-sovereign-2027-gold-bullion-coin-in-blister/",
    "https://www.royalmint.com/help/delivery-and-returns/delivery-charges/"
  ],
  "bleyer": [
    "https://www.bleyerbullion.co.uk/shop/gold/gold-coins/uk-gold-coins/gold-sovereigns/full-gold-sovereign-2027/",
    "https://www.bleyerbullion.co.uk/shop/gold/gold-coins/uk-gold-coins/gold-britannia-coins/2027-gold-britannia-1-4oz-coin/",
    "https://www.bleyerbullion.co.uk/shop/silver/silver-coins/uk-silver-coins/silver-britannia-coins/2027-silver-britannia-1oz-coin/",
    "https://www.bleyerbullion.co.uk/shop/silver/silver-coins/uk-silver-coins/silver-britannia-coins/1oz-silver-britannia-coin-mixed-years/",
    "https://www.bleyerbullion.co.uk/shop/silver/1oz-mixed-year-silver-britannia-coin-1997-2012/",
    "https://www.bleyerbullion.co.uk/shop/silver/silver-coins/uk-silver-coins/silver-britannia-coins/1oz-silver-britannia-coin-2013-2024/"
  ]
}
AGENT='BullionMonitor/1.0'
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def retry_after(value):
    try:
        if value.isdecimal():return int(value)
        return max(0,int(parsedate_to_datetime(value).timestamp()-time.time())+1)
    except (ValueError,TypeError,OverflowError):return 0

def fetch(url):
    try:
        with request.build_opener(NoRedirect).open(request.Request(url,headers={'User-Agent':AGENT}),timeout=15) as response:
            raw=response.read(12000001)
            if len(raw)>12000000:return 'oversize','',0
            text=raw.decode('utf-8-sig','replace')
            if re.search(r'<title[^>]*>\s*(?:just a moment|access denied|attention required|verify you are human|pardon our interruption)|cf-chl-|challenge-platform/h/',text,re.I):
                return 'restricted','',0
            return 'ok',text,0
    except urllib.error.HTTPError as exc:
        code=exc.code
        return ('rate_limit' if code==429 else 'restricted' if code in (401,403,451) else 'missing' if code in (404,410) else 'redirect' if 300<=code<400 else 'network' if code>=500 or code==408 else 'http_error'),'',retry_after(exc.headers.get('Retry-After',''))
    except (OSError,TimeoutError):return 'network','',0

def policy(d):
    url=urllib.parse.urljoin(URLS[d][0],'/robots.txt')
    status,text,wait=fetch(url)
    if status=='missing':text='User-agent: *'
    elif status!='ok' or '<html' in text.lower():return ('policy_error' if status=='ok' else status),None,wait
    rules=urllib.robotparser.RobotFileParser()
    rules.parse(text.splitlines())
    return 'ok',rules,0

def delay(d,rules):
    rate=rules.request_rate(AGENT)
    return max(9 if d=='chards' else 3,rules.crawl_delay(AGENT) or 0,rate.seconds/rate.requests if rate and rate.requests else 0)

def rendered(url,rules):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(service_workers='block',locale='en-GB',user_agent=AGENT)
        counts={}
        def guard(route):
            req=route.request
            path=urllib.parse.urlsplit(req.url)
            pricing=req.method=='POST' and path.path=='/api/livepricing' and path.netloc=='atkinsonsbullion.com' and not path.query and req.resource_type in ('fetch','xhr')
            chards=path.netloc=='www.chards.co.uk'
            price_box=chards and path.path=='/_server-islands/ProductBuyBox'
            asset=chards and path.path.startswith('/_astro/') and req.resource_type in ('script','stylesheet')
            if ((req.method!='GET' and not pricing) or path.netloc!=urllib.parse.urlsplit(url).netloc or path.scheme!='https'
                or (not asset and not price_box and req.resource_type not in ('script','document','xhr','fetch')) or (req.resource_type=='document' and req.url!=url)
                or not rules.can_fetch(AGENT,req.url) or path.path.startswith('/eqcg/') or (not asset and re.search('basket|cart|checkout|account|register|auth|login|add.to|quantity=|alert|tracking|cookie|analytics',path.path if price_box else req.url,re.I))
                or sum(counts.values())>=(135 if chards else 18) or counts.get(path.path,0)>0 or counts.get('blocked')):
                return route.abort()
            counts[path.path]=1
            try:
                resp=route.fetch(max_redirects=0,timeout=10000)
                if pricing:print('public pricing response',resp.status,file=sys.stderr)
                if resp.status in (401,403,429,451):
                    counts['blocked']=resp.status
                    counts['wait']=retry_after(resp.headers.get('retry-after',''))
                if 300<=resp.status<400:return route.abort()
                return route.fulfill(response=resp)
            except Exception:return route.abort()
        page.route('**/*',guard)
        try:
            resp=page.goto(url,wait_until='domcontentloaded',timeout=18000)
            if resp and resp.status==200 and not counts.get('blocked'):
                page.wait_for_timeout(6500 if 'chards.co.uk' in url else 5000)
                if 'chards.co.uk' in url and not counts.get('blocked'):
                    more=page.locator('table').filter(has_text='Per Item').get_by_text('See More',exact=True)
                    if more.count()==1 and more.is_visible():
                        more.click(timeout=2500)
                        page.wait_for_timeout(500)
                if not counts.get('blocked'):
                    return 'ok',page.content(),0
            code=counts.get('blocked',resp.status if resp else 0)
            return ('rate_limit' if code==429 else 'restricted' if code in (401,403,451) else 'missing' if code in (404,410) else 'network'),'',counts.get('wait',0)
        finally:browser.close()
import hashlib,sys,os,base64,math
from decimal import Decimal

CODES={'baird':'gqs--','atkinsons':'gqs----','chards':'gqsm-','bleyer':'gqsmmm','tavex':'-gqs--','sharps-pixley':'sgq','royal-mint':'sqg-','bullionbypost':'gqs-'}
NAMES={'g':'sovereign','q':'quarter_britannia','s':'silver_britannia','m':'silver_britannia','-':'reference'}
def plain(raw):
    s=re.sub(r'(?is)<!--.*?-->|<(script|style|noscript|svg)\b.*?</\1>',' ',raw)
    return ' '.join(html.unescape(re.sub(r'(?s)<[^>]*>',' ',s)).split())

def amount(s):
    return float(str(s).replace(',','').replace(' ','').replace('£',''))

def check(condition):
    if not condition:raise ValueError('Unconfirmed field')

def label(pattern,s):
    m=re.search(pattern,s,re.I)
    return m[1] if m else None

def offer(t,url):
    items=[]
    for block in re.findall(r'(?is)<script[^>]+ld\+json[^>]*>(.*?)</script>',t):
        try: obj=json.loads(block)
        except ValueError:continue
        if isinstance(obj,dict) and obj.get('@type')=='Product' and isinstance(obj.get('offers'),dict):
            o=obj['offers']
            if urllib.parse.urljoin(url,o.get('url',''))==url and o.get('priceCurrency')=='GBP' and o.get('@type')=='Offer':
                items.append((obj['name'],o))
    check(len(items)==1)
    return items[0]

def product(d,i,t):
    url=URLS[d][i]
    k=CODES[d][i]
    s=plain(t)
    r=dict(evidence=hashlib.sha256(t.encode()).hexdigest(),stock='unknown',vat='unknown',tiers=[],basis='none')
    if k=='-':
        if d=='atkinsons' and 4<=i<=6:
            expected=['Full Sovereign Gold Coin','UK Britannia 1/4oz Gold Coin (2013 - Present)','UK Britannia 1oz Silver Coin (2013 - Present)'][i-4]
            check(plain(re.search(r'(?is)<h1\b.*?</h1>',t)[0])=='Sell '+expected+' - Mixed Dates')
            fields=re.findall(r'(?is)<input\b[^>]*name="txtQuantity"[^>]*>',t)
            check(len(fields)==1 and all(k+'="1"' in fields[0] for k in ('min','value')))
            prices=re.findall(r'Quantity - \+ We pay £([\d,]+\.\d\d) Add To Package',s)
            check(len(prices)==1 and 'js-product-error-alert is-hidden' in t)
            r.update(basis='mixed_bid',bid=amount(prices[0]),bid_min=1)
        if d=='tavex' and 'There is no VAT payable on gold products in the UK' in s:r['basis']='gold_vat'
        if d=='tavex' and 'Parcels will be charged at £5 each' in s and 'no more than £10,000 each' in s:
            r['basis']='parcel'
        if d=='royal-mint' and 'Precious Metals Delivery Charge UK Standard UK Standard Under £250.00 £3.99 Free Over £250.00 £9.00 Free' in s:r['basis']='uk_metals'
        if d=='chards' and 'starting at £3.50' in s:r['basis']='from_350'
        return r
    if d in ('chards','royal-mint'):title,o=offer(t,url)
    else:title=plain(re.search(r'(?is)<h1\b.*?</h1>',t)[0])
    check(re.search({'g':'sovereign','q':r'1/4|quarter|0\.25|¼','m':'britannia','s':'britannia'}[k],title,re.I))
    check(not re.search(r'proof|multipack|tube|\bset\b|half sovereign|double sovereign',title,re.I))
    if k in 'sm':check('silver' in title.lower() and re.search(r'\b1\s*oz\b',title,re.I))
    if k=='q':check('gold' in title.lower() and 'britannia' in title.lower())
    if k!='m':check(('2026' if d=='sharps-pixley' and i==2 else '2027') in title)
    if d=='tavex':
        p=s.index('We sell We buy Spread')
        head=s[max(0,p-350):p]
        check(title in head)
        r['stock']='preorder' if 'Preorder' in head else 'in_stock' if 'In Stock' in head else 'unknown'
        seg=s[p:].split('Weight',1)[0][:480]
        rows=re.findall(r'(\d+)(?:-\d+|\+) £([\d,.]+) £([\d,.]+) [\d.]+%',seg)
        check(rows and rows[0][0]=='1')
        r.update(basis='paired',tiers=[[int(q),amount(a)] for q,a,b in rows],bid=amount(rows[0][2]),bid_min=1)
        match=re.search(r'Quantity Price( \(Incl\. VAT\))? £([\d,.]+)',s[p:p+550])
        check(match and amount(match[2])==r['tiers'][0][1])
        if match[1]:r['vat']='inclusive'
        r['bid_tiers']=[[int(q),amount(b)] for q,a,b in rows]
        r['breaks']=[[int(a),int(b or 100000)] for a,b in re.findall(r'(\d+)(?:-(\d+)|\+) £',seg)]
        if 'Delivery Costs From: £5.00' in s:r['shipping_from']=5
    elif d in ('chards','royal-mint'):
        r.update(basis='schema_offer',offer=amount(o['price']),stock={'InStock':'in_stock','OutOfStock':'out_of_stock','PreOrder':'preorder'}.get(o.get('availability','').split('/')[-1],'unknown'))
        if d=='royal-mint':
            raw=html.unescape(t)
            def array(key):
                check(raw.count(key)==1)
                return json.JSONDecoder().raw_decode(raw.split(key,1)[1])[0]
            prices=array('"pricing":')
            check(prices==array('"BuyPremiumQuantityBreaks":') and prices[0]['Quantity']==1)
            for entry in prices:
                v=entry['PriceString']
                check(re.fullmatch('£[0-9,]+[.][0-9]{2}',v) and abs(amount(v)-entry['Price'])<=0.00501)
                r['tiers'].append([entry['Quantity'],amount(v)])
            check(r['offer']==r['tiers'][-1][1])
            r['basis']='mint_breaks'
            if '"showExcludeVat":true' in raw and k=='s':r['vat']='exclusive'
            if '"showExcludeVat":false' in raw and k in 'gq':r['vat']='inclusive'
        if d=='chards':
            rate=o.get('shippingDetails',{}).get('shippingRate',{})
            if rate.get('currency')=='GBP':r['shipping_quote']=amount(rate['value'])
            tag=next(tag for tag in re.findall('<astro-island [^>]*>',t) if 'ProductInformation.' in tag)
            info=json.loads(html.unescape(re.search('props="([^"]+)',tag)[1]))['product'][1]
            if info['estimated_uk_delivery'][1]==r.get('shipping_quote'):r['shipping_estimate']=r.pop('shipping_quote')
            if info['price'][1]['prefix'][1]=='from':r['basis']='from_offer'
            if 'Investment gold products are VAT-free, while silver products include VAT' in s:
                r['vat']='exempt' if k in 'gq' else 'inclusive'
            if k=='m' and 'through the VAT Special Scheme' in s and 'pay VAT only on their profit margin' in s:r['vat']='margin'
            tables=[table for table in re.findall(r'(?is)<table\b.*?</table>',t) if re.search('Quantity Premium . Per Item',plain(table),re.I)]
            if len(tables)==1:
                lines=[plain(line) for line in re.findall('(?is)<tr.*?</tr>',tables[0])]
                if k=='s':check(lines[0].upper().endswith('PER ITEM EX VAT PER ITEM INC VAT'))
                for line in lines[1:]:
                    if line.lower().startswith('see '):continue
                    match=re.fullmatch(r'(\d+)\+ (?:£[\d,.]+|[\d.]+%) (?:£([\d,]+\.\d\d) )?£([\d,]+\.\d\d)',line)
                    check(match)
                    q=int(match[1])
                    r['tiers'].append([q,amount(match[3])])
                    if q==1 and match[2] and k=='s':r['net']=amount(match[2])
                check(r['tiers'] and r['tiers'][0][0]==1)
                box=s.split('Price and Premium Information Table',1)[-1][:1200]
                check('£'+format(r['tiers'][0][1],',.2f') in box.split(lines[-1],1)[-1])
                check(('Notify Me When Available' in box and r['stock']=='out_of_stock') or ('Add to Basket' in box and r['stock']=='in_stock'))
                r['basis']='chards_each'
    elif d=='baird':
        m=re.search(r'Total price £([\d, ]+\.\s*\d\d) (In stock|Out of stock)',s,re.I)
        check(m)
        pairs=[[int(q),amount(v)] for q,v in re.findall(r'(\d+)\+ £([\d,]+\.\d\d)',s[m.end():m.end()+240])]
        check(pairs and pairs[0]==[1,amount(m[1])])
        r.update(basis='total_and_one',tiers=pairs,stock=m[2].lower().replace(' ','_'))
        p=t.index('{"stockCode"')
        info=json.JSONDecoder().raw_decode(t[p:])[0]
        check(info['name']==title and info['isInStock']==(r['stock']=='in_stock'))
        gbp=[item for item in info['prices'] if item['currency']=='GBP' and str(item['productId'])==info['id']]
        check(len(gbp)==1)
        bands=gbp[0]['priceRanges']
        check([[a['minQty'],a['buyPrice']] for a in bands]==pairs)
        key=re.escape('"id":"'+info['id']+'","name":"'+title+'"')
        taxes=set(re.findall(r'"isVATable":(true|false),"fineness":[\d.]+,'+key,t))
        check(len(taxes)==1)
        schema=json.loads(re.search(r'(?is)<script[^>]+ld\+json[^>]*>(.*?)</script>',t)[1])
        o=schema['offers']
        check(schema['name']==title and o['priceCurrency']=='GBP' and o['url']==url.replace('www.baird','baird'))
        r.update(purity=round(1000*info['fineness'],4),offer=amount(o['price']),breaks=[[a['minQty'],a['maxQty']] for a in bands])
        if 0<bands[0]['sellPrice']<pairs[0][1]:r['sell_candidate']=bands[0]['sellPrice']
        if taxes=={'false'} and r['offer']==pairs[0][1] and k in 'gq':r['vat']='exempt'
        elif taxes=={'true'} and k=='s' and (Decimal(str(pairs[0][1]))*Decimal('1.20')).quantize(Decimal('0.01'))==Decimal(str(r['offer'])):
            r.update(vat='conflict',net_candidate=pairs[0][1],gross_candidate=r['offer'])
    elif d=='bleyer':
        m=re.search(re.escape(title)+r' (In stock|Out of stock)(?: \( (\d+) \))? (From: )?£ ([\d,.]+) \((VAT Exempt|ex\. VAT|Margin Scheme inc\. VAT)\)',s)
        check(m)
        r.update(stock=m[1].lower().replace(' ','_'),vat={'VAT Exempt':'exempt','ex. VAT':'exclusive','Margin Scheme inc. VAT':'margin'}[m[5]])
        if m[2]:r['available']=int(m[2])
        if m[3]:
            r.update(basis='year_choices',variants=[[int(y),int(q),amount(a)] for q,y,a in re.findall(r'(\d+) (20\d\d|19\d\d) £ ([\d,.]+)',s.split('Thumbnail Stock Year Total Quantity')[-1][:900])])
            if r['variants']:
                r['available']=sum(v[1] for v in r['variants'])
                r['stock']='in_stock' if r['available'] else 'out_of_stock'
        else:
            r.update(basis='stock_label',tiers=[[1,amount(m[4])]])
            if 'Quantity Discount Price' in s:
                r['tiers']+=[[int(q),amount(v)] for q,v in re.findall(r'(\d+) (?:- \d+|\+) £ [\d,.]+ £ ([\d,.]+)',s.split('Quantity Discount Price')[1][:440]) if int(q)>1]
        if r['tiers']:r['breaks']=[[1,1]]+[[int(a),int(b or 100000)] for a,b in re.findall(r'(\d+) (?:- (\d+)|\+) £',s.split('Quantity Discount Price')[-1][:440])] if 'Quantity Discount Price' in s else [[1,1]]
        if 'Free UK Delivery if you spend over £20' in s:r['free_over']=20
    elif d=='sharps-pixley':
        r['stock']='out_of_stock' if 'Status Out of Stock' in s else 'in_stock' if 'Status Currently in stock' in s else 'unknown'
        if 'Delivery Free' in s:r['delivery']=0
        if 'VAT Free Yes' in s:r['vat']='exempt'
        m=re.search(r'([\d,]+\.\d\d)(?: inc VAT ([\d,]+\.\d\d) ex VAT)? Add to basket PREMIUM:',s)
        if m:
            r.update(basis='basket_label',tiers=[[1,amount(m[1])]])
            if m[2]:r.update(net=amount(m[2]),vat='inclusive')
    elif d=='bullionbypost':
        tables=[plain(x) for x in re.findall(r'(?is)<table\b.*?</table>',t) if re.search(r'QTY Net Per Unit VAT Per Unit Gross Per Unit',plain(x),re.I)]
        if len(tables)==1:
            for q,net,tax,gross in re.findall(r'(\d+)\+ £([\d,]+\.\d\d) £([\d,]+\.\d\d) £([\d,]+\.\d\d)',tables[0]):
                check(round(amount(net)+amount(tax),2)==amount(gross))
                r['tiers'].append([int(q),amount(gross)])
                if q=='1':r.update(net=amount(net),vat='inclusive',basis='each')
            if 'Stock: In Stock' in s:r['stock']='in_stock'
            if 'Buy Free Delivery' in s:r['delivery']=0
    elif d=='atkinsons':
        if 'Free fully insured delivery on all UK orders' in s:r['delivery']=0
        if 'Notify Me When Available' in s:r['stock']='out_of_stock'
        elif 'Add To Basket' in s:r['stock']='in_stock'
        for table in re.findall(r'(?is)<table\b.*?</table>',t):
            cells=[[plain(x) for x in re.findall(r'(?is)<t[hd]\b.*?</t[hd]>',line)] for line in re.findall(r'(?is)<tr\b.*?</tr>',table)]
            for j,fields in enumerate(cells):
                wanted='each (inc vat)' if k=='s' else 'each'
                headers=[f.lower() for f in fields]
                if not headers or headers[0]!='quantity' or headers.count(wanted)!=1:continue
                col=headers.index(wanted)
                for row in cells[j+1:]:
                    if len(row)<=col:continue
                    q=re.fullmatch(r'(\d+)(?: - \d+| ?\+)?',row[0])
                    v=re.fullmatch(r'£\s*([\d,]+\.\d\d)',row[col])
                    if q and v:
                        lo=int(q[1])
                        r['tiers'].append([lo,amount(v[1])])
                        hi=100000 if '+' in row[0] else int(row[0].split()[-1])
                        r.setdefault('breaks',[]).append([lo,hi])
                        if lo==1 and k=='s' and 'each (excl vat)' in headers:
                            r['net']=amount(row[headers.index('each (excl vat)')])
                if r['tiers']:
                    r['basis']='each'
                    if k=='s':r['vat']='inclusive'
                    elif 'VAT Free Gold' in s:r['vat']='exempt'
                    break
            if r['tiers']:break
    for key,pattern in [('fine_g',r'(?:Fine Weight \(grams\)|Pure metal content \(grams\)|(?:Gold|Silver) weight in grams|Fine Content) ([0-9]+(?:\.[0-9]+)?)\b'),('fine_oz',r'(?:weight (?:in troy ounces|troy ounces|\(troy oz\))|Pure Metal Content) ([0-9]+(?:\.[0-9]+)?)'),('purity',r'(?:Fineness(?:/Carat)?|Purity) ([0-9]+(?:\.[0-9]+)?)\b')]:
        v=label(pattern,s)
        if v and 0<float(v)<=1000:r[key]=float(v)
    if 'fine_g' not in r:
        v=label(r'contains? ([0-9.]+) (?:grams of|g of)',s)
        if v and d=='bleyer':r['fine_g']=float(v)
    if 'purity' in r and r['purity']<1:r['purity']=round(1000*r['purity'],5)
    if r['tiers'] and r['tiers'][0][0]==1:
        r['unit']=r['tiers'][0][1]
        if r['vat']=='exclusive':r['net']=r['unit']
        if r['vat'] in ('inclusive','margin','exempt'):r['gross']=r['unit']
        if r.get('bid'):r['spread']=round(r['unit']-r['bid'],2)
    return r

def delivered(row,qty):
    check(type(qty)==int and 0<qty<=100000)
    if row.get('stock')!='in_stock' or row.get('available',qty)<qty or 'gross' not in row:return None
    if qty>1 and (not row.get('breaks') or not any(lo<=qty<=hi for lo,hi in row['breaks'])):return None
    each=next((price for minimum,price in reversed(row['tiers']) if qty>=minimum),None)
    if each is None:return None
    total=Decimal(str(each))*qty
    fee=row.get('delivery')
    if 'free_over' in row and total>row['free_over']:fee=0
    if row.get('parcel') and total<50000 and qty<=200:
        fee=5*math.ceil(total/10000)
    if fee is None:return None
    return float(total+Decimal(str(fee)))

def backoff(status,n,wait=0):
    hours={'rate_limit':6,'restricted':24,'missing':24,'disallowed':24,'network':1,'extraction':1,'policy_error':6,'redirect':12}.get(status,1)
    return max(wait,min(7*86400,hours*3600*2**min(n,6)))

def collect_one(d,prev,now):
    if prev.get('next',0)>now:return None
    status,rules,wait=policy(d)
    rows=[]
    if rules:
        pause=delay(d,rules)
        if pause>45:status='policy_error'
        else:
            for i,url in enumerate(URLS[d]):
                if not rules.can_fetch(AGENT,url):
                    rows.append(dict(index=i,status='disallowed',at=int(time.time())))
                    continue
                time.sleep(pause)
                try:
                    status,t,wait=rendered(url,rules) if (d=='atkinsons' and i!=3) or (d=='chards' and i<4) else fetch(url)
                except Exception:status,t,wait='network','',0
                row=dict(index=i,status=status,at=int(time.time()))
                if status=='ok':
                    if re.search(r'(?i)verify you are human|access denied|just a moment|captcha required',plain(t)[:1300]):
                        row['status']=status='restricted'
                    else:
                        try:
                            data=product(d,i,t)
                            if CODES[d][i]=='-':row['status']='reference'
                            elif data['basis']=='none' and data['stock']!='out_of_stock':row['status']='extraction'
                            validate_row(dict(row,**data))
                            row.update(data)
                        except Exception:row['status']='extraction'
                rows.append(row)
                if status not in ('ok','missing','redirect'):break
    if status in ('ok','missing','redirect'):
        status=next((r['status'] for r in rows if r['status'] not in ('ok','reference')),'ok')
    n=0 if status=='ok' else (prev.get('failures',0) if status==prev.get('status') else 0)+1
    # Keep working products hourly when one listing fails.
    partial=any(r['status']=='ok' for r in rows) and status in ('missing','extraction','redirect','disallowed')
    seconds=backoff(status,max(0,n-1),wait) if not partial else 3600
    if status=='ok':seconds=3600
    if status in ('restricted','rate_limit'):seconds=max(seconds,wait)
    if d=='tavex' and any(r.get('basis')=='gold_vat' for r in rows):
        for row in rows:
            if row['index'] in (1,2) and row.get('basis')=='paired':
                row.update(vat='exempt',gross=row['unit'])
    if d=='tavex' and any(r.get('basis')=='parcel' for r in rows):
        for row in rows:
            if row.get('shipping_from')==5:row['parcel']=True
    if d=='royal-mint' and any(r.get('basis')=='uk_metals' for r in rows):
        for row in rows:
            if 'offer' in row:row['delivery']=0
    for row in rows:
        if row.get('gross'):
            cost=delivered(row,1)
            if cost is not None:row['delivered']=cost
    return dict(status=status,failures=n,next=now+seconds,rows=rows)

def collect(folder):
    now=int(time.time())
    state=folder/'retry.json'
    prior=json.loads(state.read_bytes()) if state.exists() else {}
    with ThreadPoolExecutor(4) as pool:
        jobs={d:pool.submit(collect_one,d,prior.get(d,{}),now) for d in URLS}
        return dict(stamp=now,dealers={d:job.result() for d,job in jobs.items() if job.result() is not None})

STATUSES='ok reference network extraction rate_limit restricted disallowed policy_error missing redirect oversize http_error'.split()
def validate_row(row):
    check(row['status'] in STATUSES)
    for key,v in row.items():
        if key=='status':continue
        if key=='basis':check(v in 'none chards_each mixed_bid mint_breaks gold_vat parcel uk_metals from_350 paired schema_offer from_offer total_and_one stock_label year_choices basket_label each'.split())
        elif key=='stock':check(v in ['unknown','preorder','in_stock','out_of_stock'])
        elif key=='vat':check(v in ['unknown','conflict','inclusive','exclusive','exempt','margin'])
        elif key=='evidence':check(re.fullmatch('[a-f0-9]{64}',v))
        elif key=='parcel':check(v is True)
        elif key in ('tiers','variants','bid_tiers','breaks'):
            check(type(v)==list and len(v)<=64)
            for pair in v:
                check(type(pair)==list and len(pair)==(3 if key=='variants' else 2))
                check(all(type(x) in (float,int) and 0<=x<=10000000 for x in pair))
                check(type(pair[0])==int and pair[0]>0 and pair[-1]>0)
            if key=='tiers':check([x[0] for x in v]==sorted(set(x[0] for x in v)))
        elif key in ('index','at'):check(type(v)==int)
        else:
            check(key in 'net_candidate gross_candidate sell_candidate fine_g fine_oz purity shipping_estimate shipping_quote shipping_from available free_over delivery bid bid_min net gross unit spread offer delivered'.split())
            check(type(v) in (int,float) and 0<=v<=10000000)
    if 'unit' in row:check(row['tiers'][0]==[1,row['unit']] and row['unit']>0)
    if 'gross' in row:check(row['gross']==row['unit'] and row['vat'] in ('inclusive','exempt','margin'))
    if 'delivered' in row:check(delivered(row,1)==row['delivered'])

def legacy(d,row):
    i=row['index']
    k=CODES[d][i]
    if k=='-' or d not in ('baird','atkinsons','chards','bleyer') or (d=='bleyer' and not i):return None
    title={'g':'Full Gold Sovereign','q':'Quarter Gold Britannia','s':'1oz Silver Britannia','m':'1oz Silver Britannia'}[k]
    margin=row.get('vat')=='margin'
    stock=row.get('stock','unknown')
    price=row.get('gross')
    verified=bool(price and (k!='m' or margin))
    status='observed' if verified and stock=='in_stock' else 'unverified' if row['status']=='ok' else 'failed'
    return dict(dealer=d,url=URLS[d][i],observed_at=datetime.fromtimestamp(row['at'],timezone.utc).isoformat(),
                title=title+(' (Margin Scheme)' if margin else ''),coin=NAMES[k],stock=stock,stock_count=row.get('available'),
                condition='pre-owned' if k=='m' else 'new',vat_verified=verified,margin=margin,status=status,
                unit_price=price,tiers=row['tiers'] if price else [],delivery=row.get('delivery') if 'delivered' not in row else round(row['delivered']-price,2))

def save(batch,root):
    folder=root/'dealer-evidence'
    folder.mkdir(exist_ok=True)
    market=root/'market-data'
    market.mkdir(exist_ok=True)
    path=folder/'retry.json'
    prior=json.loads(path.read_bytes()) if path.exists() else {}
    now=int(time.time())
    stamp=batch['stamp']
    check(set(batch)=={'stamp','dealers'} and type(stamp)==int and now-1200<=stamp<=now)
    if not batch['dealers']:return
    name=datetime.fromtimestamp(stamp,timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    files={}
    for d,record in batch['dealers'].items():
        check(d in URLS and set(record)=={'status','failures','next','rows'} and record['status'] in STATUSES)
        check(type(record['failures'])==int and type(record['next'])==int and record['next']>=stamp)
        prior[d]={k:v for k,v in record.items() if k!='rows'}
        outputs=[]
        for i,r in enumerate(record['rows']):
            check(i==r['index'] and stamp<=r['at']<=now)
            validate_row(r)
            item=legacy(d,r)
            if item:outputs.append(item)
            r['url']=URLS[d][i]
        if outputs:files[market/(name+'-'+d+'.json')]=outputs
    files[folder/(name+'.json')]=batch
    for f,obj in files.items():
        raw=json.dumps(obj,sort_keys=True,allow_nan=False)
        if f.exists():check(f.read_text()==raw)
        else:
            with f.open('x') as out:out.write(raw)
        print(f.as_posix())
    tmp=folder/'retry.tmp'
    tmp.write_text(json.dumps(prior,sort_keys=True))
    tmp.replace(path)
    print(path.as_posix())

if __name__=='__main__':
    if sys.argv[1:]==['due']:
        state=Path('dealer-evidence/retry.json')
        prior=json.loads(state.read_bytes()) if state.exists() else {}
        print('due='+('yes' if any(prior.get(d,{}).get('next',0)<=time.time() for d in URLS) else 'no'))
    elif sys.argv[1:]==['collect']:
        data=collect(Path('dealer-evidence'))
        print('data='+base64.b64encode(json.dumps(data,allow_nan=False).encode()).decode())
    elif sys.argv[1:]==['save']:
        save(json.loads(base64.b64decode(os.environ['BATCH'],validate=True)),Path('.'))
    else:raise SystemExit('Expected collect or save')
