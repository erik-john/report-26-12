import csv
import json
import math
import tempfile
import threading
import time
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from app import Session,Handler,plot_points
from engine import PeakHoldEngine,NS
from sensors import configuration,PROFILES
from simulator import SensorSimulator

class AlgorithmTests(unittest.TestCase):
    def make(self,**kw):
        return PeakHoldEngine(configuration('current',rate=1,**({'send_interval':1}|kw)))
    def test_peak_hold_across_windows(self):
        e=self.make(); e.add(0,20)
        a=e.advance(NS)[0]; self.assertEqual(a['value'],20)
        e.add(NS,19); b=e.advance(2*NS)[0]
        self.assertEqual((b['value'],b['window_max'],b['held_from_previous_window']),(20,19,True))
        self.assertEqual(b['reference_timestamp_ns'],0)
        e.add(2*NS,21); self.assertEqual(e.advance(3*NS)[0]['value'],21)
    def test_upper_immediate(self):
        e=self.make();e.add(0,20);e.advance(NS)
        a=e.add(NS,28)[0];self.assertEqual((a['type'],a['value'],a['normal_reference'],a['timestamp_ns']),('UPPER_EXCEPTION',28,20,NS))
        self.assertEqual(e.advance(2*NS),[]);self.assertEqual(e.reference,20)
    def test_lower_immediate(self):
        e=self.make();e.add(0,20);e.advance(NS)
        a=e.add(NS,14)[0];self.assertEqual((a['type'],a['value'],a['normal_reference']),('LOWER_EXCEPTION',14,20))
        self.assertEqual(e.advance(2*NS),[])
    def test_inclusive_limits(self):
        for x in (18,21):
            e=self.make();self.assertEqual(e.add(0,x),[]);self.assertEqual(e.advance(NS)[0]['value'],x)
    def test_both_exceptions_and_normal_in_same_window(self):
        e=PeakHoldEngine(configuration('current',rate=4,send_interval=1));e.add(0,20)
        self.assertEqual(e.add(NS//4,28)[0]['type'],'UPPER_EXCEPTION')
        self.assertEqual(e.add(NS//2,14)[0]['type'],'LOWER_EXCEPTION')
        e.add(3*NS//4,21);self.assertEqual(e.advance(NS)[0]['value'],21);self.assertEqual(e.reference,21)
    def test_repeated_every_sample(self):
        e=self.make();self.assertEqual(len(e.add(0,28)),1);self.assertEqual(len(e.add(1,28)),1)
    def test_entry_extreme(self):
        e=self.make(policy='entry_extreme');self.assertEqual(e.add(0,28)[0]['reason'],'ENTRY')
        self.assertEqual(e.add(1,28),[]);self.assertEqual(e.add(2,27),[])
        self.assertEqual(e.add(3,29)[0]['reason'],'NEW_EXTREME')
        self.assertEqual(e.add(4,14)[0]['reason'],'ENTRY');self.assertEqual(e.add(5,13)[0]['reason'],'NEW_EXTREME')
        e.add(6,20);self.assertEqual(e.add(7,28)[0]['reason'],'ENTRY')
    def test_continuing_exception_next_window(self):
        e=self.make(policy='entry_extreme');e.add(0,28);self.assertEqual(e.advance(NS),[])
        self.assertEqual(e.add(NS,27),[]);self.assertEqual(e.advance(2*NS),[])
    def test_disable_both(self):
        e=PeakHoldEngine(configuration('current',rate=3,send_interval=1,enable_lower=False,enable_upper=False));e.add(0,20)
        self.assertEqual(e.add(NS//3,28),[]);self.assertEqual(e.add(2*NS//3,14),[])
        self.assertEqual(e.advance(NS)[0]['value'],20)
    def test_disable_independent(self):
        e=self.make(enable_lower=False);self.assertEqual(e.add(0,14),[]);self.assertIsNone(e.reference)
        self.assertEqual(e.add(1,28)[0]['type'],'UPPER_EXCEPTION')
    def test_empty_window_and_reference_preserved(self):
        e=self.make();e.add(0,20);e.advance(NS);a=e.advance(2*NS)[0]
        self.assertEqual(a['type'],'DATA_UNAVAILABLE');self.assertIsNone(a['value']);self.assertEqual(e.reference,20)
    def test_invalid_values(self):
        for x in (None,float('nan'),float('inf'),'20',True):
            e=self.make();self.assertEqual(e.add(0,x),[]);self.assertEqual(e.advance(NS)[0]['type'],'DATA_UNAVAILABLE')
    def test_incomplete_window(self):
        e=PeakHoldEngine(configuration('current',rate=2,send_interval=1));e.add(0,20);out=e.advance(NS)
        self.assertEqual([x['type'] for x in out],['DATA_QUALITY','NORMAL']);self.assertEqual(out[-1]['quality'],'PARTIAL')
    def test_manual_reset(self):
        e=self.make();e.add(0,20);e.advance(NS);e.reset_reference();self.assertIsNone(e.reference)
        e.add(NS,19);self.assertEqual(e.advance(2*NS)[0]['value'],19)
    def test_reset_keeps_exception_flag(self):
        e=PeakHoldEngine(configuration('current',rate=3,send_interval=1));e.add(0,20);e.add(1,28);e.reset_reference();e.add(2,19)
        self.assertEqual(e.advance(NS)[0]['value'],19);self.assertEqual(e.reference,19)
    def test_boundary(self):
        e=self.make();e.add(0,20);a=e.add(NS,28)
        self.assertEqual([x['type'] for x in a],['NORMAL','UPPER_EXCEPTION']);self.assertEqual(a[1]['window_start_ns'],NS)
    def test_partial_stop(self):
        e=self.make();e.add(0,20);self.assertEqual(e.flush(NS//2),[])
    def test_bad_time(self):
        e=self.make();e.add(2,20)
        with self.assertRaises(ValueError): e.add(1,20)
    def test_configuration(self):
        for kw in ({'lower':22},{'lower':float('nan')},{'rate':0},{'window':1.5},{'enable_lower':'false'},{'policy':'bad'}):
            with self.assertRaises(ValueError): configuration('current',**kw)
    def test_all_sensor_profiles(self):
        for sensor,p in PROFILES.items():
            with self.subTest(sensor=sensor):
                c=configuration(sensor,rate=1,window=1,send_interval=1);e=PeakHoldEngine(c);sim=SensorSimulator(sensor)
                types=[]
                for i in range(12): types.extend(x['type'] for x in e.add(i*NS,sim.sample(i)))
                types.extend(x['type'] for x in e.advance(12*NS))
                self.assertTrue({'NORMAL','UPPER_EXCEPTION','LOWER_EXCEPTION'}<=set(types))
    def test_normal_scenario(self):
        for sensor,p in PROFILES.items():
            s=SensorSimulator(sensor,scenario='normal')
            self.assertTrue(all(p['lower']<=s.sample(i/100)<=p['upper'] for i in range(1200)))
    def test_vibration_magnitude(self):
        s=SensorSimulator('vibration');self.assertTrue(all(s.sample(i/100)>=0 for i in range(1200)))
    def test_independent_intervals(self):
        e=self.make(send_interval=5,limit_interval=3,display_interval=2)
        self.assertEqual(e.add(0,20),[])
        self.assertEqual(e.add(NS,19),[])
        self.assertEqual(e.add(2*NS,28)[0]['type'],'UPPER_EXCEPTION')
        self.assertEqual(e.add(3*NS,18)[0:] ,[])
        self.assertEqual((e.dynamic_lower,e.dynamic_upper),(19,20))
        self.assertEqual(e.add(4*NS,14)[0]['type'],'LOWER_EXCEPTION')
        self.assertEqual(e.advance(5*NS)[0]['value'],20)
        self.assertEqual(e.limit_updates,1)
    def test_limit_raw_min_and_max_exclude_exceptions(self):
        e=PeakHoldEngine(configuration('current',rate=5,send_interval=2,limit_interval=1))
        for i,x in enumerate([20,18.5,28,14,19]): e.add(i*NS//5,x)
        self.assertEqual(e.advance(NS),[])
        self.assertEqual((e.dynamic_lower,e.dynamic_upper,e.last_limit_count),(18.5,20,3))
    def test_limit_expands_and_reinitializes_reference(self):
        e=self.make(limit_interval=2)
        e.add(0,21);e.add(NS,20);e.advance(2*NS)
        e.add(2*NS,19);e.add(3*NS,18);e.advance(4*NS)
        self.assertEqual((e.reference,e.dynamic_lower,e.dynamic_upper),(19,18,19))
        e.add(4*NS,21);e.add(5*NS,20);e.advance(6*NS)
        self.assertEqual((e.reference,e.dynamic_lower,e.dynamic_upper),(21,20,21))
    def test_empty_limit_interval_keeps_limits(self):
        e=self.make(limit_interval=1);e.add(0,20);e.advance(NS)
        e.add(NS,28);e.advance(2*NS)
        self.assertEqual((e.dynamic_lower,e.dynamic_upper,e.limit_updates,e.last_limit_count),(20,20,1,0))
    def test_display_interval_does_not_change_processing(self):
        a=self.make(display_interval=1);b=self.make(display_interval=10)
        for i,x in enumerate([20,19,28,14,21]):self.assertEqual(a.add(i*NS,x),b.add(i*NS,x))
        self.assertEqual(a.advance(5*NS),b.advance(5*NS))
    def test_interval_validation(self):
        for kw in ({'window':2},{'display_interval':0},{'send_interval':1.5},{'limit_interval':0}):
            with self.assertRaises(ValueError): configuration(**kw)
    def test_plot_keeps_extreme(self):
        points=[[i,100 if i==123 else -100 if i==124 else 0,20] for i in range(1000)]
        out=plot_points(points,100);self.assertLessEqual(len(out),100);self.assertIn(points[123],out);self.assertIn(points[124],out)

class IntegrationTests(unittest.TestCase):
    def test_limit_snapshot_at_sixty_seconds(self):
        session=Session();session.engine=PeakHoldEngine(configuration(rate=3,limit_interval=60))
        session.config=session.engine.c;session.run_id='test'
        for second in range(60):
            for i,value in enumerate([18.5,20.6,28 if second%2 else 14]):
                session.engine.add(second*NS+i*NS//3,value)
        before=session.limit_snapshot();self.assertEqual((before['dynamic_lower'],before['dynamic_upper'],before['limit_updates']),(18,21,0))
        session.engine.advance(60*NS)
        after=session.limit_snapshot();self.assertEqual((after['dynamic_lower'],after['dynamic_upper'],after['last_limit_time'],after['last_limit_count']),(18.5,20.6,60,120))
        self.assertEqual((session.engine.c['lower'],session.engine.c['upper']),(18,21))

    def test_live_api_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            session=Session(d);server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,session=session))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{server.server_port}'
            def get(path):
                with urlopen(url+path,timeout=5) as r:return r.read()
            def post(path,body):
                req=Request(url+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=5) as r:return json.load(r)
            try:
                self.assertIn(b'V3.2',get('/'));self.assertEqual(len(json.loads(get('/api/profiles'))),5)
                with self.assertRaises(HTTPError):post('/api/start',{'lower':30})
                post('/api/start',{'sensor':'current','rate':20,'window':1,'policy':'entry_extreme','display_interval':2,'send_interval':2,'limit_interval':3})
                deadline=time.monotonic()+12
                while time.monotonic()<deadline:
                    s=json.loads(get('/api/status'))
                    if s['upper_sent'] and s['lower_sent']:break
                    time.sleep(.10)
                self.assertTrue(s['upper_sent'] and s['lower_sent']);self.assertFalse(s['error']);self.assertGreaterEqual(s['limit_updates'],2);self.assertEqual(s['config']['display_interval'],2);self.assertEqual(s['config']['send_interval'],2)
                limits=json.loads(get('/api/limits'));self.assertEqual(limits['run_id'],s['run_id']);self.assertGreaterEqual(limits['limit_updates'],2);self.assertNotIn('raw',limits);self.assertTrue(18<=limits['dynamic_lower']<=limits['dynamic_upper']<=21)
                post('/api/reset-reference',{});post('/api/stop',{})
                s=json.loads(get('/api/status'));self.assertFalse(s['running'])
                rows=[json.loads(x) for x in get('/export/jsonl').splitlines()];crows=list(csv.DictReader(get('/export/csv').decode().splitlines()))
                self.assertEqual(len(rows),len(crows));self.assertEqual(len(rows),s['sent'])
                for r in rows:
                    if r['type'].endswith('EXCEPTION'):self.assertNotEqual(r['value'],r['normal_reference'])
                self.assertTrue(all(r['algorithm']=='DRPHER' for r in rows))
                post('/api/start',{'sensor':'humidity','rate':1,'window':1});time.sleep(1.1);post('/api/stop',{})
                self.assertEqual(json.loads(get('/api/status'))['config']['sensor'],'humidity')
            finally:session.stop();server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
