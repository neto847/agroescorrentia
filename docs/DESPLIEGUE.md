# Despliegue: frontend Vercel + backend AWS EC2 (no ejecutado)

## Frontend (Vercel, a cargo de Codex o un integrante)

1. Publicar el repositorio sin `.env`, claves privadas ni datos SQLite.
2. Importar el repositorio en Vercel y elegir `static` como Root Directory. Framework Preset: Other; sin compilación; Output Directory: `.`. La interfaz usa rutas relativas `/api` y no requiere Node para ejecutarse.
3. Antes del despliegue funcional, reemplazar `https://api.example.invalid` en `static/vercel.json` por el origen HTTPS público real de AWS (sin `/api` final). El dominio `.invalid` es deliberadamente no operativo; no usarlo en producción.
4. Vercel reenvía `/api/:path*` al backend por HTTPS; no se necesita habilitar CORS global. No incluir secretos en el frontend. Las respuestas API se marcan `private, no-store`.
5. Desplegar. Si aún no existe el origen AWS, se puede publicar una vista preliminar estática, pero no funcionarán login ni simulaciones. Para archivos grandes, comprobar límites de tamaño/tiempo y realizar una prueba real de carga DEM en Vercel.
6. Verificar `https://<frontend>.vercel.app/api/health`, login, consultas, carga de CSV/GeoTIFF, simulación, PDF/Excel y logout. Comprobar que las rutas privadas devuelven 401 sin token.

## Backend y base de datos (AWS EC2)

Una EC2 Linux con almacenamiento persistente aloja la API y SQLite; el frontend público se sirve desde Vercel. FastAPI conserva una copia estática para pruebas locales. Los tres integrantes documentan sus partes: frontend y acceso web, API/proceso, persistencia y respaldo. No expongas el archivo SQLite por HTTP. No se han creado recursos en la cuenta AWS de nadie. Los nombres de servicios y las políticas institucionales deben verificarse en el laboratorio.

1. Crear instancia Linux compatible con Python 3.11/3.12 o Docker. Usar una clave SSH privada propia y restringir SSH a la IP de administración. Crear reglas de seguridad para HTTP/HTTPS solo si se necesita acceso público. No publicar el puerto 8000 sin protección.
2. Clonar o transferir el código sin `.env`, claves ni bases de datos. Instalar Docker y Compose siguiendo la documentación de la distribución utilizada. Copiar `.env.example` a `.env`; generar una contraseña fuerte, `SEED_DEMO=0`. No mostrar el valor durante grabación.
3. Ejecutar `docker compose up -d --build`. Comprobar `docker compose ps` y `docker compose logs --tail=50`. La aplicación escucha únicamente en 127.0.0.1:8000.
4. Para verificar en privado: desde el equipo local ejecutar `ssh -L 8000:127.0.0.1:8000 usuario@IP` (con la clave y usuario correctos), luego abrir http://localhost:8000. Para conectar Vercel, configurar un proxy inverso (p. ej. Nginx) con HTTPS y un dominio válido; el proxy reenvía a 127.0.0.1:8000. No enviar credenciales por HTTP público. Si no dispones de dominio/TLS, conserva la demostración privada mediante túnel SSH.
5. Verificar interfaz, Swagger, registro de parcela, simulación e informe. Cerrar sesión y comprobar que una ruta privada responde 401 sin token.
6. Persistencia: `docker compose down` no debe eliminar el volumen. No utilizar `down -v` salvo que se desee borrar los datos. Descargar un respaldo autenticado y probar restauración en entorno separado. Programar respaldos protegidos de acuerdo con el proveedor.
7. Documentar URL final, fecha, arquitectura y evidencias de cada integrante. No afirmar que el despliegue existe hasta comprobarlo.

## Git

Puedes iniciar un repositorio con `git init`, agregar el código con `git add .` y `git commit -m "Implementación inicial de AgroEscorrentía"`. No se ha generado historial ficticio ni publicado un repositorio. Para trabajar en equipo, conviene dividir frontend, backend y datos, revisar cambios y hacer commits de trabajo reales.

## Respaldo automatizable (1.2)

El contenedor incluye el script `scripts/backup.py`. En el servidor, ejecutar `docker compose exec -T web python scripts/backup.py` y comprobar el archivo en `/app/data/backups`. Programar este comando diariamente mediante cron del usuario que administra Docker, usando la ruta absoluta del proyecto. Conserva 14 copias por defecto; copia cifrada fuera de la instancia recomendada. Una copia en el mismo volumen no protege contra pérdida de la instancia. No ejecutar `down -v`. El endpoint `/api/health` no revela datos y permite comprobar el servicio. La configuración Docker exige una contraseña de al menos 16 caracteres para una BD nueva; no sustituye credenciales existentes.

## Despliegue actual: Render + Neon (7 dic 2026)

- Backend (Docker, plan Free, región Ohio): https://agroescorrentia.onrender.com — `/api/health` y `/docs` verificados.
- Base de datos: PostgreSQL en Neon (AWS us-east-2). La app la usa cuando existe `DATABASE_URL` (cadena *pooled*); sin ella usa SQLite local.
- Variables en Render: `AGRO_PRODUCTION=1`, `SEED_DEMO=0`, `DATABASE_URL`, `ADMIN_PASSWORD` (16+ caracteres). Nunca se suben a Git.
- `static/vercel.json` reenvía `/api` a la URL de Render. El plan Free se duerme tras inactividad: la primera petición puede tardar ~50 s.
- Este bloque sustituye al plan de AWS EC2 descrito arriba.

## Actualización de estado (anterior)

El frontend ya fue publicado en https://agroescorrentia.vercel.app (READY en Vercel). Falta verificar su integración con AWS. El backend y la base de datos serán desplegados por Codex con autorización del usuario. ChatGPT coordinará la actualización del frontend existente. Ver PROMPT_CODEX.txt.
