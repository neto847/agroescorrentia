"""Import a complete regular latitude/longitude sample grid. No invented elevations."""
import math
import numpy as np

def points_grid(rows):
    keys=[str(x).strip().lower() for x in rows[0]]
    if len(keys)!=3 or keys[1] not in ('lon','longitud','longitude') or keys[2] not in ('elevacion','elevación','elevation','altitud','z'): raise ValueError('Encabezado: lat,lon,elevacion')
    points={}
    for row in rows[1:]:
        if len(row)!=3: raise ValueError('Cada punto requiere latitud,longitud,elevación')
        lat,lon,z=map(float,row)
        if not(-89<lat<89 and -180<lon<180 and math.isfinite(z)): raise ValueError('Punto inválido')
        if (lat,lon) in points: raise ValueError('Punto duplicado')
        points[lat,lon]=z
    ys=sorted({p[0] for p in points},reverse=True); xs=sorted({p[1] for p in points})
    if not(2<=len(xs)<=256 and 2<=len(ys)<=256 and len(points)==len(xs)*len(ys)): raise ValueError('Se requiere una malla rectangular completa de 2 a 256 puntos por lado')
    dy=-np.diff(ys); dx=np.diff(xs)
    if not np.allclose(dy,dy[0],rtol=.01,atol=1e-9) or not np.allclose(dx,dx[0],rtol=.01,atol=1e-9): raise ValueError('La malla debe tener intervalos regulares')
    my=float(dy[0])*111195; mx=float(dx[0])*111195*math.cos(math.radians(sum(ys)/len(ys)))
    if not math.isclose(mx,my,rel_tol=.05) or max(mx,my)>10000: raise ValueError('Se requieren celdas aproximadamente cuadradas en metros')
    n,s=ys[0]+dy[0]/2,ys[-1]-dy[0]/2; w,e=xs[0]-dx[0]/2,xs[-1]+dx[0]/2
    if not(-90<s<n<90 and -180<w<e<180): raise ValueError('Límites de malla inválidos')
    return {'dem':[[points[y,x] for x in xs] for y in ys],'cell_m':(mx+my)/2,'polygon':[[n,w],[n,e],[s,e],[s,w]],'note':'Malla de puntos regular; resolución métrica aproximada. No se interpolaron elevaciones.'}
