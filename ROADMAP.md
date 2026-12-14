# LinguaChat 1.0

Fuente canónica en main. Prioridad inmediata de [seguridad y privacidad](SECURITY.md). Las pruebas automatizadas se separan de validación humana, datos reales y permisos de lanzamiento. Ver [estado](STATE.md) y [trabajo pendiente](TASKS.md).

| Fase | Estado de partida y avance | Evidencia que falta para cerrarla |
|---|---|---|
| 0 · Continuidad | Base consolidada en GitHub, entorno Cloud disponible y cola histórica reconciliada en la PR | Revisión humana, integración y repetir el ciclo desde el entorno publicado |
| 1 · Seguridad | En revisión. Aislamiento de respuestas, JWKS y controles de sesión, privacidad HTTP, compilación y límites del proveedor | Firma real, revocación compartida, autorización, RLS, G5 en almacén de red y G6 en navegador con cuentas de prueba autorizadas |
| 2 · Privacidad | En curso. Informes anteriores identificados, prevención en índice, inventario SQL reducido | Remediación autorizada, exportación y supresión efectivas, retención, restauración, privacidad de proveedores y revisión chilena |
| 3 · Pedagogía | Motor local y progreso por cuenta existentes | Probar separación por idioma, curso y nivel, errores recurrentes, repetición y transferencia con evidencia independiente. No inferir dominio por asistencia |
| 4 · IA | Adaptadores disponibles. Transporte real bloqueado sin autorización y presupuesto compartido | Evaluación con dobles de inyección, límites, calidad, latencia y reparto de cuotas entre instancias antes de optar a una prueba aprobada |
| 5 · Currículo | Pre-A1 congelado. A1–C2 cerrados en ambos itinerarios | Reproducir see_you_on_friday:2 en propuesta separada. Revisión lingüística y pedagógica humana antes de abrir contenido |
| 6 · UX | Conservar los cuatro destinos y los maestros de Chatto | Recorrer registro, recuperación, sesión, progreso y errores en 390 y 1440 px, teclado, contraste, RTL y movimiento reducido. Mascota 2D transparente a 12 FPS, sin sustituir arte |
| 7 · Rendimiento | Hay límites de entrada y presupuesto de carga | Medir antes y después del diferido, memoria y red en equipos modestos. Carga aislada autorizada con p50, p95, errores y concurrencia |
| 8 · QA | GitHub Actions con datos sintéticos e historial P3 | Dos ciclos limpios consecutivos sobre la misma revisión y diez recorridos de Auth cuando estén autorizados. Conjuntos privados fuera de CI |
| 9 · Operación | QA de PR y bloqueo de despliegue preservados | Simular caída, reversión y recuperación sin tocar producción. Definir alertas, retención de métricas y responsable |
| 10 · Comercial | Bloqueada. Premium y cobros apagados | Resolver seguridad crítica y privacidad, piloto humano, presupuesto, soporte, impuestos, contratos y autorización de lanzamiento |

Cada cambio funcional necesita una prueba propia y revisión. No combinar currículo, traducciones ni activaciones de infraestructura en la PR de seguridad.
