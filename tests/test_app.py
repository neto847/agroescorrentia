import os,tempfile,io
from pathlib import Path
os.environ['DB_PATH']=str(Path(tempfile.mkdtemp())/'test.sqlite3')
os.environ['ADMIN_PASSWORD']='TestPass123!'
from fastapi.testclient import TestClient
from app.main import app
from app.hydro import analyze
import pytest
client=TestClient(app)

def auth(username='admin',password='TestPass123!'):
    r=client.post('/api/login',json=dict(username=username,password=password)); assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['token']}

def test_hydro_balance():
    r=analyze([[10,9],[8,7]],10,60,2,80,10,1,0)
    s=r['summary']; assert s['runoff_m3']==pytest.approx(s['terminal_volume_m3']); assert s['rain_mm']==pytest.approx(s['runoff_mm']+s['infiltration_mm']+s['other_losses_mm']); assert r['accumulation'][1][1]==4
    assert analyze([[10,9],[8,7]],10,0,1,80,10)['summary']['runoff_m3']==0

def test_end_to_end():
    h=auth(); assert client.get('/').status_code==200; assert client.get('/api/parcels').status_code==401
    p=client.get('/api/parcels',headers=h).json()[0]; i=p['id']
    assert client.post('/api/parcels',headers=h,json=dict(name='Nueva',description='',polygon=[[16,-93],[16,-92.99],[15.99,-93]],dem=[[5,4],[3,2]],cell_m=10,soil=dict(cn=80))).status_code==200
    rr=client.post('/api/rainfall',headers=h,json=dict(parcel_id=i,rain_mm=70,duration_h=2,started='2026-12-06T12:00',station='Manual')); assert rr.status_code==200,rr.text
    r=client.post('/api/simulations',headers=h,json=dict(parcel_id=i,rainfall_id=rr.json()['id'],name='Prueba',rain_mm=10,duration_h=1)); assert r.status_code==200,r.text; s=r.json(); assert s['result']['summary']['rain_mm']==70
    for f,magic in [('pdf',b'%PDF'),('xlsx',b'PK')]:
        v=client.get(f'/api/simulations/{s["id"]}/report/{f}',headers=h); assert v.status_code==200 and v.content.startswith(magic)
    assert client.get('/api/backup',headers=h).content.startswith(b'SQLite format 3')
    d=client.post('/api/import-dem',headers=h,files={'file':('dem.csv',b'5,4\n3,2','text/csv')}); assert d.status_code==200,d.text
    assert client.post('/api/users',headers=h,json=dict(username='viewer',password='Viewer123!',role='Usuario de consulta')).status_code==200
    viewer=auth('viewer','Viewer123!'); assert client.get('/api/parcels',headers=viewer).status_code==200
    assert client.post('/api/simulations',headers=viewer,json=dict(parcel_id=i,name='No',rain_mm=10,duration_h=1)).status_code==403
    assert client.get('/api/backup',headers=viewer).status_code==403
