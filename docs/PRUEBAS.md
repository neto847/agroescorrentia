# Evidencia de pruebas — revisión 1.2

## Resultados ejecutados

- Python: `python -m pytest -q` — **25 casos aprobados**.
- JavaScript: `node --check static/app.js` — sin errores sintácticos.
- Node.js: `node --test tests/test_frontend.cjs` — **3 casos aprobados**. Utiliza DOM y Canvas simulados; no equivale a una prueba visual en navegador.

| Área | Evidencia |
|---|---|
| SCS-CN | Cuatro casos de referencia, incluyendo lluvia cero y CN 100. |
| D8 | Conservación de volumen y contribuciones, descenso estricto, terreno plano, depresión y malla de 256 × 256. |
| API | CRUD de parcela, lluvia, simulación, exportación y borrado en cascada. |
| Validación | DEM mal formado, coordenadas y polígonos inválidos, CN fuera de rango y fechas incoherentes. |
| Importación | CSV y XLSX válidos; GeoTIFF UTM aceptado y CRS geográfico rechazado; archivos inválidos rechazados. |
| Seguridad | Autenticación, cinco roles, permisos de escritura y administración, revocación de sesión tras cambio de credenciales y logout. |
| Persistencia | SQLite y comprobación `PRAGMA integrity_check` en respaldo descargado. |
| Reportes | PDF generado con páginas de mapas; Excel abierto y celdas verificadas, incluida protección contra fórmulas en el nombre. |
| Interfaz | Escapado de texto, paleta, dibujo de siete capas, proyección 3D en tres ángulos y terreno plano de resolución máxima (Canvas simulado). |

## Correcciones realizadas

- Revocación de sesiones cuando un administrador modifica una cuenta y comprobación del esquema Bearer.
- Rechazo de polígonos sin superficie y de fechas de lluvia incompatibles con la duración declarada.
- El nombre de simulación se exporta como texto en Excel aunque comience con `=`.
- Se actualiza el polígono existente al importar un DEM; el botón de limpieza funciona también sin Leaflet.
- Se retiró la contraseña de demostración de la pantalla de inicio; sigue documentada para uso local.

## Prueba visual pendiente

El Chromium disponible en el entorno de revisión devolvió `net::ERR_BLOCKED_BY_ADMINISTRATOR` al abrir el servidor local. No se deshabilitó esa política. No se han certificado el aspecto gráfico, las descargas del navegador ni la interacción real con Leaflet. Se incluye una prueba automatizada de navegador para correr en un equipo permitido:

```bash
python -m pip install playwright pytest httpx
python -m playwright install chromium
python tests/browser_smoke.py
```

El script levanta una instancia local aislada, recorre el flujo principal y guarda capturas en `.qa/`. Prueba el modo sin servicios cartográficos externos. Complementar manualmente con internet: carga de teselas, dibujo de polígonos, importación GeoTIFF y comparación visual de las capas. Confirmar en escritorio y móvil.

## No verificado

- Despliegue real en AWS o equivalente, Docker y HTTPS.
- Exactitud hidrológica con datos medidos, calibración del CN y recorte espacial preciso.
- Cumplimiento de todos los subrequerimientos del PDF. Consultar `ALCANCE.md`; las pruebas exitosas verifican el alcance implementado, no las funciones pendientes.

## Regresión 1.2

Nuevos casos: salud HTTP, importación de puntos con coordenadas, importación de lluvias CSV/XLSX y atomicidad de registros, filtros temporales, comparación espacial/umbrales, respaldo con integridad y rotación. Chromium se volvió a intentar y devolvió la misma política de bloqueo. Los cambios de interfaz se verificaron sintácticamente y con las pruebas Canvas; aún requieren prueba visual real.

## v1.3: separación Vercel/AWS

Pruebas ejecutadas: `python -m pytest -q` (27 aprobadas) y `node --test tests/test_frontend.cjs` (3 aprobadas). Se verificó la correspondencia de rutas del rewrite y la política no-store en respuestas de la API. No se realizó un despliegue real ni una prueba de red entre Vercel y AWS. El destino HTTPS es un marcador pendiente de configurar.
