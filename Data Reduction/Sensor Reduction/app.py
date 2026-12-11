"""Local demonstration dashboard and simulated MES summary sink."""
import argparse
from collections import deque
import csv
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
import uuid
import webbrowser
from engine import PeakHoldEngine, NS
from simulator import SensorSimulator
from sensors import PROFILES, configuration

ROOT = Path(__file__).resolve().parent
FIELDS = ['message_id','machine_id','sensor_id','sensor_type','unit','algorithm','type',
          'timestamp','timestamp_ns','published_at','window_start','window_end','window_start_ns','window_end_ns',
          'value','normal_reference','reference_timestamp','reference_timestamp_ns','window_max',
          'held_from_previous_window','sample_count','expected_samples','normal_count','invalid_count','exception_count',
          'reason','quality','partial_window','dynamic_lower','dynamic_upper']

def plot_points(points, limit=1800):
    # Peak-preserving display decimation only; reduction engines see every sample.
    if len(points) <= limit: return points
    buckets = (limit-2)//2
    size = (len(points)-2 + buckets - 1)//buckets
    result = [points[0]]
    middle = points[1:-1]
    for i in range(0,len(middle),size):
        chunk = middle[i:i+size]
        lo=min(range(len(chunk)),key=lambda j:chunk[j][1]); hi=max(range(len(chunk)),key=lambda j:chunk[j][1])
        result.extend(chunk[j] for j in sorted({lo,hi}))
    result.append(points[-1])
    return result

def utc(ns):
    seconds, fraction = divmod(ns, NS)
    return datetime.fromtimestamp(seconds, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + f'.{fraction:09d}Z'

class Session:
    def __init__(self, output=ROOT/'output'):
        self.output = Path(output)
        self.lock = threading.RLock()
        self.worker = None
        self.stop_event = threading.Event()
        self.running = False
        self.error = ''
        self.raw = deque(maxlen=1200)
        self.config = configuration()
        self.engine = None
        self.upper_sent = self.lower_sent = self.normal_sent = 0
        self.records = deque(maxlen=120)
        self.received = 0
        self.sent = 0
        self.rate = 100
        self.window = 1
        self.run_id = None

    def start(self, sensor="current", **settings):
        scenario=settings.pop('scenario','exceptions')
        if scenario not in ('exceptions','normal'): raise ValueError('Unknown simulation scenario')
        if set(settings)-{'rate','window','lower','upper','enable_lower','enable_upper','policy','display_interval','send_interval','limit_interval'}:
            raise ValueError('Unknown setting')
        config=configuration(sensor,**settings)
        config['scenario']=scenario
        engine=PeakHoldEngine(config)
        with self.lock:
            if self.worker and self.worker.is_alive():
                raise ValueError('A simulation is already running')
            self.output.mkdir(parents=True, exist_ok=True)
            self.run_id = uuid.uuid4().hex
            self.config = config
            self.engine = engine
            self.raw = deque(maxlen=max(120,config["rate"]*12))
            self.records.clear()
            self.received = self.sent = 0
            self.upper_sent = self.lower_sent = self.normal_sent = 0
            self.rate, self.window = config["rate"], config["window"]
            self.error = ''
            self.stop_event = threading.Event()
            self.running = True
            self.worker = threading.Thread(target=self._run, args=(engine,), daemon=True)
            self.worker.start()

    def reset_reference(self):
        with self.lock:
            if not self.running or self.engine is None: raise ValueError('Start simulation before resetting reference')
            self.engine.reset_reference()

    def stop(self):
        with self.lock:
            worker = self.worker
            self.stop_event.set()
        if worker and worker is not threading.current_thread():
            worker.join(timeout=5)
            if worker.is_alive():
                raise RuntimeError('Worker has not stopped')

    def _publish(self, records, base_ns, json_file, csv_file, writer):
        for record in records:
            p=PROFILES[self.config['sensor']]
            item={**record, 'message_id':f'{self.run_id}:{self.sent+1}',
                  'machine_id':'CNC-001','sensor_id':p['sensor_id'],'unit':p['unit'],
                  'sensor_type':self.config['sensor'],'algorithm':'DRPHER',
                  'published_at':utc(time.time_ns())}
            for field in ('timestamp','window_start','window_end','reference_timestamp'):
                v=record.get(field+'_ns')
                if v is not None: item[field]=utc(base_ns+v)
            # Local simulated MES sink. Flush Python buffers; not a durable network outbox.
            json_file.write(json.dumps(item,allow_nan=False)+'\n'); json_file.flush()
            writer.writerow({k:item.get(k) for k in FIELDS}); csv_file.flush()
            self.sent+=1
            if item['type']=='NORMAL': self.normal_sent+=1
            elif item['type']=='UPPER_EXCEPTION': self.upper_sent+=1
            elif item['type']=='LOWER_EXCEPTION': self.lower_sent+=1
            self.records.append(item)

    def _run(self, engine):
        sim=SensorSimulator(self.config['sensor'],scenario=self.config['scenario'])
        base_ns=time.time_ns(); start=time.monotonic_ns(); index=0
        try:
            with (self.output/f'{self.run_id}.jsonl').open('w',encoding='utf-8') as jf, \
                 (self.output/f'{self.run_id}.csv').open('w',newline='',encoding='utf-8') as cf:
                writer=csv.DictWriter(cf,fieldnames=FIELDS); writer.writeheader(); cf.flush()
                while not self.stop_event.is_set():
                    elapsed=time.monotonic_ns()-start
                    tick=index*NS//self.rate
                    with self.lock:
                        if tick>elapsed:
                            # Timer closes windows even between samples; never overtake due samples.
                            self._publish(engine.advance(elapsed),base_ns,jf,cf,writer)
                        else:
                            # Bounded catch-up batch, preserving every logical input timestamp.
                            for _ in range(256):
                                if tick>elapsed or self.stop_event.is_set(): break
                                value=sim.sample(tick/NS)
                                records=engine.add(tick,value)
                                self.received+=1
                                self.raw.append([tick/NS,value,engine.reference])
                                self._publish(records,base_ns,jf,cf,writer)
                                index+=1; tick=index*NS//self.rate
                    if tick>elapsed:
                        deadline=min(tick,engine.start+engine.duration)
                        self.stop_event.wait(max(0,min((deadline-(time.monotonic_ns()-start))/NS,.01)))
                with self.lock:
                    # Stop preserves the schedule; no early normal report or partial limit update.
                    end=max(engine.last_time,index*NS//self.rate-1)
                    self._publish(engine.flush(end),base_ns,jf,cf,writer)
        except Exception as exc:
            with self.lock: self.error=str(exc)
        finally:
            with self.lock: self.running=False

    def limit_snapshot(self):
        """Lightweight UI status; no graph, records or sample copying."""
        with self.lock:
            e = self.engine
            return {'run_id': self.run_id, 'running': self.running,
                    'config': {'sensor': self.config['sensor']},
                    'dynamic_lower': e.dynamic_lower if e else self.config['lower'],
                    'dynamic_upper': e.dynamic_upper if e else self.config['upper'],
                    'limit_updates': e.limit_updates if e else 0,
                    'last_limit_time': e.last_limit_time / NS if e and e.last_limit_time is not None else None,
                    'last_limit_count': e.last_limit_count if e else 0}

    def snapshot(self):
        with self.lock:
            data = {'running':self.running,'error':self.error,'rate':self.rate,'window':self.window,
                    'received':self.received,'sent':self.sent,'run_id':self.run_id,
                    'config':dict(self.config),'latest':self.raw[-1][1] if self.raw else None,
                    'records':list(self.records),
                    'reference':self.engine.reference if self.engine else None,
                    'normal_sent':self.normal_sent,'upper_sent':self.upper_sent,'lower_sent':self.lower_sent,
                    'window_max':self.engine.window_max if self.engine else None,
                    'dynamic_lower':self.engine.dynamic_lower if self.engine else self.config['lower'],
                    'dynamic_upper':self.engine.dynamic_upper if self.engine else self.config['upper'],
                    'limit_updates':self.engine.limit_updates if self.engine else 0,
                    'last_limit_time':self.engine.last_limit_time/NS if self.engine and self.engine.last_limit_time is not None else None,
                    'last_limit_count':self.engine.last_limit_count if self.engine else 0}
            raw = list(self.raw)
        data['raw'] = plot_points(raw)
        return data

class Handler(BaseHTTPRequestHandler):
    def __init__(self,*args,session,**kwargs):
        self.session=session
        super().__init__(*args,**kwargs)

    def log_message(self,*args): pass

    def reply(self, data, status=200, mime='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        if self.path=='/':
            return self.reply((ROOT/'static/index.html').read_bytes(),mime='text/html; charset=utf-8')
        if self.path=='/api/profiles': return self.reply(PROFILES)
        if self.path=='/api/status': return self.reply(self.session.snapshot())
        if self.path=='/api/limits': return self.reply(self.session.limit_snapshot())
        if self.path in ('/export/csv','/export/jsonl'):
            run=self.session.snapshot()['run_id']
            ext=self.path.split('/')[-1]
            path=self.session.output/f'{run}.{ext}'
            if run and path.is_file():
                with self.session.lock: data=path.read_bytes()
                return self.reply(data,mime='text/csv; charset=utf-8' if ext=='csv' else 'application/x-ndjson')
        return self.reply({'error':'Not found'},404)

    def do_POST(self):
        # Only JSON requests; do not enable CORS. Intended for trusted localhost use.
        try:
            if self.headers.get_content_type()!='application/json':
                return self.reply({'error':'JSON required'},415)
            size=int(self.headers.get('Content-Length','0'))
            if not 0 <= size <= 4096: return self.reply({'error':'Invalid request size'},400)
            body=json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(body,dict): raise ValueError('JSON object required')
            if self.path=='/api/start': self.session.start(**body)
            elif self.path=='/api/stop': self.session.stop()
            elif self.path=='/api/reset-reference': self.session.reset_reference()
            else: return self.reply({'error':'Not found'},404)
            return self.reply({'ok':True})
        except (ValueError,TypeError,RuntimeError,OSError) as exc:
            return self.reply({'error':str(exc)},400)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    session=Session()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),partial(Handler,session=session))
    url=f'http://127.0.0.1:{server.server_port}'
    print(f'CNC Sensor Data Reduction dashboard: {url}\nPress Ctrl+C to exit.')
    if not args.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: session.stop(); server.server_close()

if __name__=='__main__': main()
