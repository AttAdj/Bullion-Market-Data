"""Public-only integration tests. Never read account data or contact dealers."""
import base64
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
import app, public_job, monitoring


class PublicTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.url=next(iter(app.PRODUCTS))

    def test_published_fixture(self):
        batch=next(Path('../market-data').glob('20261212T182726Z-baird.json'))
        rows=app.decode(batch.read_bytes())
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        app.ingest(db,rows)
        app.ingest(db,rows)
        self.assertEqual(db.execute('SELECT count(*) FROM observations').fetchone()[0],len(rows))

    def test_no_private_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            for invalid in ({'private':[]},{'baird':[{'dealer':'baird','portfolio':0}]}):
                raw=base64.b64encode(json.dumps(invalid).encode())
                self.assertRaises(ValueError,public_job.publish,raw,Path(folder),self.now)
            self.assertFalse(list(Path(folder).iterdir()))

    def test_restricted(self):
        self.assertRaises(ValueError,public_job.extract,'baird',self.url,'Access denied',self.now.isoformat())

    def test_market_pipeline(self):
        body='<h1>2027 Full Gold Sovereign</h1><p>In stock</p><p>TOTAL PRICE £710.00</p><p>We buy per coin £640.00</p>'
        row,bid=public_job.extract('baird',self.url,body,self.now.isoformat())
        self.assertEqual(bid['gbp_per_coin'],640)
        encoded=base64.b64encode(json.dumps(dict(baird=[row],bids=[bid])).encode())
        with tempfile.TemporaryDirectory() as folder:
            public_job.publish(encoded,Path(folder),self.now)
            self.assertEqual(len(list(Path(folder).glob('*.json'))),2)

    def test_invalid_market_data(self):
        for data in (b'{"x":1,"x":2}',b'[NaN]'):
            self.assertRaises(ValueError,app.decode,data)
        self.assertRaises(ValueError,app.price,True)
        self.assertRaises(ValueError,app.price,float('inf'))
        self.assertRaises(ValueError,monitoring.validate,{},self.now)
