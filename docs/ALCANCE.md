# Matriz de alcance frente al enunciado

No confundir cobertura de los 11 módulos con cumplimiento de los 106 subrequerimientos. Esta es una base funcional y extensible. Las limitaciones deben declararse en la exposición.

| Requisito | Implementación inicial | Pendiente / limitación |
|---|---|---|
| RF-01 | CRUD parcelas, coordenadas, polígono Leaflet, área aproximada, selección | Importar puntos irregulares y otros formatos; malla regular lat/lon/elevación ya soportada; recorte espacial; validación topológica |
| RF-02 | Importar DEM GeoTIFF/CSV/XLSX, raster de elevación, visualización 3D con rotación/zoom/inclinación, pendientes y depresiones | Verificación vertical y georreferenciación exacta, vista 3D sobre mapa base |
| RF-03 | Textura, infiltración, permeabilidad, cultivo, cobertura, prácticas, actualización, auditoría | Taxonomía de suelos ampliada; historial visual básico disponible |
| RF-04 | Registro manual de lluvia, intensidad calculada, estación y coordenadas, historial | Estaciones como entidades independientes; importación masiva y filtros por periodo disponibles |
| RF-05 | D8, pendiente de máximo descenso, acumulación y flechas sobre raster | Tratamiento de llanuras, relleno de depresiones, extracción de cauces y trayectorias vectoriales; líneas de flujo 3D disponibles |
| RF-06 | SCS-CN, pérdidas/infiltración estimada, volumen y caudal orientativo, escenarios y capas | Calibración con datos reales; evolución temporal, hidrogramas y profundidad. La intensidad/duración no modifica directamente el volumen SCS-CN con igual lluvia acumulada y CN |
| RF-07 | Capas raster de pendiente, acumulación, flujo, elevación y susceptibilidad; PNG/PDF; color sobre malla 3D | Superposición georreferenciada exacta sobre cartografía/satélite y simbología GIS avanzada |
| RF-08 | Depresiones, índices heurísticos de inundación y erosión, superficie por nivel | Aportes de predios externos, desbordamiento, validación de riesgo |
| RF-09 | Historial, comparación por parcela, lluvia y volumen, gráfica de barras | Filtros por temporadas; comparación de cambios de rutas y clases disponible para mallas idénticas |
| RF-10 | Informes PDF con resumen y mapas, Excel con matrices y datos | Plantillas técnicas más completas y gráficas incorporadas al informe |
| RF-11 | Login/logout, cinco roles, gestión de usuarios (API CRUD), auditoría, respaldo manual | Permisos por parcela, HTTPS, configuración efectiva del horario de respaldo en servidor y endurecimiento; edición de usuarios y script de respaldos disponibles |

## Decisiones y límites del cálculo

SCS-CN: S = 25400/CN - 254 (mm); Ia = 0.2 S; Q = (P-Ia)^2/(P+0.8S) cuando P > Ia, y cero en caso contrario. Se aplica un ajuste demostrativo CN - 10*cobertura, no una tabla oficial calibrada: sustituir por valores CN justificados de uso/cobertura, grupo hidrológico y condición antecedente. Volumen estimado = Q/1000 por el área de la malla. La infiltración se estima por tasa, permeabilidad y duración limitada a las pérdidas; las pérdidas restantes incluyen abstracciones. No se resta infiltración dos veces. D8 dirige cada celda al vecino con mayor descenso por distancia y acumula las contribuciones de aguas arriba. Las clases relativas no equivalen a probabilidades de inundación o erosión. El caudal racional utiliza una aproximación C=Q/P y es orientativo: comprobar tiempo de concentración y condiciones de aplicabilidad. La marca de superficie pequeña no garantiza que sea aplicable.

## Revisión 1.2

La malla de puntos debe ser completa, regular y casi cuadrada en metros; la conversión métrica es aproximada. La importación de lluvia es atómica y admite hasta mil filas. Los umbrales de susceptibilidad son parámetros de clasificación heurística, no criterios de riesgo calibrados. La comparación de rutas en mallas idénticas tendrá cero cambios si el relieve y el algoritmo D8 son iguales, aunque cambie la precipitación.
