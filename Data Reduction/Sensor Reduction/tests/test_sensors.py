import csv
import json
import math
from pathlib import Path
import tempfile
import time
import unittest
from app import Session, plot_points
from engine import NS
from sensors import create_engine, PROFILES
from simulator import SensorSimulator

class MultiSensorTests(unittest.TestCase):
    def test_profiles(self):
        for sensor, profile in PROFILES.items():
            _, cfg = create_engine(sensor)
            self.assertEqual(cfg['algorithm'], profile['algorithm'])
            self.assertEqual(cfg['rate'], profile['rate'])
    def test_voltage_dip(self):
        e,_=create_engine('voltage'); sim=SensorSimulator('voltage'); rows=[]
        for i in range(600): rows.extend(e.add(i*NS//100,sim.sample(i/100)))
        rows.extend(e.advance(6*NS))
        self.assertLess(rows[4]['min'],213); self.assertGreater(rows[4]['mean'],225)
    def test_vibration_fft(self):
        e,_=create_engine('vibration'); fs=12800
        for i in range(fs): e.add(i*NS//fs,.6*math.sin(2*math.pi*320*i/fs)+.15*math.sin(2*math.pi*1250*i/fs))
        r=e.advance(NS)[0]
        self.assertEqual(r['quality'],'GOOD'); self.assertEqual(r['sample_count'],fs)
        self.assertAlmostEqual(r['rms'],math.sqrt((.6**2+.15**2)/2),places=6)
        self.assertEqual(r['dominant_frequency_hz'],320)
        e.add(NS,1); r=e.flush(NS+100)[0]; self.assertEqual(r['quality'],'BAD'); self.assertNotIn('rms',r)
    def test_vibration_invalid(self):
        e,_=create_engine('vibration',rate=3000)
        for i in range(3000): e.add(i*NS//3000, None if i==1 else 0)
        r=e.advance(NS)[0]; self.assertEqual(r['invalid_count'],1); self.assertEqual(r['quality'],'BAD')
    def test_temperature_deadband_and_heartbeat(self):
        e,_=create_engine('temperature')
        self.assertEqual(e.add(0,25)[0]['reason'],'INITIAL')
        self.assertEqual(e.add(NS,25.5),[])
        self.assertEqual(e.add(2*NS,25.6)[0]['reason'],'CHANGE')
        self.assertEqual(e.add(12*NS,25.8)[0]['reason'],'HEARTBEAT')
    def test_humidity(self):
        e,_=create_engine('humidity')
        self.assertEqual(e.add(0,45)[0]['reason'],'INITIAL')
        self.assertEqual(e.add(NS,47),[])
        self.assertEqual(e.add(2*NS,101),[])
        self.assertEqual(e.add(3*NS,47.2)[0]['reason'],'CHANGE')
    def test_configuration(self):
        for sensor,kwargs in [('unknown',{}),('vibration',{'rate':100}),('vibration',{'window':2}),('humidity',{'deadband':0}),('temperature',{'heartbeat':float('nan')})]:
            with self.assertRaises(ValueError): create_engine(sensor,**kwargs)
    def test_display_preserves_peak(self):
        a=[[i,0] for i in range(20000)]; a[1391][1]=100; a[7182][1]=-100
        reduced=plot_points(a); self.assertLessEqual(len(reduced),1800); self.assertIn([1391,100],reduced); self.assertIn([7182,-100],reduced)
    def test_live_switch_and_exports(self):
        with tempfile.TemporaryDirectory() as folder:
            s=Session(folder); ids=set()
            try:
                for sensor,profile in PROFILES.items():
                    s.start(sensor=sensor)
                    deadline=time.monotonic()+5
                    while time.monotonic()<deadline and not s.snapshot()['sent']: time.sleep(.02)
                    s.stop(); snap=s.snapshot(); self.assertFalse(snap['error']); self.assertGreater(snap['sent'],0)
                    run=snap['run_id']; ids.add(run)
                    rows=[json.loads(line) for line in (Path(folder)/f'{run}.jsonl').read_text().splitlines()]
                    self.assertEqual(len(rows),snap['sent']); self.assertEqual(rows[0]['unit'],profile['unit']); self.assertEqual(rows[0]['sensor_type'],sensor)
                    self.assertEqual(rows[0]['quality'],'GOOD')
                    with (Path(folder)/f'{run}.csv').open() as f: self.assertEqual(len(list(csv.DictReader(f))),len(rows))
                self.assertEqual(len(ids),5)
            finally: s.stop()

if __name__=='__main__': unittest.main()
