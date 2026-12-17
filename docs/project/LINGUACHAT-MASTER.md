# LINGUACHAT — MAESTRO DEL PROYECTO

## Trabajo hacia 1.0

La migración terminó en `a24afd4`. Para continuar usar [estado](../../STATE.md), [tareas](../../TASKS.md), [seguridad](../../SECURITY.md) y [roadmap](../../ROADMAP.md). El punto de entrada del servidor de desarrollo y el adaptador de despliegue comparten límites y tratamiento de errores. El proveedor local sigue siendo el predeterminado. Las credenciales privadas son exclusivas del servidor. El control de firma y sesión sigue condicionado a configuración y pruebas reales autorizadas. El inventario SQL revisado no se ha ejecutado. El bloqueo de la rama temporal de seguridad se suma al de main.

### Entrada y aprendizaje escrito · 17 de diciembre de 2026

El candidato continúa en [#140](https://github.com/Interwtk/LinguaChat/pull/140). Consultar [estado](../../STATE.md) y [límites de privacidad](../../SECURITY.md) antes de trabajar con datos. La versión activa del curso guiado es Pre-A1. Español se ofrece con explicaciones en inglés. Inglés mantiene los idiomas de ayuda existentes.

1. Elegir curso cuando esté disponible y completar el diagnóstico. Inglés conserva de seis a diez preguntas. Si no hay aciertos o la banda inferior queda bajo 35 %, la recomendación inicial es Pre-A1. Es una regla provisional de enrutamiento. El tutor inglés usa A1 como registro mínimo admitido por su API. El estudiante ve la orientación y el recuento real.
2. Español usa seis preguntas sin repetir tomadas del contenido disponible. La respuesta dirige la selección hacia un episodio posterior o anterior. El primer objetivo fallado en orden curricular determina una práctica escrita opcional. Con pleno acierto se ofrece el último objetivo muestreable. No se añade evidencia de dominio ni se abre un nivel superior.
3. Elegir intereses o dejar la selección vacía. La configuración recomendada y la detallada respetan la elección. Mantener el inventario local. En español se sugiere una frase relacionada cuando la conversación llega a gustos. El alumno puede escribir algo distinto. La ayuda queda marcada.
4. Las respuestas abiertas siguen la rúbrica del turno. Para el diálogo de bienestar en A1 inglés, la pregunta del interlocutor, el ítem y el ejemplo determinan si toca responder. La fuente de autoría D2 queda pendiente de una revisión curricular independiente. En español se prueban variantes de ocupación, horas y sentimientos. No confundir los ejemplos cubiertos con una certificación.

La vista previa y la evaluación asíncrona comparten la interpretación del turno. En diálogos con un saludo, una invitación o una elección, una respuesta breve puede permitir avanzar sin acreditar el ítem largo ni un recuerdo diferido. Los pedidos en español distinguen una consigna con producto concreto de una conversación abierta. Un artículo o una preposición incorrectos reciben una indicación específica donde existe una regla fiable.

Mantener los cierres de A1–C2. La revisión humana debe cubrir respuestas libres nuevas, transferencia sin pistas al día siguiente y a la semana, errores reiterados y la opción de no declarar intereses. Los datos de aprendizaje y los ensayos con personas requieren un entorno y consentimiento apropiados.

### Segundo bloque de #140 · 16 de diciembre de 2026

- El código parte de d9dfe40. La fuente de integración continúa en main a24afd4. Revisar [la evidencia de la PR](https://github.com/Interwtk/LinguaChat/pull/140) antes de tomar el estado de un commit como vigente. Revisión humana obligatoria, sin fusión automática.
- G3 incorpora un verificador de firma sin conexión para claves públicas de confianza. La salida HS256 solo indica un encabezado sin verificar. Confirmar emisor, firma real, revocación, permisos y RLS por separado con autorización específica. Ver [los pasos y las alternativas](../../SECURITY.md).
- G4 combina una fuente de sesiones inyectada y denegaciones compartidas por emisor, cuenta y sesión. 401 identifica credenciales inválidas o cierre confirmado. Un fallo temporal de consulta impide el acceso con 503 sin forzar el login. La aplicación productiva sigue sin autoridad conectada.
- Datos por titular con controles de etiqueta, cambio de cuenta, errores de almacenamiento y reintento. La memoria enviada a Lingua prioriza lo vencido y limita vocabulario a los ejemplos de recuperación pertinentes. Ningún registro del chat desbloquea niveles ni acredita dominio. El tutor remoto y los pagos siguen deshabilitados.
- La bandeja se carga al abrirla y conserva recuperación ante error. La hoja de notas contiene el foco y lo devuelve al cierre. Hay comprobaciones de componentes reales con Chrome, dos anchos, dos temas y dos direcciones de lectura. No hay cambios de currículo ni de Chatto.

### G5 · Límites por cuenta

El maestro del 03-12-2026 identificaba como pendiente el estado compartido. Toda solicitud protegida comparte el límite de la identidad autenticada por el servidor. Ni el identificador de conversación, ni el rol declarado, ni el usuario enviado en el cuerpo cambian el titular. Controlar tasa, simultaneidad y gasto de IA entre instancias. La memoria de un proceso es insuficiente.

En #140 se añaden una ventana móvil común para las cuatro rutas, cupos concurrentes, reservas de IA por titular y globales, y un adaptador para transacciones compartidas. La prueba de dos procesos usa un doble transaccional con SQLite temporal en CI. No hay servicio nuevo, gasto, credenciales o almacenamiento de producción configurado. Redis real efímero en GitHub Actions prueba reloj, concurrencia, vencimiento y recuperación sin abrir puertos. Cada lectura conserva el vencimiento existente y los conflictos se reintentan de forma limitada. Falta probar la instalación distribuida autorizada con límites de tiempo, persistencia, ACL, TLS y respuesta a particiones. El control requiere además G3 y G4.

### G6 · Recuperación de sesiones ante 401

Con `VITE_AUTH_SEND_TOKEN=true`, `authorizedFetch` protege `/chat`, `/chat/forget`, `/premium/status` y `/practice/extra/authorize` bajo /api. Un 401 permite una sola renovación compartida y un único reintento por solicitud. Si vuelve a fallar se regresa al acceso con aviso y se preserva el progreso. El enfriamiento tras un fallo dura 30 segundos. Una respuesta anterior nunca debe renovar, reenviar el cuerpo ni cerrar una sesión posterior. 429 y 503 no son errores de identidad.

La base pasó de 16 comprobaciones iniciales a 23 durante la migración. La revisión d9dfe40 conservó 33 casos. El segundo bloque añade una caída antes y después de renovar, con recuperación sin perder la cuenta. Las nuevas regresiones cubren destino, respuestas tardías, lectura de JSON, restauración inicial del SDK, enfriamiento y separación de cuentas. `/learning/evaluate` mantiene su contrato independiente sin token, sin memoria por titular ni reserva remota. Ver [fronteras y validación pendiente](../../SECURITY.md).

## 0. Estado de la consolidación para Codex · 14 de diciembre de 2026

Este apartado y [AGENTS.md](../../AGENTS.md) son el punto de entrada. Los apartados 1–18
son un registro histórico. Sus referencias a fechas, equipos, ramas, rutas y próximos
pasos se conservan para trazabilidad. Las reglas de producto y de seguridad de
[CLAUDE.md](../../CLAUDE.md) siguen vigentes. El desarrollo lo dirige Codex con revisión
humana. La cola de Claude, la ejecución por comentarios y el auto-merge están retirados.

### Código y funcionamiento

- Base pública verificada antes de la integración. `086323c` en main y `2e42e2d` en beta, con 96 commits de diferencia. El historial beta se conserva por separado porque versiones antiguas de informes contenían datos personales. En main, el punto de recuperación `6c5b046` conserva exactamente el árbol P3 de frontend y la consolidación incorpora la versión actual revisada. Los 25 archivos recuperados coincidían con el árbol de seguridad preparado. El maestro privado y las ramas de trabajo privadas quedan fuera del historial de integración.
- React 18, Vite y Tailwind en `linguachat-frontend`. El tutor determinista, los cursos, el motor de progreso por cuenta y la recuperación local funcionan sin proveedor de pago. Inglés y español tienen Pre-A1 abierto. Los niveles A1–C2 siguen cerrados. La identidad visual, los cuatro destinos y el papel de Chatto se conservan.
- FastAPI en `linguachat-backend/main.py`, adaptador `api/index.py`, proveedor local. La verificación opcional usa claves públicas JWKS, ES256/RS256, emisor, audiencia, expiración, sujeto, rol autenticado y exclusión de anónimos. Protege chat, olvido y rutas premium cuando está activa. El identificador de conversación queda asociado a la cuenta y el pase premium se contrasta con su titular.
- El adaptador de API mantiene el token en memoria. El SDK de autenticación conserva además su propia sesión persistente. Con la opción activada realiza como máximo una renovación compartida y un reintento por petición. Un cambio de sesión invalida solicitudes de renovación pendientes, incluso al volver a entrar en la misma cuenta. El inventario SQL de Supabase está destinado a lectura y no se ejecutó.
- [Instalación, dependencias, entorno Linux, arranque y QA](CODEX-CLOUD.md). Los valores seguros son proveedor local, JWT y pagos apagados. Presupuesto adicional cero. `vercel.json` bloquea el despliegue automático de main hasta autorización expresa. Los previews de otras ramas conservan sus reglas. La publicación de código no prueba el estado de producción.

### Evidencia de integración

| Comprobación local | Resultado observado |
|---|---|
| Recuperación del índice | 25 archivos, 1.977 inserciones, 102 eliminaciones antes de los ajustes |
| Frontend inicial | check:all con salida 0, 120 pasos. Recuperación de sesión 14 grupos, perfiles 12 casos, Auth simulado 25, Premium 33 |
| Renovación y aislamiento | 5 regresiones nuevas fallaron antes del ajuste. Después, 23/23 de reintento, incluidos dos builds simulados del adaptador, y 7/7 de sesión |
| Backend | compileall correcto, pytest 1.943 aprobadas y 28 omitidas, incluidas 144 aprobadas de token, forma y separación de cuentas |
| Recuperación de datos | 30/30 con rollback desde el árbol P3, incluida una migración interrumpida |
| Dependencias | Vite 6.4.6 y postcss-selector-parser 6.1.6. npm audit pasó de dos alertas a cero. pip check correcto y cuatro hashes del lock JWT comprobados para Linux |
| Privacidad | Escaneo inicial de árbol e historial sin coincidencias en los patrones. Cinco conjuntos privados ignorados. Se conservan métricas agregadas. Los siete parches históricos quedan fuera del árbol actual |

El primer ciclo de consolidación detectó dos informes locales con CRLF, un fallo de
creación de directorio en la simulación de GitHub para Windows y 290,2 KiB de código
de aplicación frente al límite de 290 KiB. Se corrigieron los informes, se usó
mkdirSync y se excluye el reintento del paquete cuando se compila con el envío
de tokens deshabilitado. La misma medición dio 288,8 KiB sin cambiar el límite.

Las mediciones corresponden al trabajo de integración. Ver por separado los resultados de QA del
commit exacto en GitHub Actions y los informes privados locales. El historial público anterior
no se reescribe. El escaneo por patrones tiene límites y no certifica la ausencia absoluta de secretos.

### Riesgos pendientes y orden de trabajo

1. Confirmar QA de la revisión exacta y repetir el ciclo público en un entorno Linux sin secretos. La compilación avisa del tamaño de un paquete. Revisar la carga diferida sin alterar el currículo.
2. Mantener desactivados `LINGUACHAT_AUTH_REQUIRED` y `VITE_AUTH_SEND_TOKEN`. Mientras estén apagados no hay garantía de titularidad del lado servidor y un pase sigue siendo al portador. Antes de activarlos, validar firma y revocación, duración de tokens, origen de API y recuperación de sesión. El cierre local no revoca automáticamente un JWT emitido. Ver [firma y revocación](../architecture/jwt-signing-and-revocation.md).
3. Solo con autorización específica, revisar aislamiento y políticas reales, redirects y protección de previews. Los diez recorridos de autenticación real quedan pendientes. No enviar correos, ejecutar SQL ni activar JWT con esta migración.
4. Revisar el defecto curricular documentado de `see_you_on_friday:2`, derechos de marca, privacidad y revisión humana antes de ampliar la beta. El despliegue, los cobros y la apertura de niveles necesitan decisiones independientes.

---

> **Archivo histórico.** Leer el apartado 0 antes de usar las instrucciones de noviembre.

## 1. Visión del producto
- **Qué es:** una plataforma multidioma de práctica conversacional. El estudiante elige qué idioma aprender. Un solo motor educativo.
- **Lingua** es la única tutora; **Chatto**, la mascota.
- **Objetivo:**
  - beta limitada, gratuita y solo para adultos hacia el **15-11-2026**;
  - desarrollo continuo del 16 al 30;
  - preparación de las primeras ventas sin incumplir obligaciones legales ni tributarias.

## 2. Estado técnico (rama y commits)

| Elemento | Valor |
|---|---|
| Clon | `C:\Users\<usuario>\Music\LinguaChat-integration` |
| Rama de trabajo | `beta/2026-11-es-for-en` (local, sin *upstream*, *push* deshabilitado) |
| Puntos de recuperación | `recovery/p6-integration-e656e04` (P0–P5) · `recovery/beta-block1-ee50e1a` (bloque 1) |
| Último commit de código | `f9f77b5` (dos ciclos limpios); antes `d603ef2` (derechos inactivos y documentos) y `793f3ee` (QA en navegador) |
| `main` remoto | `086323c` (sin cambios) |
| Bundle de entrada | 760,5 kB de un presupuesto de 850 (`check-bundle-boundaries`) |
| `check:all` | **104 pasos** (P6 100 + `check-es-course`, `check-age-gate`, `check-es-session`, `check-learner-data`) |

## 3. Qué funciona hoy (en la rama local)

**Inglés:**
- Pre-A1 (17 episodios);
- sesión diaria;
- misiones;
- chat local;
- voz;
- 8 idiomas de interfaz.

**Español para angloparlantes:**
- Pre-A1 (12 episodios, 136 pasos);
- **sesión diaria** (repaso, lección, reintento de error, transferencia y misión);
- **3 misiones**;
- **chat de práctica** con reglas, honesto sobre lo que no entiende;
- **voz del dispositivo** (es-ES, es-MX, es-US, es-419);
- evaluador local de español.

**Común a ambos cursos:**
- selector de curso;
- progreso separado por curso (`es:`);
- pregunta de edad;
- **seguridad del tutor en el servidor**;
- **descargar y borrar los propios datos**;
- **planes honestos**.

**Preparado, inactivo:** núcleo de derechos premium (`app/billing/entitlements.py`), sin ruta.

## 4. Idiomas
- **Enseñados:** inglés y español.
- **Auxiliares:**
  - del curso de inglés: en, es, pt, fr, it, de, ja, ar;
  - del curso de español: solo en (no se ofrece en otros idiomas).

## 5. Currículos

| Curso / nivel | ¿Abierto? |
|---|---|
| Inglés Pre-A1 (17) | Sí (congelado) |
| Inglés A1 (21) | **No** (decisión del propietario, issue #101) |
| Inglés A2–C2 | No |
| Español Pre-A1 (12) | Sí, en la rama local. **Sin revisión nativa: no validado** |
| Español A1+ | No existe |

## 6. Seguridad y edad
- **Seguridad del tutor:**
  - `ai/safety.py` en `/chat` (inglés y español), antes de cualquier motor o memoria, y también sobre la respuesta;
  - 164 pruebas en en/es/ja/ar;
  - solo registra la categoría.
  - **Límites:** reglas; no entiende ironía ni manipulación de varios turnos (`docs/legal/age-and-safety-policy.md`).
- **Edad:**
  - pregunta neutral de tres tramos, sin fecha de nacimiento;
  - menor de 18: sin cuenta, con una marca de 24 h;
  - adulto: solo «18_plus»;
  - las cuentas existentes la responden una vez.
  - **No equivale a verificación de edad ni a cumplimiento de COPPA por sí sola.**
- **Hallazgos de seguridad corregidos:**
  - `POST /user` sin autenticación (bloque 1);
  - la política de privacidad decía que los mensajes del chat no se guardan en el servidor, pero en realidad se guardan 8 turnos en memoria (corregida).

## 7. Monetización
- **Estado: sin cobros, sin proveedor, sin credenciales.**
- **Recomendación:** beta gratuita.
- **Primer Premium honesto posible:** «práctica extra» e «informe de progreso». Inglés A1 solo tras su apertura.
- **Procesador a investigar primero:** **Polar** (persona natural chilena admitida vía Stripe Connect Express; pagos en CLP; estado del cliente sin base de datos propia). Paddle como alternativa con *sandbox*.
- **Por confirmar por escrito con Polar:** la clasificación de un tutor por reglas y el IVA chileno.
- **Derechos premium:** el núcleo está probado. Para activarlo falta el cambio mínimo de contrato (verificar el JWT con JWKS públicas) y autorización.
- Detalle: `docs/business/monetization-plan.md`.

## 8. SII y formalización (Chile)
- **No se ha constituido nada ni iniciado actividades.**
- **Hechos clave:**
  - un SaaS desde Chile parte **afecto al 19 %** de IVA, aun vendiendo al extranjero, salvo calificación de exportación de Aduanas;
  - la exención educacional está en duda;
  - **el MoR no elimina el IVA ni la renta en Chile**: el pago que hace el MoR se documenta y puede quedar afecto;
  - Paddle y Polar están inscritos en el registro de IVA digital del SII;
  - la boleta de honorarios no corresponde.
- **Recomendación a revisar:** SpA unipersonal; Pro Pyme 14 D N°3; códigos 582000 o 631200.
- **Documentos:**
  - `docs/business/chile-tax-and-commercial-compliance.md`;
  - `docs/business/accountant-handoff.md` (26 preguntas concretas).

## 9. Privacidad, copyright y legal
- **Borradores contrastados con el código el 2026-11-02:**
  - privacidad: memoria de 8 turnos, edad, registros de seguridad, exportar y borrar, voces;
  - términos: chat de práctica y datos;
  - edad y seguridad: implementado más límites;
  - copyright: licencias de dependencias, búsqueda en USPTO.
- **Pendiente:**
  - revisión jurídica;
  - contacto de privacidad (`VITE_PRIVACY_CONTACT_EMAIL`);
  - **derechos de Chatto (bloqueo de publicación)**;
  - búsqueda de marca en INAPI (manual, tiene reCAPTCHA);
  - borrado automatizado de la cuenta de acceso (requiere un cambio de contrato).
- **Fechas clave:**
  - Ley 21.719 vigente desde el **1-12-2026**;
  - COPPA, cumplimiento desde el 22-04-2026;
  - AI Act art. 50 desde el 2-08-2026 (no aplica a reglas).

## 10. Decisiones aprobadas
| Fecha | Decisión | Fuente |
|---|---|---|
| 2026-11-01 | Plataforma multidioma; español para angloparlantes | Propietario |
| 2026-11-01 | Beta solo para mayores de 18 | Propietario |
| 2026-11-02 | Beta hacia el 15-11; desarrollo hasta el 30; preparar ventas sin incumplir obligaciones | Propietario (fase 2) |
| 2026-11-02 | Una sola fuente de progreso con IDs `es:`; XP y racha compartidos | Implementación |
| 2026-11-02 | El chat de práctica no otorga evidencia de dominio | Implementación (se dice en la interfaz) |

## 11. Bloqueos y decisiones pendientes del propietario
| # | Decisión / bloqueo | Bloquea |
|---|---|---|
| — | **Sustituida por la tabla del §0 (fase 3).** Se conserva abajo como registro de la fase 2 | — |
| 1 | Autorizar *push* y los dos PR en borrador; correo del autor (`noreply`); `.diff` de auditoría | Preview, CI, beta |
| 2 | Aprobar la propuesta de `CLAUDE.md` (cambios 1–3; el 4 solo si se cobra) | Coherencia del contrato |
| 3 | Crear el proyecto Supabase **de prueba** y entregar URL y clave pública para la Preview | Autenticación real, beta |
| 4 | Contacto de privacidad (correo) y entidad o nombre del operador para los textos legales | Beta pública |
| 5 | Autoría y derechos de Chatto | Publicación |
| 6 | Revisión nativa del español; revisión legal (CL y US) | Beta pública |
| 7 | Contador: estructura, régimen, IVA del flujo MoR | Cualquier cobro |
| 8 | Escribir a Polar (tutor por reglas, IVA chileno) y abrir el *sandbox* | Integración de pagos |
| 9 | Apertura de inglés A1 | Ese contenido y su posible Premium |

## 12. Cambios recientes
- **Bloque 1 (01–02 nov.):** cursos, español Pre-A1, evaluador, aislamiento; eliminado `POST /user`.
- **Fase 2 (02 nov.):**
  - `e434e60`: planes honestos, seguridad del tutor y edad;
  - `ecfabe6` + `c1bb8ce`: sesión diaria de español, misiones, voz y carga diferida;
  - `decd99f`: chat de español;
  - `f856925`: exportar y borrar datos, planes verificados;
  - `793f3ee`: correcciones de la QA en navegador y revisión automática del contenido;
  - último commit: derechos premium inactivos y documentos (comercial, legal, *release*, auditoría).

## 13. Archivos clave
- **Cursos:** `linguachat-frontend/src/learning/courses/` (`registry`, `transform`, `courseSession`, `es/*`).
- **UI:**
  - `components/today/` (`CourseToday`, `CourseSession`, `CourseChat`, `CourseSwitcher`);
  - `components/identity/DataControls.jsx`;
  - `components/pricing/Pricing.jsx`;
  - `components/auth/AuthFlow.jsx`.
- **Servicios:** `ageGate.js`, `learnerData.js`, `pricing.js`, `activeCourse.js`.
- **Backend:**
  - `ai/safety.py`, `ai/es_tutor.py`, `app/routes/chat.py`, `app/billing/entitlements.py`;
  - pruebas `test_safety`, `test_es_tutor`, `test_entitlements`.
- **Pruebas frontend:** `check-es-course`, `check-es-session`, `check-age-gate`, `check-learner-data`.
- **Documentos:** `docs/release/*`, `docs/business/*`, `docs/legal/*`, `docs/architecture/multilingual-curriculum.md`, `docs/audits/2026-11-beta-phase2.md`.

## 14. Últimas pruebas
**Dos ciclos limpios sobre `f9f77b5`:**
- `check:all` 104/104, `build` e i18n ok;
- `pytest` **1429 passed / 28 skipped** (incluye seguridad 164, tutor de español 12 y derechos 10);
- e2e 4/4 y 5/5;
- integridad 29/29 (+1 que solo corre en local);
- alcance de la nube ok;
- garantías 16/16.
- **Bloqueado:** `check:github-integration` (falta `jq`).

Detalle: `docs/release/2026-11-beta-readiness.md` § Ciclos finales.

## 15. Próximo paso ejecutable
1. Con las decisiones 1 y 3: *push* de los PR en borrador → CI → Preview → los 10 recorridos de autenticación (`2026-11-beta-readiness.md` §5).
2. **Sin autorización (sigue en local):**
   - inglés en el planificador de cursos si hace falta;
   - «práctica extra» como Premium candidato **sin cobro**;
   - más misiones de español;
   - auditoría de accesibilidad con teclado.

## 16. Fecha límite
- Beta limitada: **15-11-2026** (objetivo, no excepción a la seguridad ni a la legalidad).
- Desarrollo continuo: hasta el **30-11-2026**.

## 17. Riesgos
| Riesgo | Mitigación |
|---|---|
| Sin autorización de *push* ni entorno de autenticación, no hay beta real el 15 | Decisión esta semana; plan de §5 listo |
| IVA sobre los pagos del MoR reduce el margen hasta 19 puntos | Contador antes de fijar precio |
| Ley 21.719 desde el 1-12 | Exportar y borrar ya hecho; faltan DPA y revisión |
| Evaluador o chat de español rechazan formas correctas | «No evaluable» en lugar de corregir; revisión nativa; muestreo |
| Chatto sin derechos documentados | Confirmación del propietario |
| Seguridad por reglas incompleta ante ataques de varios turnos | Límite documentado; reforzar antes de cualquier IA generativa |

## 18. Instrucciones para continuar (otro agente)
1. Lee `CLAUDE.md`, este maestro, `docs/architecture/multilingual-curriculum.md` y `docs/release/2026-11-beta-readiness.md`.
2. Trabaja en el clon y la rama de arriba. **No hagas *push*.** El `pushurl` está deshabilitado a propósito.
3. **Windows:**
   - `-c core.autocrlf=false`, `MSYS_NO_PATHCONV=1`;
   - edita en Python con `newline=''` (o con un script en archivo si hay comillas complejas);
   - todo en LF.
4. **i18n:** `node scripts/i18n-apply.mjs src/i18n <spec.json>`, con un JSON `{remove, add}` con los 8 idiomas. `check-i18n` exige completitud.
5. **QA:**
   - `node scripts/qa-cycle.mjs <nombre>` y `--compare a b` desde la raíz: todas las etapas, con secretos y evaluación sellada;
   - en el backend: `.venv/Scripts/python -m pytest` con `LINGUACHAT_PROVIDER=local`;
   - **dos ciclos limpios** tras cualquier corrección.
6. **Navegador sin cuenta:**
   - banco visual: `npx vite --config bench/vite.bench.config.mjs`;
   - escenas: `course-today`, `course-episode`, `course-session`, `course-chat`, `plans`, `age`, `account-age`, `identity`.
   - El chat necesita el backend local con CORS para `127.0.0.1:5190` (variable `CORS_ORIGINS`).
7. Nunca abras A1–C2, actives cobros ni reactives rutinas. Actualiza este maestro al cerrar cada bloque.
8. **Al cerrar cada fase:** ejecuta `python scripts/export_reports.py --label faseN-AAAA-MM-DD --report docs/audits/<informe>.md` y entrega las rutas absolutas de Windows de la carpeta y del ZIP. Los enlaces Markdown al clon no los puede abrir el propietario.
9. **Seguridad:** no abras `tests/safety_eval/holdout_v1.jsonl` ni ajustes reglas con él; si alguien lo lee, hay que pedir otro. Usa `dev_v1`.
10. **Premium en modo de prueba (solo en local):**
   - inicia el backend con `LINGUACHAT_PREMIUM_ENABLED=true`, `LINGUACHAT_USAGE_DB=<archivo>` y `LINGUACHAT_PASS_SIGNING_KEY` (32 caracteres o más, solo local);
   - emite un pase con `python scripts/issue_test_pass.py --sub qa-1`;
   - usa la escena del banco `course-today&extra=<pase>`.
