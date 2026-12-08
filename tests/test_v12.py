import io
from test_app import client,auth
from openpyxl import Workbook

def test_health():
    assert client.get('/api/health').json()=={'status':'ok'}

def test_points_import():
    h=auth(); raw=b'lat,lon,elevacion\n16.001,-93.001,20\n16.001,-93,19\n16,-93.001,18\n16,-93,17\n'
    r=client.post('/api/import-dem',headers=h,files={'file':('points.csv',raw)}); assert r.status_code==200,r.text
    assert r.json()['dem']==[[20,19],[18,17]] and 100<r.json()['cell_m']<115
    assert client.post('/api/import-dem',headers=h,files={'file':('bad.csv',raw.rsplit(b'\n',2)[0])}).status_code==422

def test_rain_import_atomic_and_filter():
    h=auth(); i=client.get('/api/parcels',headers=h).json()[0]['id']; path=f'/api/rainfall/import/{i}'
    raw=b'rain_mm,duration_h,started,station\n30,2,2025-01-02T09:00,A\n60,3,2025-01-03T09:00,B\n'
    r=client.post(path,headers=h,files={'file':('rain.csv',raw)}); assert r.status_code==200,r.text; assert r.json()['count']==2
    q={'parcel_id':i,'start':'2025-01-02','end':'2025-01-02'}; before=client.get('/api/rainfall',headers=h,params=q).json(); assert len(before)==1
    assert client.post(path,headers=h,files={'file':('rain.csv',raw+b'-5,2,2025-01-02T09:00,C\n')}).status_code==422
    assert client.get('/api/rainfall',headers=h,params=q).json()==before
    w=Workbook();w.active.append(['rain_mm','duration_h','started']);w.active.append([50,2,'2025-01-04T09:00']);b=io.BytesIO();w.save(b)
    assert client.post(path,headers=h,files={'file':('rain.xlsx',b.getvalue())}).json()['count']==1

def test_scenario_comparison_and_thresholds():
    h=auth();i=client.get('/api/parcels',headers=h).json()[0]['id']; base=dict(parcel_id=i,name='Comparación QA',duration_h=2,rain_mm=30)
    assert client.post('/api/simulations',headers=h,json=base|{'thresholds':[.5,.4,.9]}).status_code==422
    a=client.post('/api/simulations',headers=h,json=base).json()['id'];b=client.post('/api/simulations',headers=h,json=base|{'rain_mm':90,'thresholds':[.1,.3,.7]}).json()['id']
    r=client.get(f'/api/compare/{a}/{b}',headers=h).json();assert r['same_grid'] and r['runoff_delta_m3']>0 and r['changed_route_cells']==0 and not r['same_thresholds']
    assert client.get(f'/api/parcels/{i}/history',headers=h).status_code==200

def test_backup_rotation(tmp_path):
    import sqlite3
    from scripts.backup import backup
    source=tmp_path/'db.sqlite3'; out=tmp_path/'copies'
    with sqlite3.connect(source) as c: c.execute('CREATE TABLE demo(value TEXT)');c.execute("INSERT INTO demo VALUES ('test')")
    backup(source,out,1); last=backup(source,out,1)
    assert list(out.glob('*.sqlite3'))==[last]
    with sqlite3.connect(last) as c: assert c.execute('SELECT value FROM demo').fetchone()[0]=='test'
