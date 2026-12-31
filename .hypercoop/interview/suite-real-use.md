# Suite HelixSkills para uso real

Solicitud fuente: `abed090e-e43c-4037-812e-a2a281a9cb82`.

## Cobertura del proyecto

| Tema | Estado | Decisión o evidencia |
| --- | --- | --- |
| Resultado | clear | Mejorar a fondo la suite para uso real con Hypercoop Teamwork seguido de Swarm. |
| Núcleo | clear | HelixDesign: diseño excelente transferido desde referencias inspeccionables con código, demos, ejemplos y terminología. HelixLuma: efectos visuales avanzados mediante código y recetas, sin editor manual obligatorio. |
| Usuarios | clear | Diseñadores, desarrolladores y usuarios de agentes; Codex, Claude Code y Gemini CLI (`README.md`). |
| Alcance y exclusiones | clear | Producción. Primera ola sólo HelixDesign y HelixLuma. No añadir paquetes de skills, desplegar producción ni mergear sin aprobación. El backlog Game UI va en un carril posterior que no bloquea el núcleo. |
| Comportamiento | clear | Design usará paquetes curados offline y complementará con investigación web cuando esté disponible. Luma entregará efectos locales nuevos con parámetros editables, recetas, inputs y previews reproducibles. |
| Casos límite y errores | clear | Herramientas ausentes, dependencias opcionales, entradas difíciles, fallos de backend, licencias y límites de inspección deben quedar explícitos; no se afirma calidad visual sin artefactos. |
| Aspecto | clear | Referencias y alternativas genuinas, no un único estilo impuesto. Cada técnica debe transferirse al brief y no copiarse ciegamente. |
| Datos y contenido | clear | Referencias con procedencia, URL cuando exista, evidencia inspeccionada, código/demo original o reutilizable bajo su licencia, vocabulario y criterios de transferencia. |
| Integraciones | clear | Design funciona offline y puede ampliar con web. Luma conserva su pipeline local; editores existentes no pasan a ser obligatorios. |
| Restricciones | clear | `best quality` (“super duper giga best quality”), modelos mixtos a máxima calidad salvo tareas simples o casos donde razonar más enrede. |
| Nivel de calidad | clear | Producción: portabilidad, seguridad de dependencias, pruebas amplias, instalación limpia, QA aislado y validación visual. |
| Verificación | clear | Línea base 54 tests OK, 3 skips. Piloto comparativo/visual para corregir y batería completa como puerta final, además de tests técnicos y evidencia reproducible. |

## HelixDesign

| Tema | Estado | Decisión o evidencia |
| --- | --- | --- |
| Resultado y núcleo | clear | Contraparte a frontend-design, taste-skill e impeccable; ventaja basada en referencias ejecutables y lenguaje preciso. |
| Referencias | clear | Paquetes curados offline con código/demos más investigación web cuando esté disponible. |
| Comportamiento | clear | Cada referencia útil debe conectar observación, vocabulario, transferencia al brief, código/demo, verificación y límites de copia/procedencia. |
| Verificación | clear | Piloto A/B comparable y batería completa ciega; pruebas de render, responsive, accesibilidad, estados, fidelidad al brief y diversidad. Game UI alimenta un carril posterior. |

## HelixLuma

| Tema | Estado | Decisión o evidencia |
| --- | --- | --- |
| Resultado y núcleo | clear | Crear y editar efectos visuales avanzados mediante código y recetas reproducibles, sin editor manual obligatorio. |
| Comportamiento | clear | Efectos insignia locales, parámetros editables, recetas versionadas, previews, composición y handoff completo. |
| Catálogo externo | not relevant para esta ola | La pregunta sobre convertir todo, convertir insignia o eliminar entradas fue omitida. No se autorizó una migración/reclasificación del catálogo existente: no se convertirán, eliminarán ni reclasificarán entradas externas bajo esa propuesta. Se conserva el comportamiento existente y el trabajo nuevo se limita a capacidades locales claramente delimitadas. |
| Verificación | clear | Pruebas numéricas y de recetas, fixtures visuales, demos antes/después, instalación limpia y backend checks; dependencias ausentes se instalan en entorno aislado o se reportan como skips. |

## Aprobación

El usuario aprobó la solicitud reformulada completa mediante la pregunta `c7a435e8-1dcb-442a-a7e0-22906ec27639`, incluidos los ocho familias insignia, las doce referencias ejecutables, las puertas de evaluación y el glosario propuesto. Los contratos AC-200–AC-214 y tareas T200/T201/T202, T300–T306, T340, T350, T400–T408, T410 y T500–T502 implementan esa aprobación. No se escribió código de aplicación durante discovery.
