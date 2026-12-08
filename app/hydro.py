"""Educational runoff estimates. DEM routing uses D8 without depression filling."""
import numpy as np


def analyze(dem, cell_m, rain_mm, duration_h, cn, infiltration_mm_h, permeability=1.0, cover=0.0, thresholds=(.25,.5,.75)):
    z = np.asarray(dem, dtype=float)
    if z.ndim != 2 or min(z.shape) < 2 or max(z.shape) > 256 or not np.isfinite(z).all():
        raise ValueError('DEM rectangular, finito, entre 2 y 256 celdas por lado')
    if not (0 < cell_m <= 10000 and 0 <= rain_mm <= 10000 and 0 < duration_h <= 1000 and 1 <= cn <= 100 and 0 <= infiltration_mm_h <= 10000 and 0 <= permeability <= 1 and 0 <= cover <= 1):
        raise ValueError('Parámetros hidrológicos fuera de rango')
    if len(thresholds)!=3 or not 0<thresholds[0]<thresholds[1]<thresholds[2]<1: raise ValueError("Umbrales: tres valores crecientes entre 0 y 1")
    h,w=z.shape
    dst=np.full((h,w,2),-1,dtype=int)
    slope=np.zeros_like(z)
    for dr,dc in [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]:
        r0,r1=max(0,-dr),min(h,h-dr); c0,c1=max(0,-dc),min(w,w-dc)
        base=z[r0:r1,c0:c1]; neigh=z[r0+dr:r1+dr,c0+dc:c1+dc]
        drop=(base-neigh)/(cell_m*np.hypot(dr,dc)); old=slope[r0:r1,c0:c1]
        take=drop>old; old[take]=drop[take]
        rr,cc=np.indices(base.shape); view=dst[r0:r1,c0:c1]; view[take]=np.column_stack((rr[take]+r0+dr,cc[take]+c0+dc))
    # A uniform event runoff depth from the SCS-CN method; losses include interception, storage and infiltration.
    effective_cn=float(np.clip(cn-10*cover,1,100))
    s=25400/effective_cn-254; ia=0.2*s
    q=(rain_mm-ia)**2/(rain_mm+0.8*s) if rain_mm>ia and rain_mm+0.8*s>0 else 0.0
    # Separate infiltration estimate, capped by total modeled losses. Never double-subtract it from SCS-CN runoff.
    infil=min(max(0,rain_mm-q),infiltration_mm_h*permeability*duration_h)
    accum=np.ones_like(z); flow=np.full_like(z,q/1000*cell_m**2)
    for idx in np.argsort(z.ravel())[::-1]:
        r,c=divmod(int(idx),w); nr,nc=dst[r,c]
        if nr>=0:
            accum[nr,nc]+=accum[r,c]; flow[nr,nc]+=flow[r,c]
    slope_pct=slope*100
    norm=np.log1p(accum)/np.log1p(accum.max())
    sink=(dst[:,:,0]<0); interior=sink.copy(); interior[[0,-1],:]=False; interior[:,[0,-1]]=False
    # Relative screening indicators, not calibrated flood depths or erosion predictions.
    flood=np.clip(0.65*norm+0.35*interior,0,1)*min(1,q/20)
    erosion=np.clip(0.6*np.minimum(slope_pct/30,1)+0.4*norm,0,1)*(1-cover)*min(1,q/20)
    area=h*w*cell_m**2; intensity=rain_mm/duration_h
    # Rational method approximation only for small basins and appropriate storm duration.
    peak=(q/rain_mm)*intensity*area/3_600_000 if rain_mm else 0
    def levels(a): return np.digitize(a,thresholds).astype(int)
    def stats(a): return [float((a==i).sum()*cell_m**2) for i in range(4)]
    return dict(elevation=z.tolist(), slope=slope_pct.round(4).tolist(), direction=dst.tolist(), accumulation=accum.astype(int).tolist(), flow_m3=flow.round(5).tolist(), flood=flood.round(4).tolist(), erosion=erosion.round(4).tolist(), flood_class=levels(flood).tolist(), erosion_class=levels(erosion).tolist(), depressions=interior.astype(int).tolist(), summary=dict(area_m2=area, min_elevation=float(z.min()), max_elevation=float(z.max()), mean_slope_pct=float(slope_pct.mean()), rain_mm=rain_mm,intensity_mm_h=intensity,runoff_mm=float(q), runoff_m3=float(q/1000*area), infiltration_mm=float(infil), other_losses_mm=float(max(0,rain_mm-q-infil)), peak_m3_s=float(peak), peak_applicable=bool(area<=200000), terminal_volume_m3=float(flow[sink].sum()), flood_area_m2=stats(levels(flood)), erosion_area_m2=stats(levels(erosion)), effective_cn=effective_cn), method='SCS-CN (Ia=0.2S) + D8; susceptibilidad relativa, sin calibración. El método racional es orientativo y requiere verificar duración respecto al tiempo de concentración.')
