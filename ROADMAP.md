# LinguaChat 1.0

Fuente canónica en main. Prioridad inmediata de [seguridad y privacidad](SECURITY.md). Las pruebas automatizadas se separan de validación humana, datos reales y permisos de lanzamiento. Ver [estado](STATE.md) y [trabajo pendiente](TASKS.md).

| Fase | Estado de partida y avance | Evidencia que falta para cerrarla |
|---|---|---|
| 0 · Continuidad | Base consolidada en GitHub, entorno Cloud disponible y cola histórica reconciliada en la PR | Revisión humana, integración y repetir el ciclo desde el entorno publicado |
| 1 · Seguridad | En revisión. Aislamiento de respuestas, firma local, revocación compartida bajo prueba, Redis aislado, cuotas, CSP y protección de escrituras | Firma real, revocación compartida, autorización, RLS, G5 en almacén de red y G6 en navegador con cuentas de prueba autorizadas |
| 2 · Privacidad | En curso. Ciclo local de datos A/B, configuración de chat filtrada, exportación sin pase, adaptador público sin historial compartido anónimo e inventario SQL reducido | Remediación autorizada, exportación y supresión efectivas, retención, restauración, privacidad de proveedores y revisión chilena |
| 3 · Pedagogía | Diagnóstico por curso e intereses opcionales. Práctica guiada y recuperación por vencimiento y recurrencia con memoria mínima por regla | Probar separación por idioma, curso y nivel, errores recurrentes, repetición y transferencia con evidencia independiente. No inferir dominio por asistencia |
| 4 · IA | Adaptadores disponibles. Transporte con límite de entrada y esquema, reserva conservadora y doble de proveedor. Sin presupuesto real | Evaluación con dobles de inyección, límites, calidad, latencia y reparto de cuotas entre instancias antes de optar a una prueba aprobada |
| 5 · Currículo | Pre-A1 congelado. A1–C2 cerrados en ambos itinerarios. Se corrige la dirección de un diálogo durante la evaluación | Alinear la fuente de see_you_on_friday:2 en propuesta separada y completar A1 de español. Revisión lingüística y pedagógica humana antes de abrir contenido |
| 6 · UX | Bandeja por idioma, notas con foco contenido, diagnóstico e intereses probados con Chrome sin red | Recorrer registro, recuperación, sesión, progreso y errores en 390 y 1440 px, teclado, contraste, RTL y movimiento reducido. Mascota 2D transparente a 12 FPS, sin sustituir arte |
| 7 · Rendimiento | Separación de la bandeja. El contenido curricular sigue bajo demanda con la estructura de niveles en la entrada | Medir antes y después del diferido, memoria y red en equipos modestos. Carga aislada autorizada con p50, p95, errores y concurrencia |
| 8 · QA | GitHub Actions con datos sintéticos, Redis, Chrome, historial P3 y garantías de publicación | Dos ciclos limpios consecutivos sobre la misma revisión y diez recorridos de Auth cuando estén autorizados. Conjuntos privados fuera de CI |
| 9 · Operación | QA de PR y bloqueo de despliegue preservados | Simular caída, reversión y recuperación sin tocar producción. Definir alertas, retención de métricas y responsable |
| 10 · Comercial | Bloqueada. Premium y cobros apagados | Resolver seguridad crítica y privacidad, piloto humano, presupuesto, soporte, impuestos, contratos y autorización de lanzamiento |

Cada cambio funcional necesita una prueba propia y revisión. No combinar currículo, traducciones ni activaciones de infraestructura en la PR de seguridad.

### Criterio pedagógico del segundo bloque

Antes, el tutor elegía la primera regla vencida por orden del catálogo. La hipótesis es que priorizar la fecha de repaso más antigua y desempatar por recurrencia reduce la postergación de dificultades sin aumentar la carga. Se conserva el calendario, la distinción entre respuesta independiente y asistida y la prioridad de corregir el turno actual. Las bases léxicas se usan solo para evitar ejemplos repetidos cuando el repaso vence. Ver [recuperación y espaciado, apartados 3 y 4](docs/research/learning-science-foundation.md) y las pruebas de chat y del motor local. En piloto autorizado, comparar recuerdo sin ayuda a varios días y transferencia a un ejemplo nuevo por regla e idioma. Reconsiderar el orden si empeora la transferencia o crece la espera de reglas recurrentes. El resultado de CI no mide eficacia con estudiantes.
