"""Additional deterministic regression tests; isolated DB shared with test_app."""
import io, math, sqlite3, tempfile
from pathlib import Path
import numpy as np
import pytest
from test_app import client, auth
from app.hydro import analyze
from openpyxl import Workbook, load_workbook

@pytest.mark.parametrize('rain,cn,expected',[(0,100,0),(20,100,20),(5,75,0),(60,80,(60-12.7)**2/(60+50.8))])
def test_scs_reference(rain,cn,expected):
    result=analyze([[10,9],[8,7]],10,rain,2,cn,10)
    assert result['summary']['runoff_mm']==pytest.approx(expected)
    assert result['summary']['runoff_m3']==pytest.approx(expected*.4)

@pytest.mark.parametrize('dem',[[[1,1],[1,1]],[[4,3,4],[3,0,3],[4,3,4]],[[9,8,7],[6,5,4]],np.arange(256*256).reshape(256,256).tolist()])
def test_routing_conservation(dem):
    r=analyze(dem,10,90,3,80,5); s=r['summary']; z=np.array(dem); d=np.array(r['direction']); sink=d[:,:,0]<0
    assert s['terminal_volume_m3']==pytest.approx(s['runoff_m3'])
    assert np.array(r['accumulation'])[sink].sum()==z.size
    for y,x in zip(*np.where(~sink)):
        ny,nx=d[y,x]; assert z[ny,nx]<z[y,x]
    assert sum(s['flood_area_m2'])==s['area_m2']==sum(s['erosion_area_m2'])
    assert all(0<=x<=1 for x in np.array(r['flood']).ravel())

@pytest.mark.parametrize('dem',[[[1]],[[1,2],[3]],[[1,float('nan')],[2,3]]])
def test_invalid_dem(dem):
    with pytest.raises(ValueError): analyze(dem,10,30,1,75,5)

def test_import_formats():
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    h=auth(); b=io.BytesIO(); w=Workbook(); w.active.append([10,9]); w.active.append([8,7]); w.save(b)
    r=client.post('/api/import-dem',headers=h,files={'file':('test.xlsx',b.getvalue())}); assert r.status_code==200 and r.json()['dem']==[[10,9],[8,7]]
    for crs,expected in [('EPSG:32615',200),('EPSG:4326',422)]:
        with MemoryFile() as mem:
            with mem.open(driver='GTiff',width=2,height=2,count=1,dtype='float32',crs=crs,transform=from_origin(500000,1850000,10,10)) as ds: ds.write(np.array([[10,9],[8,7]],dtype='float32'),1)
            r=client.post('/api/import-dem',headers=h,files={'file':('test.tif',mem.read())}); assert r.status_code==expected,r.text
            if expected==200: assert r.json()['cell_m']==10 and len(r.json()['polygon'])==4
    for raw in [b'1,2\n3',b'foo,bar\n1,2']:
        assert client.post('/api/import-dem',headers=h,files={'file':('bad.csv',raw)}).status_code==422

def test_validation_and_crud():
    h=auth(); p=dict(name='QA',polygon=[[16,-93],[16,-92.99],[15.99,-93]],dem=[[5,4],[3,2]],cell_m=10,soil=dict(cn=80))
    for bad in [dict(polygon=[[16,-93],[16,-92.99],[16,-92.98]]),dict(polygon=[[95,-93],[16,-92.99],[15.99,-93]]),dict(soil={'cn':101}),dict(dem=[[1,2],[3]])]:
        assert client.post('/api/parcels',headers=h,json=p|bad).status_code==422
    r=client.post('/api/parcels',headers=h,json=p); assert r.status_code==200; i=r.json()['id']
    assert client.put(f'/api/parcels/{i}',headers=h,json=p|{'name':'QA actualizado'}).status_code==200
    assert client.get(f'/api/parcels/{i}',headers=h).json()['name']=='QA actualizado'
    rain=dict(parcel_id=i,rain_mm=60,duration_h=2,started='2026-12-06T12:00')
    assert client.post('/api/rainfall',headers=h,json=rain|{'ended':'2026-12-06T13:00'}).status_code==422
    rid=client.post('/api/rainfall',headers=h,json=rain).json()['id']
    sim=dict(parcel_id=i,rainfall_id=rid,name='=1+1',rain_mm=60,duration_h=2)
    sid=client.post('/api/simulations',headers=h,json=sim).json()['id']
    assert client.get(f'/api/simulations/{sid}',headers=h).json()['result']['summary']['rain_mm']==60
    r=client.get(f'/api/simulations/{sid}/report/xlsx',headers=h); w=load_workbook(io.BytesIO(r.content)); assert w['Resumen']['B1'].data_type=='s'; assert w['elevation']['A1'].value==5
    r=client.get(f'/api/simulations/{sid}/report/pdf',headers=h); assert r.status_code==200 and r.content.startswith(b'%PDF') and r.content.count(b'/Type /Page')>=6
    assert client.delete(f'/api/parcels/{i}',headers=h).status_code==200
    assert client.get(f'/api/simulations/{sid}',headers=h).status_code==404
    assert client.get('/api/rainfall',headers=h,params={'parcel_id':i}).json()==[]

@pytest.mark.parametrize('role,can_edit,can_sim,can_admin',[('Técnico agrícola',True,False,False),('Analista hidrológico',False,True,False),('Productor agrícola',False,False,False),('Usuario de consulta',False,False,False)])
def test_role_matrix(role,can_edit,can_sim,can_admin):
    h=auth(); username='qa_role_'+str(can_edit)+str(can_sim)+role.split()[0]; p=client.get('/api/parcels',headers=h).json()[0]; i=p['id']; r=client.post('/api/users',headers=h,json={'username':username,'password':'QaPass123!','role':role}); assert r.status_code==200; uid=r.json()['id']; u=auth(username,'QaPass123!')
    assert client.get('/api/parcels',headers=u).status_code==200
    assert client.post('/api/rainfall',headers=u,json=dict(parcel_id=i,rain_mm=40,duration_h=1,started='2026-12-06T12:00')).status_code==(200 if can_edit else 403)
    assert client.post('/api/simulations',headers=u,json=dict(parcel_id=i,name='QA rol',rain_mm=40,duration_h=1)).status_code==(200 if can_sim else 403)
    assert client.get('/api/users',headers=u).status_code==(200 if can_admin else 403)
    assert client.put(f'/api/users/{uid}',headers=h,json={'username':username,'password':'QaNewPass123!','role':role}).status_code==200
    assert client.get('/api/me',headers=u).status_code==401
    u=auth(username,'QaNewPass123!'); assert client.post('/api/logout',headers=u).status_code==200; assert client.get('/api/me',headers=u).status_code==401
    assert client.delete(f'/api/users/{uid}',headers=h).status_code==200

def test_backup_integrity():
    h=auth(); r=client.get('/api/backup',headers=h)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'backup.sqlite3';p.write_bytes(r.content)
        db=sqlite3.connect(p)
        try:
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert db.execute('SELECT count(*) FROM parcels').fetchone()[0]>0
        finally: db.close()  # en Windows el archivo abierto impide borrar la carpeta temporal
    assert client.get('/api/me',headers={'Authorization':h['Authorization'].split()[1]}).status_code==401
