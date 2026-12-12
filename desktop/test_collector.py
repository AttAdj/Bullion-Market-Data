import unittest
from collector import evaluate
class Tests(unittest.TestCase):
    def test_missing(self): self.assertEqual(evaluate({})['status'],'INSUFFICIENT DATA')
    def test_offer(self):
        r=dict(dealer='Synthetic',url='https://example.com',coin='silver_britannia',quantity=2,unit_price=40,delivery=5,spot_gbp_oz=35,evidence='synthetic fixture',observed_at='2026-12-10T12:00:00Z',fresh_verified=True,vat_included=True,quantity_verified=True,condition_verified=True,stock='in_stock',buyback_per_coin=34,buyback_verified=True)
        a=evaluate(r); self.assertEqual(a['total'],85); self.assertEqual(a['deal_band'],'excellent'); self.assertEqual(a['round_trip_loss_pct'],20); self.assertEqual(a['break_even_growth_pct'],25)
        r['stock']='preorder'; self.assertEqual(evaluate(r)['status'],'UNVERIFIED')
if __name__=='__main__': unittest.main()
