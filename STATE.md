# Estado de LinguaChat 1.0 · PR #140

La base de revisión es main en `a24afd4`. La [PR #140](https://github.com/Interwtk/LinguaChat/pull/140) contiene cambios candidatos. Las mediciones por commit y los dos ciclos finales se registran en la PR, sin crear otro commit para publicar un resultado. Antes de continuar comprobar su estado y SHA. El entorno Codex Cloud figura disponible sobre main. La ejecución de este bloque usa GitHub Actions, sin depender de un checkout del propietario.

## Evidencia

- [Base de la migración](https://github.com/Interwtk/LinguaChat/actions/runs/49294240609). QA verde sobre a24afd4. La historia P3 se conserva.
- [Reproducción sintética](https://github.com/Interwtk/LinguaChat/actions/runs/49350895749) en 83005da. Fallaron los 14 casos nuevos del backend y 4 de 27 casos de reintento. El primer ajuste dejó un error de limpieza de una prueba que afectó a 81 casos posteriores. Se aisló el estado de Starlette, conservando las aserciones.
- [Revisión 551b691](https://github.com/Interwtk/LinguaChat/actions/runs/49352135186). Backend con 1961 aprobadas y 28 omitidas. Se sustituyó una ejecución parcial al avanzar la rama. No contar comprobaciones interrumpidas como ciclos limpios.
- [Revisión 6d47c0e](https://github.com/Interwtk/LinguaChat/actions/runs/49352858800). Backend con 1973 aprobadas y 28 omitidas. check:all 120/120 y build con salida 0, 27 de recuperación, 7 de claves públicas, 7 de sesión e integridad 30/30. En borrador se omitieron los dos trabajos de evidencia formal. La revisión posterior añade cuotas con almacén simulado, control al finalizar JSON, inventario SQL minimizado y continuidad. Los recuentos intermedios no acreditan esa revisión.
- Sin medición de conjuntos sellados, pruebas de cuentas reales, consultas a Supabase, llamadas de IA de pago, modificaciones de producción o escritura en ramas históricas.

## Operación

[AGENTS.md](AGENTS.md) y [guía de Cloud](docs/project/CODEX-CLOUD.md) para ejecución. Mantener proveedor local, JWT y pagos apagados. El control de despliegue Git desactiva main y la rama temporal de esta revisión. La antigua PR #123 se fusionó, quedan pruebas de datos pendientes. No iniciar workers retirados.

La versión no está lista para lanzamiento. Consultar [seguridad](SECURITY.md), [prioridades](TASKS.md) y [fases](ROADMAP.md). Se requiere autorización y revisión humana antes de cambiar los límites actuales.
