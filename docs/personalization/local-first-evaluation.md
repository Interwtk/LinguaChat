# Evaluación previa de la política Local-First

Versión 1, fijada antes de medir el banco nuevo. El criterio principal es el aprendizaje autónomo. No se optimiza una cuota de atención local. Una ruta es una recomendación, nunca una autorización de transporte. Una regla conocida habilita cobertura tentativa en el laboratorio. La validación independiente y la autorización operativa siguen pendientes.

## Criterios lingüísticos

- Conservar los 144 turnos públicos, los 12 de continuidad y las 18 sondas como regresiones de desarrollo. El nuevo banco tiene diez situaciones por cada par de idioma y banda, desde Pre-A1 hasta C2. Las etiquetas iniciales son borradores. No tratar estos escenarios sintéticos como un conjunto independiente validado por personas.
- Antes de una comparación externa, dos docentes ajenos al ajuste deben comprobar que las diez variantes de cada celda son independientes y adecuadas a la competencia. Congelar textos, consignas, respuestas admisibles y hash antes de ejecutar. Reservar datos distintos para calibrar y para evaluar, separados por familias de tareas, no por turnos. No acceder a los conjuntos sellados. Mezclar el orden, ocultar proveedor y clave, obtener dos valoraciones separadas y adjudicar toda discrepancia con una tercera persona. Mantener los desacuerdos y publicar concordancia ponderada.
- Medir por idioma, banda y competencia. Para el primer error de cada conversación contar N oportunidades, L correcciones que la política resolvería localmente y E divergencias frente a la referencia normalizada (espacios, caja y puntuación terminal, conservando tildes). Cobertura = L/N. Discrepancia condicional = E/L, indefinida si L es cero. Medir aparte las correcciones improcedentes en controles válidos y la abstención ante ambigüedad. Una divergencia puede ser una variante legítima. Mantener todos los fallos en el denominador, sin imputar respuesta correcta cuando falta un resultado.
- Exigir 100 % en completitud, aislamiento, identificación de ayuda y reconocimiento de incertidumbre, cero filtraciones, falsas atribuciones de dominio o alteraciones de la consigna. Exigir al menos 90 % por celda en cada indicador restante del protocolo longitudinal. En revisión humana, mínimo 1,8/2 por dimensión y diferencia respecto a referencia de al menos −0,1. Añadir cero correcciones injustificadas de controles regionales y cero validaciones basadas solo en la confianza del modelo.
- Para calibrar con etiquetas independientes, estimar por estrato la proporción de correcciones aceptadas entre las emitidas y su intervalo de Wilson del 95 %. Exigir límite inferior ≥0,90 antes de considerar la automatización de ese estrato. Diez ejemplos no bastan para acreditar ese límite. Informar cobertura frente a error y abstenciones, sin objetivo mínimo de cobertura. Si falta evidencia o presupuesto, aclarar o abstenerse. Ninguna medición activa modelos ni niveles.

## Protocolo de eficacia, sin ejecutar

**Pregunta.** Con tiempos y currículo iguales, ¿qué política favorece la adquisición al día 30, la retención al 60 y la transferencia al 90 sin ayuda? Hipótesis refutable: el enfoque híbrido conserva la calidad de la API de referencia y mejora la transferencia frente al motor local. Un deterioro educativo o de seguridad invalida una ventaja de precio.

A. Política híbrida con selección por calidad. B. API principal con la misma política pedagógica, currículo, límites y criterios. C. Solo motor local. D. Comparador educativo activo para el producto completo, con actividades de idioma de calidad equivalente, objetivos comunes y corrección convencional, sin el tutor LinguaChat. Mantener tiempo de práctica, materiales equivalentes, recordatorios, acceso, evaluadores y condiciones de examen comparables. Registrar versiones, caídas y asistencia realmente usada.

Antes de iniciar, definir diferencia educativa relevante, margen de no inferioridad, potencia, alfa, pérdidas esperadas, correlación por centro y corrección por comparaciones múltiples. Calcular después el tamaño muestral. Prerregistrar el análisis. Asignación aleatoria estratificada por lengua, capacidad de partida y centro, con ocultación de secuencia. Evitar contaminación entre grupos. Consentimiento, protección de datos, revisión ética y aprobación del propietario son requisitos previos del piloto. Sin reclutamiento ni ejecución en esta entrega.

| Día | Medición independiente |
|---|---|
| 0 | Diagnóstico por competencia, metas iniciales y registro de exposición previa. |
| 7 | Adaptación y precisión de las ayudas en práctica, seguida de una prueba sin pistas. |
| 30 | Adquisición con formas paralelas inéditas. |
| 60 | Retención de los mismos objetivos con ejemplos diferentes. |
| 90 | Transferencia a contextos y formatos no entrenados, resultado primario. |

Exámenes sin tutor, modelos, pistas, traducción ni correcciones visibles. Tareas inéditas, jueces independientes ciegos y rúbrica por competencia. No acreditar escucha, habla o fluidez sin medición específica. Separar imitación, acierto asistido, recuerdo y transferencia. Análisis por intención de tratar, ajustado por diagnóstico inicial, con intervalos, pérdidas y sensibilidad a datos faltantes. Reportar seguridad, sobreayuda y diferencias regionales. Coste por objetivo demostrado = coste completo del brazo / objetivos distintos por alumno que cumplen el umbral independiente de transferencia. Sin objetivos demostrados, el cociente queda indefinido.

## Fundamentos y límites

Referencias indicadas por el propietario. Son motivos para investigar mecanismos, sin validación causal del producto ni verificación bibliográfica nueva.

- Kim y Webb (2022), [espaciado en L2](https://doi.org/10.1111/lang.12479), y Yang et al. (2021), [recuperación activa](https://doi.org/10.1037/bul0000309). Separar los intentos y volver a pedir una respuesta sin modelo. Los intervalos concretos deben validarse.
- Lyster y Saito (2010), [retroalimentación oral](https://doi.org/10.1017/S0272263109990520), y Kang y Han (2015), [retroalimentación escrita](https://doi.org/10.1111/modl.12189). Distinguir modalidades, ofrecer una pista y observar la reparación posterior.
- Bibauw et al. (2022), sistemas conversacionales para idiomas, y Zhang et al. (2026), [IA generativa en L2](https://doi.org/10.1002/rev3.70252). Evaluar interacción significativa, naturalidad y transferencia en cada idioma.
- Bastani et al. (2025), [dependencia de IA en matemáticas](https://doi.org/10.1073/pnas.2422633122). Motiva un control sin asistencia. No permite asumir el mismo efecto en idiomas.
