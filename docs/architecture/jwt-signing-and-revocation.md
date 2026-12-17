# Firma y revocación de tokens: alternativas (G3, G4)

> 2026-11-11, rama local `local/jwt-hardening`. **Ninguna alternativa está elegida.** La elección depende de la configuración real de Supabase, que no se ha consultado. No se migraron claves ni se copió ningún secreto de firma.

## 1. Cómo saber qué firma usa el proyecto (sin escribir)

1. `GET https://<ref>.supabase.co/auth/v1/.well-known/jwks.json`:
   - con `"alg":"ES256"` o `"RS256"`, el proyecto tiene claves asimétricas;
   - con `{"keys":[]}` falta evidencia de una clave pública utilizable. Confirmar el modo de firma antes de tomar decisiones.
2. Solo con autorización y en un entorno privado, conectar la entrada estándar de `python linguachat-backend/scripts/token_shape.py` a un emisor de prueba. Evitar tokens en disco, argumentos, logs y PR. El resumen reduce los campos visibles y no comprueba la firma.

## 2. Las dos alternativas

| | **A. JWKS local** (implementada, apagada) | **B. Consulta al servidor de Auth** (solo diseño) |
|---|---|---|
| Cómo | Firma ES256/RS256 verificada con las claves **públicas** del proyecto, en caché | `GET <emisor>/user` con la clave pública (`apikey`) y el token del usuario. Responde Supabase |
| Sirve con HS256 | **No.** Todo daría 401 (falla cerrado) | **Sí**, sin tener el secreto |
| Secretos en el servidor | Ninguno | Ninguno (la clave pública ya es pública) |
| Latencia por petición | ~0: verificación local en memoria. Solo la primera petición de una instancia nueva, o un `kid` nuevo, descarga el JWKS (tiempo máximo 3 s) | **+1 ida y vuelta** Vercel ↔ Supabase en cada petición sin caché (decenas a cientos de ms según la región). Con caché de ≤ 30 s por `sha256(token)`, y nunca más allá de `exp`, la mayoría de las peticiones no esperan |
| Disponibilidad | Depende del JWKS solo al arrancar o al rotar claves; caché de 10 min | Cada petición sin caché depende de Supabase Auth y de sus límites de frecuencia |
| Si el proveedor no responde | 503 cuando falla la consulta sin una clave vigente. No extender la confianza de claves vencidas | Denegar con 503 ante indisponibilidad temporal. Reservar 401 para identidad inválida |
| Token revocado (sesión cerrada) | Válido hasta `exp` (G4) | Posible revocación inmediata **si** el servidor de Auth rechaza tokens de sesiones cerradas. **Por verificar en el proyecto real**: la documentación no basta para afirmarlo aquí |
| Anónimo y rol | `is_anonymous` y `role` en los claims verificados | Los mismos campos en la respuesta del usuario: se exige `is_anonymous: false`, y `role` según el claim |
| Datos personales | Ninguno: solo `sub` | La respuesta incluye correo y metadatos: el servidor solo conserva el `id` y no registra el cuerpo |
| Cambio de `CLAUDE.md` | Leer el JWKS público | Además, permitir que el servidor llame a Supabase Auth, solo a `/user` y solo con la clave pública |
| Pruebas | 89 + 45 + 9, sin red | Por escribir, con un servidor de Auth simulado: válido, 401, 403, tiempo agotado, 5xx, 429, caché, `exp` |

**Opción mixta:** A para `/chat`, y B solo en `/chat/forget` y Premium, donde la revocación inmediata importa más. Solo tiene sentido si el proyecto ya usa claves asimétricas.

**Migrar a claves asimétricas** (lo que habilita A en un proyecto HS256) toca la autenticación de producción. Queda **fuera** de esta fase: requiere un plan aparte con clave en espera, rotación, ventana, reversión y la aprobación del propietario.

## 3. G4: cerrar sesión y revocación

Actualización para 1.0. La tabla describe el modo de firma aislado. El verificador de esta PR exige además una sesión activa cuando Vercel se identifica mediante `VERCEL=1` o se configura el control estricto. El adaptador compartido se prueba con fuentes sintéticas y Redis efímero. En modo estricto, una firma válida sin autoridad disponible devuelve 503 y una sesión cerrada devuelve 401. No activar en producción.

| Hecho | Prueba |
|---|---|
| Cerrar sesión revoca el *refresh token*: la sesión no se renueva | Ejecutor real: «sign-out revoked the session» (sin ejecutar todavía) |
| Con A, un *access token* ya emitido vale hasta `exp`, y solo para su propia cuenta | `test_documented_limit_a_signed_out_session_s_token_works_until_it_expires` |
| Pasado `exp` (+30 s de margen), 401 | `test_the_window_ends_at_exp` |
| Un token de A, reutilizado tras cambiar de cuenta, solo alcanza datos de A | `test_a_token_kept_after_switching_accounts_reaches_only_its_own_account` |
| El frontend deja de enviar el token al cerrar sesión o cambiar de cuenta | `check-auth-retry`: «account switch…» |

**Para una revocación estricta haría falta una de estas opciones:**
1. B en las rutas afectadas, si se confirma que el servidor de Auth rechaza tokens de sesiones cerradas.
2. Un `exp` más corto en el proyecto: menor ventana y más renovaciones. Cambia la configuración de producción y lo decide el propietario.
3. Una lista de sesiones cerradas en el servidor. Requiere una fuente durable y un almacén compartido de denegaciones. La implementación de prueba no está autorizada en producción.
4. Límites de sesión del proveedor (duración o inactividad), según el plan contratado. Requiere decidir sobre el plan.

## 4. Antes de activar (pendiente de autorización)

1. Leer el JWKS y la forma de un token real (§1).
2. Con JWKS asimétrico, aún se necesitan el control de sesiones compartido, validación de aislamiento y aprobación. Ver [SECURITY.md](../../SECURITY.md).
3. Con HS256: decidir entre B (cambio de `CLAUDE.md`) y un plan de migración. **No** activar A.
4. Aprobar `CLAUDE.md` y las dependencias fijadas (`requirements-jwt.lock`).
