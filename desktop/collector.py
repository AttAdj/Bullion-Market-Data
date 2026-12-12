"""Shared bullion units and historical offer calculations."""

DEALERS = {
 'Baird': 'https://www.bairdmint.com/', 'Atkinsons':'https://atkinsonsbullion.com/',
 'Chards':'https://www.chards.co.uk/', 'Tavex':'https://tavexbullion.co.uk/gold-silver-pricelist/',
 'Sharps Pixley':'https://www.sharpspixley.com/', 'Bleyer':'https://www.bleyerbullion.co.uk/',
 'BullionByPost':'https://www.bullionbypost.co.uk/', 'Royal Mint':'https://www.royalmint.com/invest/' }
HISTORY = {'gold':'https://www.exchangerates.org.uk/commodities/XAU-GBP-history.html','silver':'https://www.exchangerates.org.uk/commodities/XAG-GBP-history.html'}
OZ=31.1034768
FINE={'sovereign':7.3218,'quarter_britannia':OZ/4,'silver_britannia':OZ}

def evaluate(r):
    required=('dealer','url','coin','quantity','unit_price','delivery','spot_gbp_oz','evidence','observed_at')
    missing=[k for k in required if r.get(k) is None or r.get(k)=='']
    if missing: return {'status':'INSUFFICIENT DATA','missing':missing}
    if not all(r.get(k) is True for k in ('fresh_verified','vat_included','quantity_verified','condition_verified')) or r.get('stock')!='in_stock':
        return {'status':'UNVERIFIED'}
    q,p,d,s=(r[k] for k in ('quantity','unit_price','delivery','spot_gbp_oz'))
    if (type(q) is not int or not 1<=q<=1000000 or r['coin'] not in FINE
        or any(type(x) not in (float,int) or not 0<=x<=10000000 for x in (p,d,s))
        or not p or not s): raise ValueError('Invalid price or quantity')
    grams=q*FINE[r['coin']]; total=q*p+d; melt=grams*s/OZ
    premium=round(total/melt-1,12)
    rates=(.25,.30,.35) if r['coin']=='silver_britannia' else (.03,.05,.06)
    b=r.get('buyback_per_coin') if r.get('buyback_verified') is True else None
    return {'status':'VERIFIED INPUTS','total':round(total,2),'premium_pct':round(premium*100,3),'fine_grams':grams,'cost_per_gram':round(total/grams,2),'thresholds':[round(melt*(1+x),2) for x in rates], 'deal_band':'excellent' if premium<rates[0] else 'good' if premium<=rates[1] else 'consider waiting' if premium<=rates[2] else 'skip this deal','round_trip_loss_pct':round(100*(1-q*b/total),3) if b and b>0 else None,'break_even_growth_pct':round(100*(total/(q*b)-1),3) if b and b>0 else None}
