import os, sqlite3, json, secrets, hashlib, hmac, csv, io, math, datetime, tempfile
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, Header, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from .hydro import analyze
from .db import db, schema, PG, DB, IntegrityError, dump_json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
ROLES=['Administrador','Técnico agrícola','Analista hidrológico','Productor agrícola','Usuario de consulta']
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def password(p,s=None):
    s=s or secrets.token_hex(16); return s+'$'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),240000).hex()
def decode(row):
    if row is None: return None
    d=dict(row)
    for k in ('polygon','dem','soil','payload','result','details'):
        if k in d: d[k]=json.loads(d[k])
    return d

def init():
    with db() as c:
        c.script(schema())
        if not c.execute('SELECT id FROM users').fetchone():
            if os.getenv('AGRO_PRODUCTION')=='1' and (len(os.getenv('ADMIN_PASSWORD',''))<16 or os.getenv('ADMIN_PASSWORD') in ('AgroDemo2026!','REEMPLAZAR_CON_UNA_CONTRASENA_LARGA_UNICA')): raise RuntimeError('Configura ADMIN_PASSWORD segura (16 caracteres mínimo)')
            c.execute('INSERT INTO users(username,password,role) VALUES(?,?,?)',('admin',password(os.getenv('ADMIN_PASSWORD','AgroDemo2026!')),ROLES[0]))
        if not c.execute('SELECT id FROM parcels').fetchone() and os.getenv('SEED_DEMO','1')=='1':
            y,x=np.indices((30,40)); z=120+0.65*(39-x)+0.2*(29-y)+7*np.sin(y/7)*np.cos(x/9)-10*np.exp(-((x-24)**2+(y-20)**2)/45)
            polygon=[[16.67,-93.17],[16.67,-93.166],[16.667,-93.166],[16.667,-93.17]]
            soil=dict(texture='Franco',infiltration_mm_h=12,permeability=.8,cn=78,cover=.45,crop='Maíz',surface='Vegetación',practice='Labranza')
            c.execute('INSERT INTO parcels(name,description,polygon,dem,cell_m,soil,created) VALUES(?,?,?,?,?,?,?)',('Parcela demostrativa','Datos sintéticos, no mediciones reales',json.dumps(polygon),json.dumps(z.round(2).tolist()),10,json.dumps(soil),now()))
init()
app=FastAPI(title='AgroEscorrentía',version='1.3.0')
@app.middleware('http')
async def prevent_api_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == '/api' or request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'private, no-store'
    return response

@app.get('/api/health')
def health():
    with db() as c: c.execute('SELECT 1').fetchone()
    return {'status':'ok'}

def current(authorization:str=Header(default='')):
    if not authorization.startswith('Bearer '): raise HTTPException(401,'Sesión no válida')
    token=authorization.removeprefix('Bearer ').strip()
    with db() as c:
        row=c.execute('SELECT u.id,u.username,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE token=? AND expires>?',(token,now())).fetchone()
    if not row: raise HTTPException(401,'Sesión no válida')
    return dict(row)
def allow(*roles):
    def guard(user=Depends(current)):
        if user['role'] not in roles: raise HTTPException(403,'Permiso insuficiente')
        return user
    return guard
admin=allow(ROLES[0]); edit=allow(*ROLES[:2]); analyst=allow(ROLES[0],ROLES[2]);
def audit(c,u,a,d): c.execute('INSERT INTO audit(user_id,action,details,created) VALUES(?,?,?,?)',(u['id'],a,json.dumps(d),now()))
def get_parcel(c,i):
    p=decode(c.execute('SELECT * FROM parcels WHERE id=?',(i,)).fetchone())
    if not p: raise HTTPException(404,'Parcela no encontrada')
    return p
class Login(BaseModel): username:str; password:str
@app.post('/api/login')
def login(v:Login):
    with db() as c:
        r=c.execute('SELECT * FROM users WHERE username=?',(v.username,)).fetchone()
        if not r or not hmac.compare_digest(r['password'],password(v.password,r['password'].split('$')[0])): raise HTTPException(401,'Credenciales incorrectas')
        t=secrets.token_urlsafe(32); expires=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=12)).isoformat()
        c.execute('DELETE FROM sessions WHERE expires<=?',(now(),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(t,r['id'],expires)); return dict(token=t,username=r['username'],role=r['role'])
@app.post('/api/logout')
def logout(authorization:str=Header(default=''),u=Depends(current)):
    with db() as c: c.execute('DELETE FROM sessions WHERE token=?',(authorization.removeprefix('Bearer ').strip(),))
    return {'ok':True}
@app.get('/api/me')
def me(u=Depends(current)): return u
class User(BaseModel): username:str=Field(min_length=3,max_length=60); password:str=Field(min_length=8,max_length=128); role:str
@app.get('/api/users')
def users(u=Depends(admin)):
    with db() as c: return [dict(r) for r in c.execute('SELECT id,username,role FROM users')]
@app.post('/api/users')
def new_user(v:User,u=Depends(admin)):
    if v.role not in ROLES: raise HTTPException(422,'Rol inválido')
    try:
        with db() as c:
            i=c.insert('INSERT INTO users(username,password,role) VALUES(?,?,?)',(v.username,password(v.password),v.role)); audit(c,u,'usuario creado',{'id':i}); return {'id':i}
    except IntegrityError: raise HTTPException(409,'Usuario existente')
@app.put('/api/users/{i}')
def update_user(i:int,v:User,u=Depends(admin)):
    if v.role not in ROLES or (i==u['id'] and v.role!=ROLES[0]): raise HTTPException(422,'Rol inválido')
    try:
        with db() as c:
            if not c.execute('UPDATE users SET username=?,password=?,role=? WHERE id=?',(v.username,password(v.password),v.role,i)).rowcount: raise HTTPException(404,'Usuario no encontrado')
            c.execute('DELETE FROM sessions WHERE user_id=?',(i,))
            audit(c,u,'usuario actualizado',{'id':i})
    except IntegrityError: raise HTTPException(409,'Usuario existente')
    return {'ok':True}
@app.delete('/api/users/{i}')
def del_user(i:int,u=Depends(admin)):
    if i==u['id']: raise HTTPException(400,'No puedes eliminar tu cuenta activa')
    with db() as c: c.execute('DELETE FROM users WHERE id=?',(i,)); audit(c,u,'usuario eliminado',{'id':i})
    return {'ok':True}
class Parcel(BaseModel):
    name:str=Field(min_length=1,max_length=120); description:str=''; polygon:list[list[float]]; dem:list[list[float]]; cell_m:float=Field(gt=0,le=10000); soil:dict

def validate_parcel(v):
    if len(v.polygon)<3 or any(len(p)!=2 or not(-90<=p[0]<=90 and -180<=p[1]<=180) for p in v.polygon): raise HTTPException(422,'Polígono inválido: latitud, longitud')
    if len(v.polygon)>1000 or len({tuple(p) for p in v.polygon})<3 or polygon_area(v.polygon)<0.01: raise HTTPException(422,'Polígono sin superficie válida')
    try:
        z=np.array(v.dem,dtype=float)
        if z.ndim!=2 or min(z.shape)<2 or max(z.shape)>256 or not np.isfinite(z).all(): raise ValueError()
        s=v.soil; cn=float(s.get('cn',75)); inf=float(s.get('infiltration_mm_h',10)); perm=float(s.get('permeability',1)); cover=float(s.get('cover',0))
        if not(1<=cn<=100 and 0<=inf<=10000 and 0<=perm<=1 and 0<=cover<=1): raise ValueError()
    except (ValueError,TypeError): raise HTTPException(422,'DEM o parámetros de suelo inválidos')
def polygon_area(p):
    # local equirectangular approximation for small parcels
    lat0=math.radians(sum(x[0] for x in p)/len(p)); coords=[(math.radians(x[1])*6371000*math.cos(lat0),math.radians(x[0])*6371000) for x in p]
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(coords,coords[1:]+coords[:1])))/2
@app.get('/api/parcels')
def parcels(u=Depends(current)):
    with db() as c:
        rows=[decode(r) for r in c.execute('SELECT * FROM parcels ORDER BY id DESC')]
    for p in rows: p['polygon_area_m2']=polygon_area(p['polygon']); p.pop('dem')
    return rows
@app.get('/api/parcels/{i}')
def parcel(i:int,u=Depends(current)):
    with db() as c: p=get_parcel(c,i)
    p['polygon_area_m2']=polygon_area(p['polygon']); return p
@app.post('/api/parcels')
def create_parcel(v:Parcel,u=Depends(edit)):
    validate_parcel(v)
    with db() as c:
        i=c.insert('INSERT INTO parcels(name,description,polygon,dem,cell_m,soil,created) VALUES(?,?,?,?,?,?,?)',(v.name,v.description,json.dumps(v.polygon),json.dumps(v.dem),v.cell_m,json.dumps(v.soil),now())); audit(c,u,'parcela creada',{'id':i})
    return {'id':i}
@app.put('/api/parcels/{i}')
def update_parcel(i:int,v:Parcel,u=Depends(edit)):
    validate_parcel(v)
    with db() as c:
        old=get_parcel(c,i); c.execute('UPDATE parcels SET name=?,description=?,polygon=?,dem=?,cell_m=?,soil=? WHERE id=?',(v.name,v.description,json.dumps(v.polygon),json.dumps(v.dem),v.cell_m,json.dumps(v.soil),i)); audit(c,u,'parcela actualizada',{'id':i,'previous':old})
    return {'ok':True}
@app.delete('/api/parcels/{i}')
def delete_parcel(i:int,u=Depends(admin)):
    with db() as c: get_parcel(c,i); c.execute('DELETE FROM parcels WHERE id=?',(i,)); audit(c,u,'parcela eliminada',{'id':i})
    return {'ok':True}
@app.get('/api/parcels/{i}/history')
def parcel_history(i:int,u=Depends(edit)):
    with db() as c:
        get_parcel(c,i)
        return [{k:r[k] for k in ('id','user_id','action','created')} for row in c.execute("SELECT * FROM audit WHERE action LIKE 'parcela %' ORDER BY id DESC") if (r:=decode(row))['details'].get('id')==i][:100]

@app.post('/api/import-dem')
async def import_dem(file:UploadFile=File(...),u=Depends(edit)):
    raw=await file.read(20_000_001)
    if len(raw)>20_000_000: raise HTTPException(413,'Máximo 20 MB')
    try:
        if (file.filename or '').lower().endswith(('.tif','.tiff')):
            import rasterio
            from rasterio.io import MemoryFile
            from rasterio.enums import Resampling
            from rasterio.warp import transform_bounds
            with MemoryFile(raw) as m, m.open() as ds:
                if not ds.crs or not ds.crs.is_projected or ds.crs.linear_units.lower() not in ('metre','meter','metres','meters','m'): raise ValueError('GeoTIFF debe estar proyectado en metros (ej. UTM)')
                if abs(ds.transform.b)>1e-8 or abs(ds.transform.d)>1e-8 or ds.transform.a<=0 or ds.transform.e>=0: raise ValueError('DEM debe estar orientado al norte, sin rotación')
                if not np.isclose(ds.res[0],ds.res[1],rtol=.05): raise ValueError('DEM requiere píxeles cuadrados')
                factor=max(1,ds.height/256,ds.width/256); h=max(2,int(ds.height/factor)); w=max(2,int(ds.width/factor)); z=ds.read(1,out_shape=(h,w),resampling=Resampling.bilinear,masked=True)
                if np.ma.getmaskarray(z).any(): raise ValueError('Recorta las zonas NoData antes de importar')
                west,south,east,north=transform_bounds(ds.crs,'EPSG:4326',*ds.bounds)
                return {'dem':np.asarray(z).tolist(),'cell_m':float(ds.res[0]*ds.width/w),'polygon':[[north,west],[north,east],[south,east],[south,west]],'note':'Si se remuestreó, resolución aproximada.'}
        if (file.filename or '').lower().endswith('.xlsx'):
            from openpyxl import load_workbook
            ws=load_workbook(io.BytesIO(raw),read_only=True,data_only=True).active; rows=list(ws.values)
        else: rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        if rows and str(rows[0][0]).strip().lower() in ('lat','latitud','latitude'):
            from .geo import points_grid
            return points_grid(rows)
        z=np.array(rows,dtype=float)
        if z.ndim!=2 or min(z.shape)<2 or max(z.shape)>256 or not np.isfinite(z).all(): raise ValueError('Matriz 2 a 256 por lado, sin encabezado')
        return {'dem':z.tolist(),'note':'Indica tamaño de celda en metros y límites geográficos manualmente.'}
    except Exception as e: raise HTTPException(422,str(e)[:250])
class Rain(BaseModel): parcel_id:int; rain_mm:float=Field(ge=0,le=10000); duration_h:float=Field(gt=0,le=1000); started:str; ended:str=''; station:str=''; lat:float|None=None; lon:float|None=None
@app.get('/api/rainfall')
def rains(parcel_id:int|None=None, start:datetime.date|None=None, end:datetime.date|None=None,u=Depends(current)):
    if start and end and end<start: raise HTTPException(422,'Periodo inválido')
    start=start.isoformat() if start else None; end=end.isoformat() if end else None
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM rainfall WHERE (? IS NULL OR parcel_id=?) AND (? IS NULL OR substr(started,1,10)>=?) AND (? IS NULL OR substr(started,1,10)<=?) ORDER BY started DESC',(parcel_id,parcel_id,start,start,end,end))]
def rain_insert(c,v,u):
    if v.lat is not None and not -90<=v.lat<=90 or v.lon is not None and not -180<=v.lon<=180: raise HTTPException(422,'Coordenadas inválidas')
    try:
        start=datetime.datetime.fromisoformat(v.started); end=datetime.datetime.fromisoformat(v.ended) if v.ended else start+datetime.timedelta(hours=v.duration_h)
        if end<=start or not math.isclose((end-start).total_seconds(),v.duration_h*3600,abs_tol=1): raise ValueError()
    except (ValueError,TypeError): raise HTTPException(422,'Fechas inválidas')
    get_parcel(c,v.parcel_id); i=c.insert('INSERT INTO rainfall(parcel_id,rain_mm,duration_h,started,ended,station,lat,lon) VALUES(?,?,?,?,?,?,?,?)',(v.parcel_id,v.rain_mm,v.duration_h,start.isoformat(),end.isoformat(),v.station,v.lat,v.lon)); audit(c,u,'precipitación registrada',{'id':i}); return i
@app.post('/api/rainfall')
def rain(v:Rain,u=Depends(edit)):
    with db() as c: return {'id':rain_insert(c,v,u)}
@app.post('/api/rainfall/import/{parcel_id}')
async def import_rain(parcel_id:int,file:UploadFile=File(...),u=Depends(edit)):
    raw=await file.read(2_000_001)
    if len(raw)>2_000_000: raise HTTPException(413,'Máximo 2 MB')
    try:
        if (file.filename or '').lower().endswith('.xlsx'):
            from openpyxl import load_workbook
            from itertools import islice
            w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            rows=list(islice(w.active.values,1002)); w.close()
        else: rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
        if not 2<=len(rows)<=1001: raise ValueError('Se requieren 1 a 1000 eventos')
        keys=[str(x).strip().lower() for x in rows[0]]
        if len(set(keys))!=len(keys) or not {'rain_mm','duration_h','started'}<=set(keys): raise ValueError('Encabezados requeridos: rain_mm,duration_h,started')
        with db() as c:
            ids=[]
            for line,row in enumerate(rows[1:],2):
                try:
                    d={k:v for k,v in zip(keys,row) if v is not None and v!=''}
                    for key in ('started','ended'):
                        if isinstance(d.get(key),datetime.datetime): d[key]=d[key].isoformat()
                    d['parcel_id']=parcel_id; ids.append(rain_insert(c,Rain(**d),u))
                except (ValidationError,HTTPException) as e: raise ValueError(f'Fila {line}: {getattr(e,"detail",str(e))}') from e
        return {'count':len(ids),'ids':ids}
    except (ValueError,TypeError,KeyError, OSError) as e: raise HTTPException(422,str(e)[:250])
    except Exception as e: raise HTTPException(422,'Archivo inválido') from e
class Simulation(BaseModel): parcel_id:int; rainfall_id:int|None=None; name:str=Field(min_length=1,max_length=120); rain_mm:float=Field(ge=0,le=10000); duration_h:float=Field(gt=0,le=1000); thresholds:list[float]=Field(default_factory=lambda:[.25,.5,.75])
@app.post('/api/simulations')
def simulate(v:Simulation,u=Depends(analyst)):
    with db() as c:
        p=get_parcel(c,v.parcel_id); s=p['soil']; payload=v.model_dump()
        if v.rainfall_id is not None:
            r=c.execute('SELECT * FROM rainfall WHERE id=? AND parcel_id=?',(v.rainfall_id,v.parcel_id)).fetchone()
            if not r: raise HTTPException(422,'Evento no pertenece a la parcela')
            payload.update(rain_mm=r['rain_mm'],duration_h=r['duration_h'])
        try: result=analyze(p['dem'],p['cell_m'],payload['rain_mm'],payload['duration_h'],float(s.get('cn',75)),float(s.get('infiltration_mm_h',10)),float(s.get('permeability',1)),float(s.get('cover',0)),thresholds=v.thresholds)
        except ValueError as e: raise HTTPException(422,str(e))
        payload['parcel_snapshot']={'name':p['name'],'polygon':p['polygon'],'cell_m':p['cell_m'],'soil':s}
        i=c.insert('INSERT INTO simulations(parcel_id,rainfall_id,name,payload,result,created) VALUES(?,?,?,?,?,?)',(v.parcel_id,v.rainfall_id,v.name,json.dumps(payload),json.dumps(result),now())); audit(c,u,'simulación ejecutada',{'id':i})
    return {'id':i,'result':result,'payload':payload,'name':v.name}
@app.get('/api/simulations')
def simulations(parcel_id:int|None=None,u=Depends(current)):
    with db() as c: rows=[decode(r) for r in c.execute('SELECT * FROM simulations WHERE (? IS NULL OR parcel_id=?) ORDER BY id DESC',(parcel_id,parcel_id))]
    for r in rows: r['summary']=r.pop('result')['summary']
    return rows
def get_sim(i):
    with db() as c: r=decode(c.execute('SELECT * FROM simulations WHERE id=?',(i,)).fetchone())
    if not r: raise HTTPException(404,'Simulación no encontrada')
    return r
@app.get('/api/simulations/{i}')
def simulation(i:int,u=Depends(current)): return get_sim(i)
@app.get('/api/compare/{a}/{b}')
def compare(a:int,b:int,u=Depends(current)):
    x,y=get_sim(a),get_sim(b); rx,ry=x['result'],y['result']; sx,sy=rx['summary'],ry['summary']
    same=(x['parcel_id']==y['parcel_id'] and x['payload'].get('parcel_snapshot') is not None and y['payload'].get('parcel_snapshot') is not None and all(x['payload']['parcel_snapshot'].get(k)==y['payload']['parcel_snapshot'].get(k) for k in ('polygon','cell_m')) and rx['elevation']==ry['elevation'])
    out={'same_grid':same,'runoff_delta_m3':sy['runoff_m3']-sx['runoff_m3'],'rain_delta_mm':sy['rain_mm']-sx['rain_mm']}
    if same:
        cell=x['payload']['parcel_snapshot']['cell_m']; out['changed_route_cells']=int(np.any(np.array(rx['direction'])!=np.array(ry['direction']),axis=2).sum()); out['flow_delta_m3']=(np.array(ry['flow_m3'])-np.array(rx['flow_m3'])).round(5).tolist()
        out['flood_class_changed_m2']=float((np.array(rx['flood_class'])!=np.array(ry['flood_class'])).sum()*cell**2)
        out['erosion_class_changed_m2']=float((np.array(rx['erosion_class'])!=np.array(ry['erosion_class'])).sum()*cell**2)
        out['same_thresholds']=x['payload'].get('thresholds',[.25,.5,.75])==y['payload'].get('thresholds',[.25,.5,.75])
    return out
@app.get('/api/audit')
def history(u=Depends(admin)):
    with db() as c: return [decode(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]
@app.get('/api/backup')
def backup(u=Depends(admin)):
    if PG:
        raw=json.dumps(dump_json(),ensure_ascii=False).encode()
        return StreamingResponse(io.BytesIO(raw),media_type='application/json',headers={'Content-Disposition':'attachment; filename=agro-backup.json'})
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/'backup.sqlite3'
        with db() as c:
            dst=sqlite3.connect(path)
            try: c.raw.backup(dst)
            finally: dst.close()
        raw=path.read_bytes()
    return StreamingResponse(io.BytesIO(raw),media_type='application/octet-stream',headers={'Content-Disposition':'attachment; filename=agro-backup.sqlite3'})
@app.get('/api/simulations/{i}/report/{fmt}')
def report(i:int,fmt:str,u=Depends(current)):
    r=get_sim(i); result=r['result']; b=io.BytesIO(); summary=result['summary']
    if fmt=='xlsx':
        from openpyxl import Workbook
        w=Workbook(); s=w.active; s.title='Resumen'; s.append(['Simulación',r['name']]); s['B1'].data_type='s'; s.append(['Método',result['method']]); s.append(['Indicador','Valor'])
        for k,v in summary.items(): s.append([k,json.dumps(v) if isinstance(v,list) else v])
        for key in ['elevation','slope','accumulation','flow_m3','flood','erosion']:
            ws=w.create_sheet(key)
            for row in result[key]: ws.append(row)
        w.save(b); mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    elif fmt=='pdf':
        from reportlab.pdfgen import canvas
        from reportlab.lib.colors import Color
        from reportlab.lib.utils import simpleSplit
        c=canvas.Canvas(b,pagesize=(595,842)); c.setTitle('Informe AgroEscorrentía'); c.setFont('Helvetica-Bold',18); c.drawString(40,795,'AgroEscorrentía | Informe técnico'); c.setFont('Helvetica',11); c.drawString(40,770,r['name'][:80]); y=745
        for k,v in summary.items():
            if isinstance(v,list): continue
            c.drawString(40,y,f'{k}: {v:.3f}' if isinstance(v,(int,float)) else f'{k}: {v}'); y-=19
        for line in simpleSplit(result['method'],'Helvetica',10,510): c.drawString(40,y,line); y-=14
        c.showPage()
        for key,label in [('elevation','Elevación'),('slope','Pendientes'),('accumulation','Acumulación'),('flood','Susceptibilidad a inundación'),('erosion','Susceptibilidad a erosión')]:
            a=np.asarray(result[key]); h,w=a.shape; lo=float(a.min()); hi=float(a.max()); cell=min(510/w,600/h); c.setFont('Helvetica-Bold',16); c.drawString(40,790,label)
            for rr in range(h):
                for cc in range(w):
                    t=float((a[rr,cc]-lo)/(hi-lo or 1)); c.setFillColor(Color(t,.65*(1-t),1-t)); c.rect(40+cc*cell,750-(rr+1)*cell,cell+.1,cell+.1,stroke=0,fill=1)
            c.setFillColor(Color(0,0,0)); c.setFont('Helvetica',10); c.drawString(40,750-h*cell-20,f'Rango: {lo:.3f} a {hi:.3f} | Azul: mínimo; rojo: máximo'); c.showPage()
        c.save(); mime='application/pdf'
    else: raise HTTPException(404,'Formato no soportado')
    b.seek(0); return StreamingResponse(b,media_type=mime,headers={'Content-Disposition':f'attachment; filename=simulacion-{i}.{fmt}'})
app.mount('/',StaticFiles(directory=ROOT/'static',html=True),name='frontend')
