import csv, io, json, zipfile, urllib.request, datetime, re
from collections import defaultdict
from zoneinfo import ZoneInfo
url='https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip'
with urllib.request.urlopen(url,timeout=180) as r: z=zipfile.ZipFile(io.BytesIO(r.read()))
def rows(name):
    with z.open(name+'.txt') as f: yield from csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
now=datetime.datetime.now(ZoneInfo('Europe/Paris')).date(); days=[now+datetime.timedelta(days=i) for i in range(-1,15)]
dates=[d.strftime('%Y%m%d') for d in days]; active=defaultdict(set)
if 'calendar.txt' in z.namelist():
    for r in rows('calendar'):
        for d,k in zip(days,dates):
            if r['start_date']<=k<=r['end_date'] and r[d.strftime('%A').lower()]=='1': active[r['service_id']].add(k)
if 'calendar_dates.txt' in z.namelist():
    for r in rows('calendar_dates'):
        if r['date'] in dates:
            (active[r['service_id']].add if r['exception_type']=='1' else active[r['service_id']].discard)(r['date'])
codes={'87394114':'E','87391003':'M','87391102':'M','87391011':'M'}
stops={}
for r in rows('stops'):
    for code,side in codes.items():
        if code in r['stop_id'] or code in r.get('parent_station',''): stops[r['stop_id']]=side
trips={r['trip_id']:r for r in rows('trips') if active[r['service_id']]}
found=defaultdict(list)
for r in rows('stop_times'):
    if r['stop_id'] in stops and r['trip_id'] in trips: found[r['trip_id']].append(r)
def sec(x):
    h,m,s=map(int,x.split(':')); return h*3600+m*60+s
out=[]
for tid,rr in found.items():
    rr.sort(key=lambda x:int(x['stop_sequence'])); t=trips[tid]
    for i,a in enumerate(rr):
        side=stops[a['stop_id']]
        if a.get('pickup_type')=='1' or not a['departure_time']: continue
        if not any(stops[b['stop_id']]!=side and b.get('drop_off_type')!='1' for b in rr[i+1:]): continue
        for day in active[t['service_id']]:
            out.append(dict(day=f'{day[:4]}-{day[4:6]}-{day[6:]}',side=side,d=sec(a['departure_time']),n=t.get('trip_short_name') or '',dest=t.get('trip_headsign') or ('Paris Montparnasse' if side=='E' else 'Épernon (desservie)')))
if not out or {r['side'] for r in out}!={'E','M'}: raise RuntimeError('Desserte GTFS introuvable dans les deux sens')
with open('horaires.json','w',encoding='utf8') as f: json.dump({'generated':now.isoformat(),'rows':out},f,ensure_ascii=False,separators=(',',':'))
