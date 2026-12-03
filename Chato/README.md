# Chato — estudio de animación de Chatto

Carpeta de producción aislada de la mascota de LinguaChat. Nombre de carpeta solicitado: `Chato`; nombre del personaje: **Chatto**.

## Dirección aprobada (2026-12-03)
- 2D pixel art de estética 64 bits (no una profundidad de color literal ni un lienzo 64×64 obligatorio), volumen visual y fondo transparente.
- Animación clásica a 12 FPS; sin interpolación ni suavizado, escalado nearest-neighbor.
- Nerdo simpático, curioso y accesible; Lingua enseña, Chatto acompaña y guía visualmente la interfaz. No es tutor pedagógico ni evaluador.
- Presupuesto adicional cero. Blender/3D cancelado. Resolución y paleta definitivas pendientes de aprobación.
- No modificar la aplicación, infraestructura, currículo, ramas existentes ni CLAUDE.md.

## Organización
| Ruta | Uso |
|---|---|
| references/ | Referencias autorizadas (no publicar material sin derechos comprobados). |
| master/ | Sprite maestro y paleta aprobados, versiones y puntos de anclaje. |
| sprites/ | Poses y vistas. |
| layers/ | Partes reutilizables del personaje. |
| animations/ | Proyectos editables y secuencias. |
| exports/ | Sprites PNG + metadatos JSON y formatos derivados aprobados. |
| scripts/ | Automatización local reproducible. |
| qa/ | Validación y evidencias textuales. |
| docs/ | Especificaciones y catálogo. |

Las carpetas de trabajo vacías se crean localmente en la fase 0. Herramientas, entornos virtuales y archivos temporales no se versionan. Las imágenes de referencia y fuentes definitivas aún no se han incorporado. No hay integración con la interfaz ni animaciones implementadas.

Leer AGENTS.md y el CLAUDE.md raíz antes de trabajar. Consultar docs/PLAN.md para las fases. No fusionar ni desplegar desde esta rama sin autorización.
