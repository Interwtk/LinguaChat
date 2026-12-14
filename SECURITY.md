# Seguridad y privacidad de LinguaChat

La aplicación sigue en preparación. No activar cuentas reales, JWT, sincronización, pagos, llamadas facturables ni despliegues con esta PR.

## Avisos e incidentes

Usar el canal privado de seguridad del repositorio si está habilitado o un canal privado acordado con el propietario. Evitar incidencias públicas con muestras, datos, identificadores y enlaces a contenido sensible. Enviar categoría, componente, intervalo y efecto, sin secretos. El propietario coordina contención, revisión legal y comunicación.

1. Limitar acceso a evidencias. Registrar por separado alcance, responsable, fecha y huellas. Si hay una credencial plausible, suspender su uso, solicitar revocación y rotación inmediatas y comprobar el rechazo de la anterior. Revisar accesos y sesiones dependientes. No copiarla en logs ni probarla.
2. Para los informes históricos, distinguir el árbol vigente, otras puntas públicas y revisiones alcanzables. Inventariar también parches, PR, artefactos y copias derivadas. El registro de rutas y hashes específicos se mantiene fuera del repositorio público. Los controles preventivos del índice no eliminan copias anteriores.
3. Proponer una corrección hacia delante de cada rama afectada, revisada por su responsable. Mantener la historia intacta hasta una decisión expresa. Una corrección de punta deja accesibles los objetos anteriores. Evaluar con el propietario [el procedimiento de GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository), alcance de copias externas, coordinación con colaboradores, retención y elegibilidad para soporte. Ni eliminación ni reescritura están autorizadas.
4. Cerrar únicamente tras revisar el alcance residual, las medidas de notificación aplicables y la evidencia de nuevas verificaciones sin muestras privadas. Mantener separadas las evidencias legales.

## Fronteras de confianza

- Las credenciales privadas de proveedores pertenecen al entorno privado del servidor. Usar claves de proyecto con permisos mínimos, separar entornos, revisar accesos y rotar ante sospecha. El servidor no necesita claves administrativas de datos. Nunca compartir variables de despliegue con CI o entornos de agentes.
- El código y las variables públicas son inspeccionables. [Vite](https://vite.dev/guide/env-and-mode) expone variables con prefijo VITE_. El control de compilación limita nombres, formatos, destino, mapas y patrones detectables en recursos. Solo admite clave pública de proyecto y URL hospedada del proveedor. Verificar **por separado** la identidad del proyecto y la lista de redirecciones. Un control de forma no verifica el origen ni la firma.
- El navegador necesita la sesión del propio usuario. El SDK mantiene persistencia para restauración y PKCE. El adaptador de la API guarda otra referencia en memoria. No afirmar que todos los tokens son efímeros. Pendiente evaluar sesiones de servidor con cookies HttpOnly, CSRF y migración de PKCE antes de cambiar la persistencia. Evitar scripts de terceros, cachés públicas y resultados sensibles en telemetría.
- Con envío de token habilitado, el navegador limita las solicitudes a cuatro rutas de /api del mismo origen. Los dos intentos rechazan redirecciones y credenciales ambientales. El cambio de cuenta invalida resultados en tránsito, incluso al terminar de leer JSON. Un 401 admite como máximo una renovación compartida y un reintento.
- Ambos puntos FastAPI limitan el cuerpo recibido de POST, PUT y PATCH a 256 KiB antes de procesar JSON. Un 422 devuelve un código estable. Las respuestas usan no-store, nosniff, no-referrer y DENY. En el servidor de desarrollo, CORS solo acepta orígenes locales determinados y orígenes HTTPS explícitos sin cookies. CORS no decide permisos. Pendientes política CSP para el documento web, HSTS y comprobación del dominio y proxy antes de cualquier despliegue.

## Autorización y bloqueos

| Control | Evidencia y condición para avanzar |
|---|---|
| G1 y G2 | Pruebas de rechazo de anónimos, rol, sujeto, emisor y audiencia. Solo la identidad verificada determina el espacio de memoria y la titularidad de un pase. Sin JWT activo no hay garantía de identidad del servidor. Mantener premium desactivado. |
| G3 | Solo ES256 o RS256. JWKS por HTTPS enlazado al emisor exacto, sin redirecciones. Claves ambiguas y retiradas se rechazan al renovar. La caché aún puede durar 10 minutos. Confirmar el emisor aprobado, claves, rotación y forma de sesión sin copiar tokens. Un conjunto vacío no determina por sí solo la firma. [Guía de claves](https://supabase.com/docs/guides/auth/signing-keys). |
| G4 | Se exige emisión, expiración, vida positiva de hasta 3600 s y sesión identificable. Tolerancia de reloj de 30 s. Solo con verificación de firma, cerrar sesión no invalida inmediatamente un token. Con JWT habilitado y VERCEL=1 o LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION=true se exige también app.state.session_is_active(sub, sid) por solicitud. Denegar si no devuelve exactamente True. Falta un origen compartido autorizado y confirmar la señal Vercel. Nunca confiar en memoria de proceso para revocación. [Sesiones](https://supabase.com/docs/guides/auth/sessions). |
| G5 y G6 | No hay enunciados individuales trazables en la documentación de main revisada. Se conservan pruebas de aislamiento, recuperación tras 401 y cierre. Confirmar criterios originales antes de asignar números o declarar cierre. |

## Tutor y protección de datos

El proveedor de despliegue es local. El transporte remoto exige selección explícita del servidor, cuenta verificada y una reserva aprobada por el servidor. No se instala ninguna reserva real. La evaluación pública se mantiene sin acceso remoto. La política opcional de ai/admission.py reserva una cota entera por modelo y operación, con presupuesto diario global y por cuenta de cero por defecto, ventana móvil de un minuto y concurrencia limitada por titular. Una reserva consume la cota aun si la operación falla. Solo se probó con un almacén simulado. Se requiere un almacén compartido con transacciones serializables, reloj común, retención y costes máximos por operación verificados antes de configurar cualquier reserva. El límite de 16 KiB del JSON de entrada no mide tokens ni incluye el esquema. Salida de 300 o 200 tokens, sin reintentos del SDK, herramientas ni almacenamiento solicitado. No se ha autorizado gasto.

El tutor separa instrucciones y datos, omite el perfil libre y acota el historial remoto a tres turnos. Las coincidencias con determinados patrones sensibles fuerzan respuesta local. Esto no garantiza la eliminación de datos personales ni impide toda inyección. Revisar minimización, consentimiento, retención y aislamiento antes de conectar un proveedor.

La memoria local del servidor tiene caducidad por inactividad. La acción de olvidar conversaciones no suprime una cuenta ni sus copias. Antes de lanzamiento, verificar exportación autenticada, borrado y recuperación por titular, caducidad de copias, analítica mínima, región de proveedores y respuesta a incidentes. Ver [matriz legal](docs/legal/jurisdiction-matrix.md) y [borrador](docs/legal/privacy-policy-draft.md). Validación profesional pendiente.

## Pruebas de datos condicionadas

El [inventario](docs/release/2026-11-supabase-inventory-readonly.sql) se revisa estáticamente. No ejecutarlo sin autorización en el proyecto existente. Con permiso, revisar en privado vistas, roles, RLS, condiciones de propiedad, funciones privilegiadas y search_path, FK, disparadores, Storage y publicaciones. La presencia de una cláusula no prueba su corrección. Probar dos titulares y anónimo con datos sintéticos, lectura por id y lista, inserción, actualización, cambio de dueño, borrado y RPC, incluyendo denegaciones sin filtraciones. Reconciliar conteos, limpieza, integridad y restauración. Los diez recorridos reales también requieren autorización y entorno protegido.
