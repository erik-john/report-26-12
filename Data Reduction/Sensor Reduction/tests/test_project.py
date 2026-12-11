import csv
import json
import math
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import time
import unittest
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from aggregator import WindowAggregator
from engine import WindowEngine, NS
from simulator import CurrentSimulator
from app import Session, Handler

class AggregatorTests(unittest.TestCase):
    def test_report_example(self):
        a=WindowAggregator(5)
        for x in [7.1,7.0,7.3,18.0,7.2]: a.add(x)
        r=a.finalize()
        self.assertAlmostEqual(r['mean'],9.32); self.assertEqual(r['min'],7)
        self.assertEqual(r['max'],18); self.assertEqual(r['quality'],'GOOD')
        self.assertAlmostEqual(r['std_dev'],math.sqrt(sum((x-9.32)**2 for x in [7.1,7,7.3,18,7.2])/5))
        self.assertEqual(a.count,0)
    def test_invalid(self):
        a=WindowAggregator(4)
        for x in [1,None,'bad',float('nan')]: a.add(x)
        r=a.finalize(); self.assertEqual(r['invalid_count'],3); self.assertEqual(r['mean'],1); self.assertEqual(r['quality'],'PARTIAL')
    def test_empty(self):
        r=WindowAggregator(100).finalize(); self.assertEqual(r['quality'],'BAD'); self.assertEqual(r['expected_samples'],100)

class EngineTests(unittest.TestCase):
    def test_boundary(self):
        e=WindowEngine(2,1)
        self.assertEqual(e.add(0,4),[]); self.assertEqual(e.add(NS//2,8),[])
        r=e.add(NS,20)[0]; self.assertEqual(r['mean'],6); self.assertEqual(r['quality'],'GOOD')
        self.assertEqual(e.agg.count,1)
        p=e.flush(NS+1)[0]; self.assertEqual(p['max'],20); self.assertTrue(p['partial_window']); self.assertEqual(p['quality'],'PARTIAL')
    def test_missing_window(self):
        e=WindowEngine(1,1); e.add(0,4)
        rows=e.advance(3*NS); self.assertEqual([r['quality'] for r in rows],['GOOD','BAD','BAD'])
    def test_out_of_order(self):
        e=WindowEngine(); e.add(10,1)
        with self.assertRaises(ValueError): e.add(9,1)
    def test_config(self):
        for rate,window in [(0,1),(1001,1),(100,0),(100,61),(True,1),(1.2,1)]:
            with self.assertRaises(ValueError): WindowEngine(rate,window)
    def test_peak(self):
        s=CurrentSimulator(); e=WindowEngine(); records=[]
        for n in range(800): records.extend(e.add(n*NS//100,s.sample(n/100)))
        records.extend(e.advance(8*NS)); self.assertEqual(len(records),8)
        self.assertGreater(records[6]['max'],19); self.assertLess(records[6]['mean'],15)
        self.assertTrue(all(r['sample_count']==100 for r in records))

class ApiTests(unittest.TestCase):
    def test_local_api_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Session(tmp); server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,session=s))
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def get(path):
                with urlopen(base+path,timeout=5) as r: return r.read()
            def post(path,payload):
                req=Request(base+path,json.dumps(payload).encode(),{'Content-Type':'application/json'},method='POST')
                with urlopen(req,timeout=5) as r: return json.load(r)
            try:
                self.assertIn(b'Time-Window Aggregation',get('/'))
                with self.assertRaises(HTTPError): post('/api/start',{'rate':0})
                self.assertTrue(post('/api/start',{'rate':20,'window':1})['ok'])
                deadline=time.monotonic()+4
                while time.monotonic()<deadline and not json.loads(get('/api/status'))['sent']: time.sleep(.03)
                post('/api/stop',{})
                status=json.loads(get('/api/status')); self.assertFalse(status['running']); self.assertFalse(status['error']); self.assertGreaterEqual(status['sent'],1)
                rows=[json.loads(line) for line in get('/export/jsonl').splitlines()]
                self.assertEqual(len(rows),status['sent']); self.assertEqual(rows[0]['sample_count'],20); self.assertEqual(rows[0]['quality'],'GOOD')
                self.assertEqual(len(list(csv.DictReader(get('/export/csv').decode().splitlines()))),len(rows))
                self.assertEqual(len(list(Path(tmp).glob('*.jsonl'))),1)
            finally:
                s.stop(); server.shutdown(); server.server_close(); thread.join()

if __name__=='__main__': unittest.main()
