"""Shared DRPHER configuration; values are synthetic commissioning examples."""
import math

PROFILES = {
    'current': dict(label='Current', unit='A', sensor_id='CUR-01', rate=100, window=1, lower=18, upper=21, max_rate=1000),
    'voltage': dict(label='Voltage', unit='V', sensor_id='VOLT-01', rate=100, window=1, lower=210, upper=240, max_rate=1000),
    'vibration': dict(label='Vibration magnitude', unit='m/s²', sensor_id='VIB-01', rate=12800, window=1, lower=.2, upper=2, max_rate=25600),
    'temperature': dict(label='Temperature', unit='°C', sensor_id='TEMP-01', rate=1, window=1, lower=20, upper=45, max_rate=1000),
    'humidity': dict(label='Humidity', unit='% RH', sensor_id='HUM-01', rate=1, window=1, lower=40, upper=65, max_rate=1000),
}

for p in PROFILES.values():
    p.update(display_interval=1, send_interval=5, limit_interval=60)

def configuration(sensor='current', **kwargs):
    if not isinstance(sensor,str) or sensor not in PROFILES: raise ValueError('Unknown sensor')
    p=PROFILES[sensor]
    c={k:kwargs.get(k,p[k]) for k in ('rate','window','lower','upper','display_interval','send_interval','limit_interval')}
    for key, maximum in [('rate',p['max_rate']),('window',1),('display_interval',60),('send_interval',3600),('limit_interval',3600)]:
        if type(c[key]) is not int or not 1<=c[key]<=maximum: raise ValueError(f'{key} must be an integer 1–{maximum}')
    for key in ('lower','upper'):
        if type(c[key]) not in (int,float) or not math.isfinite(c[key]): raise ValueError(f'{key} must be finite')
    if c['lower']>=c['upper']: raise ValueError('Lower limit must be less than upper limit')
    for key in ('enable_lower','enable_upper'):
        c[key]=kwargs.get(key,True)
        if type(c[key]) is not bool: raise ValueError(f'{key} must be boolean')
    c['policy']=kwargs.get('policy','every_sample')
    if c['policy'] not in ('every_sample','entry_extreme'): raise ValueError('Invalid exception policy')
    c['sensor']=sensor
    c['algorithm']='DRPHER'
    return c
