# Plan de trabajo 1.0 · prioridades vigentes 29-12-2026
- 29-12-2026 UTC · LC-SEC-002 · Base 3d42031, código 12a501b. Política Local-First por calidad y adaptador bilingüe en simulación. Dos QA con Redis de 2.337 aprobadas cada una, sin omisiones. Guía EN/ES en 1.680 turnos sintéticos, 140/140 con ayuda identificada y 12/140 correcciones iniciales. Continúan pendientes la calibración con dos docentes y la [QA externa autorizada](docs/release/beta-access-matrix.md). [Evidencia y límites en el maestro](docs/project/LINGUACHAT-MASTER.md#8-traspaso-vigente-y-registro-de-cambios).

### Registro de 3d42031
- 29-12-2026 UTC · LC-SEC-002 · Base 1d1f316, código 033c18d. Dos QA con Redis, 2.232 aprobadas por ciclo y cero omisiones. Política y perfil por competencia, 24 objetivos y recuperación segura de historial. Siguiente hito: revisión ciega con variantes nuevas y accesos de QA según [matriz](docs/release/beta-access-matrix.md). Ver maestro §8.

### Registro de 1d1f316
- 28-12-2026 UTC · LC-SEC-002 · Main inicial 2d45c7f. Código 515b42f, dos ciclos con Redis, 2.190 aprobadas y cero omitidas en cada uno. Recuerdo guiado EN y apoyo persistente EN/ES. Pendientes generalización EN B2–C2, revisión docente y entornos autorizados. Ver maestro §8.

### Registro anterior
- 28-12-2026 UTC · LC-SEC-002 · 1ee37f7 → 5df87cd. QA local doble aprobada. Recuerdo sintético 12/12 en motores directos. Pendientes alcance guiado EN, reparación ES, revisión docente y ZIP o SHA de 2.513. Ver maestro §8.
El [maestro](docs/project/LINGUACHAT-MASTER.md) es el contrato, [.ai/TASKS.md](.ai/TASKS.md) es el **único lock/cola de escritor**, [STATE](STATE.md) describe evidencia y [ROADMAP](ROADMAP.md) fases. Estas prioridades son backlog, no claims simultáneos. No comenzar trabajo en otro ref sin comprobar la cabeza activa ni duplicar. Actualizar maestro en cada modificación. Codex retoma; Ellie/subagentes pausados hasta orden del propietario.

| Prioridad / bloque | Siguiente acción comprobable | Criterio / límite |
|---|---|---|
| P0 LC-SEC-002 (existente, revisar #140) | Releer SHAs y diff, conservar G1–G6 y QA; reproducir fallos pendientes en entorno local/sintético; cerrar brechas demostrables, incluidos datos históricos sin muestras | Revisión humana y 2 ciclos exactos; real firma/sesión/RLS/distribución/Auth solo con autorización; no merge/deploy/flags |
| P0 legal y privacidad | Inventario y revisión de docs/legal y docs/business existentes contra código, matriz país/mercado, evidencia oficial y checklist de operador, edad, derechos, retención/exportación/supresión, procesadores | Documentar huecos y decisiones; revisión profesional, no afirmar aprobación/cobrar |
| P1 currículo ES/EN | Leer registro y contratos/arcos; corregir D2 y otros defectos de inglés; completar español A1 incrementalmente, revisar inglés existente y avanzar A2–C2 de ambos | Cada arco con objetivos comunicativos, evaluación natural/adversarial, ayudas, replay, recuerdo y transferencia, revisión docente/nativa; gates cerrados |
| P1 aprendizaje y personalización | Validar course-first, skip directo Pre-A1, intereses opcionales, adaptación por capacidad, modalidad y resultado independiente, separación de datos, corregir problemas sin motor paralelo | Prueba de ambos objetivos, acumulación longitudinal, transferencia, incertidumbre y casos nuevos; eficacia humana pendiente de piloto |
| P1 QA multientorno | Después del bloque de seguridad, ampliar a Linux/Cloud, Chromium/Firefox/WebKit según disponibilidad, móvil/escritorio, teclado/RTL/temas, offline/red lenta/storage, A/B y rollback | Enumerar entornos realmente ejecutados, resultados y fallos; cuentas reales/equipos físicos cuando autorizados, 2 ciclos funcionales sobre SHA final |
| P2 global | Revisar implementaciones de detección/persistencia y selector solo Configuración, no tocar curso activo; auditar parches turco/chino antes de retomar | Inglés/español beta sin regresión; ningún locale falso; no avanzar expansión antes de P0/P1 |
| P3 producto/comercial | Investigación costo cero correo/audio, premium regional, soporte, infra y futuras llamadas/voz | Propuestas comprobables, pagos/IA remota/live multimedia apagados; consentimiento y aprobación independiente |

Si P0 exige un permiso específico, registrar el bloqueo, avance seguro permitido y decisión del propietario; no improvisar entorno real ni congelar trabajos independientes autorizados. Asignar el siguiente ID libre sin duplicar uno histórico al reclamar una tarea, no editar simultáneamente el repositorio.
 
## Registro de trabajo anterior de #140 (evidencia de candidato)
## En revisión

- [ ] LC-SEC-002 · Codex · [PR #140](https://github.com/Interwtk/LinguaChat/pull/140). Verificar los dos ciclos sobre el mismo commit, revisar el diff y obtener revisión humana. Registrar los enlaces en la PR sin cambiar el commit probado.

### Comprobaciones de la misma tarea

- [ ] Investigar el recuerdo conversacional fallido en las 12 celdas y la adaptación tras errores recurrentes en español. Mantener los controles de autorización, las pruebas históricas y la separación por cuenta y curso. Comparar el original de 2.513 si se recibe. Revisar las variantes longitudinales antes de solicitar nuevas llamadas. Ver [maestro §8](docs/project/LINGUACHAT-MASTER.md#8-traspaso-vigente-y-registro-de-cambios).

- [x] Reproducir y corregir la exportación del pase, el guardado compartido sin identidad del adaptador público y los archivos sensibles copiados al build.
- [x] Incorporar selección de curso antes del mini test, intereses opcionales, práctica inicial y bandeja de español con protección ante respuestas tardías.
- [x] Probar las respuestas modelo en inglés y las rutas de comprensión en español. Conservar las garantías, los materiales y los niveles cerrados.
- [ ] Revisar con docentes la puntuación orientativa, el primer ejercicio y la transferencia escrita sin ayuda. Proponer por separado el cambio de autoría de D2 y validar el resto de la [lista de defectos de A1](docs/curriculum/en-a1-defects-phase6.md). Completar y revisar los arcos de español antes de solicitar apertura.

## Siguientes tareas por prioridad

1. G3 y G4. Solicitar autorización para una cuenta temporal, lectura privada del emisor y JWKS y una fuente de vigencia por sesión. Confirmar firma efectiva, cierre remoto, renovación, indisponibilidad y rotación. Mantener apagados ambos interruptores.
2. G5. Ya existen pruebas con dos procesos y un doble y con seis clientes Redis reales. Requiere autorización de un almacén compartido sin coste adicional. Verificar TLS, ACL, caída de red y reinicio sin sobrepasar cuotas. Mantener presupuesto cero y ejecución menor que las reservas.
3. G6. Probar con permiso los diez recorridos reales, CSP y caché detrás del proxy sin publicar. Evaluar la migración a intermediario de servidor solo con autorización. Verificar PKCE, 503, cambio de cuenta y rechazo de envío cruzado.
4. Revisar de forma privada el alcance de los datos históricos. Autorizar por separado cada corrección de punta, intervención de soporte o alteración del historial.
5. Confirmar firma, sesiones y RLS solo con permiso y entorno protegido. Revisar contratos de eliminación, exportación y retención antes de habilitar la persistencia. LC-CLOUD-001 sigue bloqueada aunque #123 se fusionó.
6. Validar la priorización de repasos con transferencia independiente y medir el efecto de los paquetes en dispositivos modestos. Mantener la separación entre cursos y la revisión pedagógica humana.
7. Retomar los demás criterios del [roadmap](ROADMAP.md) por separado. No abrir A1, activar pagos ni desplegar durante estos trabajos.

La cola histórica sigue en [.ai/TASKS.md](.ai/TASKS.md). No reactivar automatizaciones retiradas.
