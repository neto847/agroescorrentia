> **Entrega a Codex:** leer primero `AGENTS.md` y `PROMPT_CODEX.txt`. El PDF original está en `docs/REQUERIMIENTOS_ORIGINALES.pdf`. El frontend ya se publicó en Vercel; AWS y la integración pública siguen pendientes. Las instrucciones vigentes prevalecen sobre cualquier nota histórica.

# AgroEscorrentía 1.2

Plataforma web académica para analizar el escurrimiento superficial del agua de lluvia en terrenos agrícolas. Implementación inicial funcional local; no es un modelo hidrodinámico calibrado ni una herramienta certificada de predicción de inundaciones.

## Arranque rápido (Windows)

Instala Python 3.11 o 3.12. Abre PowerShell dentro de esta carpeta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Abre http://localhost:8000. Acceso **exclusivo para prueba local**: `admin` / `AgroDemo2026!`. La BD se genera automáticamente. La parcela inicial es sintética. Para producción, configura una contraseña única y `SEED_DEMO=0` antes del primer arranque; modificar la variable no cambia una cuenta ya creada. El mapa geográfico usa Leaflet y OpenStreetMap (requiere internet); el raster y la vista 3D no dependen de estos servicios. Swagger: http://localhost:8000/docs.

## Demostración recomendada

1. Inicia sesión. Abre Parcelas y suelo y consulta la parcela de demostración o crea una nueva. Importa un DEM CSV/XLSX de elevaciones rectangulares sin encabezados, o GeoTIFF UTM con píxeles cuadrados, sin NoData, orientado al norte.
2. Registra una lluvia de 60 mm durante 2 h.
3. Ejecuta una simulación usando el evento registrado. Alterna elevación, pendiente, acumulación, flujo, inundación y erosión; rota e inclina el terreno 3D.
4. Ejecuta otro escenario con 100 mm y compara el volumen de escurrimiento.
5. Exporta un mapa PNG, un informe PDF o Excel. Desde Administración crea un usuario de consulta y descarga un respaldo.

## Arquitectura

- Frontend: HTML, CSS, JavaScript, Canvas 2D con proyección de terreno 3D y Leaflet.
- Backend: FastAPI; API REST y Swagger, NumPy para D8 y SCS-CN; Rasterio para DEM; ReportLab y openpyxl para informes.
- Persistencia: SQLite con tablas de usuarios, sesiones, parcelas, precipitaciones, simulaciones y auditoría. Los resultados se guardan como JSON. Roles con autorización en el servidor; contraseñas PBKDF2 y sesiones aleatorias con expiración.
- Despliegue: Dockerfile y Compose opcionales. Servir frontend y API bajo el mismo origen simplifica el proyecto. No requiere tres servidores independientes.

## Pruebas

```bash
python -m pip install pytest httpx
python -m pytest -q
```

Revisión 1.2: 25 pruebas Python y 3 pruebas JavaScript con DOM/Canvas simulados aprobadas. Para ejecutar las pruebas de JavaScript, usa `node --test tests/test_frontend.cjs`. Consulta `docs/PRUEBAS.md` para ver los resultados, las correcciones y cómo ejecutar la prueba visual automatizada en tu equipo. El navegador de revisión bloqueó el acceso al servidor local; no se verificó visualmente ni se realizó un despliegue remoto.

## Modelo y alcance

Consulta `docs/ALCANCE.md`, `docs/DESPLIEGUE.md` y `docs/VIDEOS.md`. El volumen corresponde a la malla rectangular DEM completa, no a un recorte exacto por el polígono; se reporta por separado la superficie aproximada delimitada. Para análisis real, utiliza un DEM recortado y verifica resolución, sistema de coordenadas, CN y los parámetros del terreno. D8 usa descenso estricto: los sumideros retienen acumulación, no simula profundidad, desborde ni velocidad. Las clases de susceptibilidad son heurísticas relativas y no mapas de peligro validados. La vista 3D utiliza exageración vertical. No existe control de acceso por propietario de parcela: todos los usuarios autenticados pueden consultar los registros. La cuenta demo debe sustituirse antes de publicar. La base de datos SQLite es suficiente para una demostración; considerar PostgreSQL/PostGIS y autenticación endurecida para producción real.

## Cambios 1.2

Importación de coordenadas de una malla regular (`lat,lon,elevacion`), importación transaccional de lluvias CSV/XLSX, filtros por fechas, umbrales configurables, comparación espacial de simulaciones sobre una malla idéntica, historial de parcelas, edición de usuarios, líneas de flujo sobre vista 3D, comprobación de salud y respaldo en línea con rotación. Las comparaciones de clases requieren umbrales iguales para una interpretación directa. Consulta `docs/PENDIENTES_CODEX.md` antes de entregar.

## Despliegue separado (v1.3)

Vercel aloja `static/`; AWS EC2 aloja FastAPI y SQLite. Configura el origen HTTPS real en `static/vercel.json` antes de publicar. Consulta `docs/DESPLIEGUE.md`. El modo local sigue funcionando sin Vercel. No se han creado recursos ni publicado el sistema.
