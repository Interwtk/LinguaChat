# Trabajo para 1.0

## En revisión

- [ ] LC-SEC-002 · Codex · [PR #140](https://github.com/Interwtk/LinguaChat/pull/140). Verificar los dos ciclos sobre el mismo commit, revisar el diff y obtener revisión humana. Registrar los enlaces en la PR sin cambiar el commit probado.

## Siguientes tareas por prioridad

1. Confirmar con el responsable los criterios originales de G5 y G6. Mantener la prueba de cambio de cuenta durante fetch, lectura JSON y renovación.
2. Validar con infraestructura autorizada el almacenamiento compartido para revocación y cuotas. Las pruebas de concurrencia y límites usan dos instancias de la política con un almacén simulado. No habilitar el proveedor ni almacenar identificadores en logs.
3. Completar el control de sesión en navegador, cachés, cabeceras del documento y CSRF. Mantener recuperación PKCE e impedir que el cambio de cuenta revele respuestas de la anterior.
4. Revisar de forma privada el alcance de los datos históricos. Autorizar por separado cada corrección de punta, intervención de soporte o alteración del historial.
5. Confirmar firma, sesiones y RLS solo con permiso y entorno protegido. Revisar contratos de eliminación, exportación y retención antes de habilitar la persistencia. LC-CLOUD-001 sigue bloqueada aunque #123 se fusionó.
6. Retomar los demás criterios del [roadmap](ROADMAP.md) por separado. No abrir A1, activar pagos ni desplegar durante estos trabajos.

La cola histórica sigue en [.ai/TASKS.md](.ai/TASKS.md). No reactivar automatizaciones retiradas.
