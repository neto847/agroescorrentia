# Entrega a Codex: tareas restantes por prioridad

Trabajar sobre la versión 1.3, sin reescribir lo funcional. Aplicar el alcance vigente de PROMPT_CODEX.txt y AGENTS.md para AWS. Leer README, ALCANCE y PRUEBAS junto con el PDF original. No declarar cumplimiento total por el número de pruebas.

1. Ejecutar en el equipo real `python -m pytest -q`, `node --test tests/test_frontend.cjs` y `python tests/browser_smoke.py` con Playwright instalado; revisar flujo completo y diseño en escritorio y móvil, incluyendo nuevas importaciones, edición de usuarios, umbrales y comparación espacial. Corregir únicamente problemas reproducibles.
2. Incorporar permisos por parcela (productores/usuarios de consulta), protección contra fuerza bruta y verificación de que todas las rutas, informes y comparaciones respeten la autorización. Asegurar que no se revelen datos entre propietarios. Revisar protección de sesión y seguridad antes de publicar.
3. Mejorar georreferenciación: conservar CRS/transformación original, recortar DEM por polígono, distinguir NoData y validar el área; superponer resultados georreferenciados en mapa y modelo 3D. Los DEM irregulares requieren un método de interpolación documentado, no datos inventados.
4. Mejorar tratamiento de llanuras y depresiones, drenajes/cauces y aportes externos, comparación espacial y reportes; mantener distinción explícita entre resultados estimados y mediciones. No presentar susceptibilidad relativa como riesgo validado. Verificar los métodos con un caso de referencia independiente y datos reales si están disponibles; no inventar mediciones.
5. Completar estaciones meteorológicas, filtros temporales y reportes según matriz. Comprobar imagen Docker y persistencia de volumen en un entorno local autorizado. Desplegar AWS conforme al alcance vigente y documentar HTTPS y respaldo fuera de la instancia.
6. Actualizar matriz RF-01 a RF-11 por subrequisito y marcar individualmente implementado/probado/pendiente. Entregar pruebas reproducibles, documentación y lista de cambios, no credenciales ni historial de commits inventado. Priorizar los requisitos principales RF-06/RF-07 y los de prioridad alta.

Si los créditos son limitados, comenzar por los puntos 1 y 2, y después el recorte espacial y la georreferenciación del punto 3. Codex realizará el despliegue autorizado de AWS y documentará los pasos; los estudiantes comprenderán y demostrarán el procedimiento real en sus videos.

## Alcance vigente del despliegue

El frontend v1.3 fue publicado en https://agroescorrentia.vercel.app y Vercel informó estado READY. No se ha verificado todavía la integración con AWS. Completa el backend y la base de datos en AWS Academy/EC2 con autorización del usuario, siguiendo PROMPT_CODEX.txt. No publiques un nuevo proyecto en Vercel. Entrega la URL HTTPS y la carpeta static final a ChatGPT para conectar el frontend existente.
