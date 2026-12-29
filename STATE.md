# Estado verificable de LinguaChat · 29-12-2026
- 29-12-2026 UTC · LC-SEC-002 · Base 3d42031, código 12a501b. Política Local-First por calidad y adaptador bilingüe en simulación. Dos QA con Redis de 2.337 aprobadas cada una, sin omisiones. Guía EN/ES en 1.680 turnos sintéticos, 140/140 con ayuda identificada y 12/140 correcciones iniciales. Continúan pendientes la calibración con dos docentes y la [QA externa autorizada](docs/release/beta-access-matrix.md). [Evidencia y límites en el maestro](docs/project/LINGUACHAT-MASTER.md#8-traspaso-vigente-y-registro-de-cambios).

### Registro de 3d42031
- 29-12-2026 UTC · LC-SEC-002 · Base 1d1f316, código 033c18d. Dos QA con Redis, 2.232 aprobadas por ciclo y cero omisiones. Política y perfil por competencia, 24 objetivos y recuperación segura de historial. Siguiente hito: revisión ciega con variantes nuevas y accesos de QA según [matriz](docs/release/beta-access-matrix.md). Ver maestro §8.

### Registro de 1d1f316
- 28-12-2026 UTC · LC-SEC-002 · Main inicial 2d45c7f. Código 515b42f, dos ciclos con Redis, 2.190 aprobadas y cero omitidas en cada uno. Recuerdo guiado EN y apoyo persistente EN/ES. Pendientes generalización EN B2–C2, revisión docente y entornos autorizados. Ver maestro §8.

### Registro anterior
- 28-12-2026 UTC · LC-SEC-002 · 1ee37f7 → 5df87cd. QA local doble aprobada. Recuerdo sintético 12/12 en motores directos. Pendientes alcance guiado EN, reparación ES, revisión docente y ZIP o SHA de 2.513. Ver maestro §8.
- LC-SEC-002 en revisión. Main de partida `22dad9f`, #140 `15a3f61` y respaldo de 2.101 pruebas `b7ab6be`. Nueva evaluación local de 144 turnos y 48 escenarios económicos. El enrutamiento sigue en simulación, sin nuevas llamadas de pago. Falta recuperar el código de 2.513 pruebas. [Decisiones y evidencia en el maestro](docs/project/LINGUACHAT-MASTER.md#8-traspaso-vigente-y-registro-de-cambios).

## Reconciliación documental del 17-12-2026
**Fuente de decisiones:** [Maestro](docs/project/LINGUACHAT-MASTER.md). Antes de trabajar, comprobar main y #140 en vivo.
- Main antes de la reconciliación documental: a24afd4. Candidato funcional: PR #140 en 3487470, abierto y no fusionado en la última lectura; dos ciclos Linux exitosos sobre ese SHA, 120/120 y 2057 backend aprobadas/28 omitidas. No trasladar evidencia a otro SHA.
- El inventario de #140 que sigue describe SOLO el candidato, no main ni producción. Los parches Ellie (interfaz/tutor turco/chino, navegador simulado) permanecen fuera de la PR hasta reconciliación autorizada. Último traspaso en maestro §8.
- Codex único escritor autorizado para retomar tras esta reconciliación; Ellie/subagentes pausados hasta orden del propietario. Un lock en .ai/TASKS.md. No reactivar automatizaciones.
- P0 seguridad/privacidad y legal; P1 currículo ambos idiomas, personalización, QA multientorno; P2 global; P3 cobros/media. Ver TASKS.
- Esta revisión solo reconcilia documentos; no cambia código, tests, flags, producción ni disponibilidad. No se certifica una corrida QA nueva; verificar revisión exacta.

## Evidencia histórica del candidato #140
La base de revisión es main en `a24afd4`. La [PR #140](https://github.com/Interwtk/LinguaChat/pull/140) contiene cambios candidatos. Las mediciones por commit y los dos ciclos finales se registran en la PR, sin crear otro commit para publicar un resultado. Antes de continuar comprobar su estado y SHA. El entorno Codex Cloud figura disponible sobre main. La ejecución de este bloque usa GitHub Actions, sin depender de un checkout del propietario.

## Acceso y práctica escrita · 17 de diciembre de 2026

Se trabaja sobre la misma PR desde 11cc30c. La [prueba inicial](https://github.com/Interwtk/LinguaChat/actions/runs/49964817384) reprodujo con datos sintéticos la exportación de pases, la aceptación de archivos privados y la persistencia sin identidad. [La corrección](https://github.com/Interwtk/LinguaChat/actions/runs/49965339489) pasó los cinco controles. Los cambios posteriores requieren sus propios dos ciclos consecutivos. Consultar Evidence para el SHA exacto y las omisiones.

- El inicio permite elegir el curso antes del diagnóstico cuando hay dos opciones. Inglés conserva el banco adaptativo y separa el resultado del nivel disponible. Español para angloparlantes utiliza seis preguntas de comprensión, propone un primer ejercicio escrito y respeta el orden original de las lecciones.
- Los intereses son opcionales en ambas vías de configuración. La bandeja respeta el curso. La conversación española comprueba la vigencia de la cuenta al enviar, recibir y guardar. Los escenarios son transitorios.
- La prueba del [candidato intermedio](https://github.com/Interwtk/LinguaChat/actions/runs/49966709962) confirmó los 64 caminos españoles, ocho casos de Chrome y las 52 respuestas modelo de A1 inglés. El ciclo falló por una prueba que reconstruía la firma anterior de configuración y una referencia de episodio que cambió la matriz de preparación. La prueba de dirección verifica exactamente el paso que cambia en el conjunto completo. Ningún archivo curricular generado cambió.
- Se prueban 17 episodios de inglés y 12 de español abiertos en Pre-A1. A1 permanece en revisión interna con 21 episodios de inglés y 6 de español. Las pruebas de software no acreditan dominio, cobertura lingüística completa ni resultados con estudiantes.

La ejecución de [12fcf0c](https://github.com/Interwtk/LinguaChat/actions/runs/49993218710) cerró la recuperación de perfiles y verificó 473 ramas del test de inglés y 64 del español. Se reprodujeron diez errores aceptados en 240 muestras negativas de la batería española pública. La corrección posterior se comprueba con contrastes nuevos, las 591 muestras originales y 37 casos compartidos entre el evaluador inglés del navegador y el del servidor. El recorrido de interfaz usa 390 y 1440 px, dos temas y tres idiomas, con sesiones simuladas. Las mediciones finales están en la PR.

Las pruebas españolas distinguen la pregunta de vuelta aislada de una consigna que exige dos partes. La batería histórica sin contexto conserva su criterio y su recuento. La prueba adicional usa los enunciados reales y mantiene la misma regla para tú, vos y usted. Los casos sin interpretación fiable quedan pendientes de juicio pedagógico. Una marca de acierto en pruebas públicas no implica precisión equivalente con respuestas inéditas.

## Segundo bloque · 16 de diciembre de 2026

Se conserva d9dfe40 y su evidencia de [dos](https://github.com/Interwtk/LinguaChat/actions/runs/49416110599) [ciclos](https://github.com/Interwtk/LinguaChat/actions/runs/49417607145). El nuevo diff requiere ciclos propios. Consultar el SHA y los resultados de la sección Evidence de [#140](https://github.com/Interwtk/LinguaChat/pull/140) antes de integrar.

- [Reproducción en a24d74e](https://github.com/Interwtk/LinguaChat/actions/runs/49420690980). Cuatro fallos. Leer renovaba un TTL de dos segundos a 180. Disputar la última plaza de solicitudes o de IA producía conflictos no resueltos. Un fallo temporal de autoridad devolvía 401.
- [1dbca9f](https://github.com/Interwtk/LinguaChat/actions/runs/49949267293) corrigió el adaptador, la revocación y la respuesta temporal. Backend con 1991 aprobadas y 28 omitidas. Se interrumpió el frontend al avanzar la rama.
- [8186255](https://github.com/Interwtk/LinguaChat/actions/runs/49949809163) incorporó firma offline, cabeceras y privacidad. Backend con 2001 aprobadas y 28 omitidas. La aserción de CSP leyó la entidad HTML de comilla literalmente. Se decodifica la entidad y se sigue comprobando la directiva completa.
- [fd7639f](https://github.com/Interwtk/LinguaChat/actions/runs/49950579077) comprobó 8 combinaciones en Chrome y midió 768,3 KiB de entrada frente a 772,6 KiB. Falló el contrato estático de temas recordados. Se conservó la aserción original y se probaron también los cuerpos emitidos por el adaptador compilado.
- [493d530](https://github.com/Interwtk/LinguaChat/actions/runs/49951052907) pasó frontend 120/120, build, 34 de recuperación, 43 de datos, 8 variantes en Chrome, 30 de integridad con P3 y 16 garantías. Entrada de 768,4 KiB con la corrección de contexto. Una prueba previa de backend reveló que los temas largos deben recortarse a 40 caracteres. Se restaura el recorte después de filtrar información sensible. Se añaden controles del emisor y de la confirmación ambigua de cuotas.

El backend de las pruebas usa el motor local o dobles. Ninguna consulta real de Auth, Supabase o IA. No se han cambiado despliegues, ramas históricas, evaluaciones selladas ni el acceso a contenido. Restan autorizaciones de G3–G5, pruebas reales, privacidad histórica y revisión humana. Las variaciones de este bloque no cuentan para el cierre hasta repetir los dos ciclos.

## Evidencia del primer bloque

- [Base de la migración](https://github.com/Interwtk/LinguaChat/actions/runs/49294240609). QA verde sobre a24afd4. La historia P3 se conserva.
- [Reproducción sintética](https://github.com/Interwtk/LinguaChat/actions/runs/49350895749) en 83005da. Fallaron los 14 casos nuevos del backend y 4 de 27 casos de reintento. El primer ajuste dejó un error de limpieza de una prueba que afectó a 81 casos posteriores. Se aisló el estado de Starlette, conservando las aserciones.
- [Revisión 551b691](https://github.com/Interwtk/LinguaChat/actions/runs/49352135186). Backend con 1961 aprobadas y 28 omitidas. Se sustituyó una ejecución parcial al avanzar la rama. No contar comprobaciones interrumpidas como ciclos limpios.
- [Revisión 6d47c0e](https://github.com/Interwtk/LinguaChat/actions/runs/49352858800). Backend con 1973 aprobadas y 28 omitidas. check:all 120/120 y build con salida 0, 27 de recuperación, 7 de claves públicas, 7 de sesión e integridad 30/30. En borrador se omitieron los dos trabajos de evidencia formal. La revisión posterior añade cuotas con almacén simulado, control al finalizar JSON, inventario SQL minimizado y continuidad. Los recuentos intermedios no acreditan esa revisión.
- Sin medición de conjuntos sellados, pruebas de cuentas reales, consultas a Supabase, llamadas de IA de pago, modificaciones de producción o escritura en ramas históricas.

- [Ciclo intermedio en 7ecb384](https://github.com/Interwtk/LinguaChat/actions/runs/49354555329). Cinco trabajos aprobados incluyendo evidencia y control formal. 120/120 de frontend, 28 de sesión y reintento, 30 de integridad y 1976 de backend con 28 omitidas. Tras recuperar G5 y G6 se reinicia el conteo.
- [Ampliación de G5](https://github.com/Interwtk/LinguaChat/actions/runs/49415725767) en 74ffd7d. Backend 1984 aprobadas y 28 omitidas. Dos procesos compiten por el último cupo de solicitudes y de IA con un almacén temporal de prueba. Los criterios G5 y G6 están en [el maestro](docs/project/LINGUACHAT-MASTER.md). La ejecución reprodujo dos fallos de G6 en 31 casos. Un token renovado y rechazado no iniciaba el enfriamiento, y una solicitud sin sesión intentaba renovar al recibir 401. Ambos casos conservan su aserción. Se agregan pruebas de la lectura inicial tardía.

## Operación

[AGENTS.md](AGENTS.md) y [guía de Cloud](docs/project/CODEX-CLOUD.md) para ejecución. Mantener proveedor local, JWT y pagos apagados. El control de despliegue Git desactiva main y la rama temporal de esta revisión. La antigua PR #123 se fusionó, quedan pruebas de datos pendientes. No iniciar workers retirados.

La versión no está lista para lanzamiento. Consultar [seguridad del candidato](https://github.com/Interwtk/LinguaChat/blob/3487470/SECURITY.md), [prioridades](TASKS.md) y [fases](ROADMAP.md). Se requiere autorización y revisión humana antes de cambiar los límites actuales.
