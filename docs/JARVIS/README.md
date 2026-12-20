# Friday · Carpeta del proyecto

El código, el panel y los documentos se mantienen en una sola copia del repositorio. Esta carpeta reúne las fuentes históricas y da acceso a las guías vigentes. Las plantillas biométricas, el historial y los pesos descargados permanecen fuera del repositorio. Para consultar este índice desde la barra usa Proyecto y luego `/doc 1`. Busca en el contenido con `/buscar Kalman`.

## Lo que ya se puede probar

- [Instalación y continuidad en Codex](../../CONTINUAR_EN_CODEX.md). Identificar la copia correcta y conservar las modificaciones locales.
- [Panel de Quickshell y voz](../../JARVIS.md). Probar el asistente desde la píldora y revisar los permisos.
- [Laboratorio matemático y de percepción](../research/LABORATORIO.md). Series binarias, mediciones continuas, rechazo de coincidencias ambiguas, sensores y conexiones.
- [Estado y límites](../development/estado.md), [arquitectura](../architecture/arquitectura.md) y [seguridad](../security/seguridad.md). El contexto histórico puede describir otras versiones.

## Criterios para seguir desarrollando

1. **Probabilidad.** Medir en orden temporal antes de aprender cada dato. Comparar Brier y RMSE contra predictores sencillos. Validar por habitación, dispositivo y hora sin mezclar el futuro con el entrenamiento. Un pronóstico no sustituye el almacenamiento de hechos ni equivale al modelo de lenguaje de ChatGPT. El histórico de texto tiene límites de retención y coste que también se deben medir.
2. **Especialistas bajo demanda.** Las «miniconciencias» son módulos de software. Hoy se seleccionan mediante botones y comandos. Para la siguiente versión, medir latencia, RAM y VRAM, evaluar un filtro de intención con opción de abstención y presupuestar el paralelismo. Probar primero en CPU. La GPU se reservaría para los modelos que obtengan una mejora demostrada. No activar sensores por inferencia.
3. **Percepción y voz.** Ajustar umbrales con muestras consentidas de distintas sesiones y medir falsos positivos y rechazos. Mantener separados reconocimiento de hablante, transcripción y síntesis. Comenzar la transcripción futura con pulsar para hablar. Registrar únicamente eventos de texto necesarios con caducidad. Los clips opcionales requieren una acción y límites explícitos. No hay grabación continua.
4. **Entorno 3D.** Definir habitaciones, ejes en metros, posición, instante, incertidumbre y origen de la observación. Empezar por marcadores QR asociados a identificadores locales. Validar cada identificador contra una tabla de acciones permitidas. Evitar ejecutar texto procedente de códigos o imágenes. Añadir después rutas de prueba, tiempos y zonas excluidas en simulación.
5. **Inventario y temperatura.** Separar un código de producto de una unidad física. Registrar altas, consumos, cantidades y fecha de verificación. Proponer una lista semanal explicando faltantes y lecturas dudosas. Para una lectura de 60 °C distinguir predicción, medida, lectura vencida y alarma. Probar fallos de sensor y pérdida de conexión. Las funciones de seguridad térmica y corte deben ser independientes del asistente.
6. **Integraciones futuras.** Interfaces versionadas para sensores y equipos auxiliares. Los servicios educativos y de exámenes requieren una separación de datos y permisos propia. La presencia de una cara, la postura de las manos o una coincidencia de voz no bastan para atribuir conductas. No transferir perfiles del hogar.

## Proyectos universitarios consultados

[OpenJarvis de Stanford](https://openjarvis.stanford.edu/) propone ejecutar asistentes personales sobre hardware local. Interesa comparar sus mediciones, manejo de memoria y selección de recursos. [Jarvis de Washington y Tokio](https://jarvis.cs.washington.edu/) estudia intervenciones de voz en conversaciones de grupo con un documento compartido. Puede orientar el diseño de turnos y de cuándo guardar silencio. Ambos son referencias de investigación. Esta versión funciona sin instalarlos.

## Procedencia de los documentos

Los antecedentes son material de consulta. Las versiones, rutas y recomendaciones internas pueden estar desactualizadas. Se recuperaron 28 documentos de tres ramas. Dos investigaciones de Gemini ya coincidían byte por byte con las de docs/research y tienen enlaces de referencia en lugar de repetir el contenido.

| Origen | Revisión | Entradas |
|---|---|---|
| [Auditorías de Claude](archivo/auditorias/claude/) | [122aca13](https://github.com/Polaris09-1/Jarvis-Joseph/tree/122aca1380463c5f204d647c2bca6df71779c7d3) | 15 |
| [Gemini](archivo/docs/investigaciones/gemini/) y [guía inicial](archivo/docs/investigaciones/antecedentes/) | [d32b9cf7](https://github.com/Polaris09-1/Jarvis-Joseph/tree/d32b9cf75d02fed39b4d3eee2b51aaaf413e6497) | 6 |
| [Grok](archivo/docs/investigaciones/grok/) | [e82045f5](https://github.com/Polaris09-1/Jarvis-Joseph/tree/e82045f53d7c5b6b46bfababb755a8ccafdcc019) | 7 |

## Catálogo del panel

1. [Friday](README.md)
2. [CONTINUAR EN CODEX](../../CONTINUAR_EN_CODEX.md)
3. [Panel de Friday](../../JARVIS.md)
4. [LABORATORIO](../research/LABORATORIO.md)
5. [estado](../development/estado.md)
6. [arquitectura](../architecture/arquitectura.md)
7. [seguridad](../security/seguridad.md)
8. [CONTEXTO JARVIS](../../CONTEXTO_JARVIS.md)
9. [Guía general](../../README.md)
10. [desarrollo](../development/desarrollo.md)
11. [THIRD PARTY NOTICES](../../THIRD_PARTY_NOTICES.md)
12. [INVESTIGACION ASTRYX JARVIS](../research/INVESTIGACION_ASTRYX_JARVIS.md)
13. [INVESTIGACION ECOSISTEMA JARVIS](../research/INVESTIGACION_ECOSISTEMA_JARVIS.md)
14. [OBSIDIAN](../../OBSIDIAN.md)
15. [integracion-full-audit-obsidian](../entregas/integracion-full-audit-obsidian.md)
16. [2026-12-03 PR2 integration-full-audit-obsidian](archivo/auditorias/claude/2026-12-03_PR2_integration-full-audit-obsidian.md)
17. [claude](archivo/auditorias/claude/README.md)
18. [ARQUITECTURA JARVIS NEXT](archivo/auditorias/claude/fable/2026-11-12_jarvis-next/ARQUITECTURA_JARVIS_NEXT.md)
19. [AUDITORIA TECNICA JARVIS](archivo/auditorias/claude/fable/2026-11-12_jarvis-next/AUDITORIA_TECNICA_JARVIS.md)
20. [DECISIONES TECNICAS JARVIS](archivo/auditorias/claude/fable/2026-11-12_jarvis-next/DECISIONES_TECNICAS_JARVIS.md)
21. [INVESTIGACION TECNOLOGIAS JARVIS](archivo/auditorias/claude/fable/2026-11-12_jarvis-next/INVESTIGACION_TECNOLOGIAS_JARVIS.md)
22. [ROADMAP JARVIS NEXT](archivo/auditorias/claude/fable/2026-11-12_jarvis-next/ROADMAP_JARVIS_NEXT.md)
23. [2026-11-13 estado-improvement-full-audit](archivo/auditorias/claude/fable/2026-11-13_estado-improvement-full-audit.md)
24. [fable](archivo/auditorias/claude/fable/README.md)
25. [ESTADO GLOBAL JARVIS 2026-11-13](archivo/auditorias/claude/investigaciones/2026-11-13_estado-global/ESTADO_GLOBAL_JARVIS_2026-11-13.md)
26. [AUDITORÍA FLY LAB](archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/AUDITORÍA_FLY_LAB.md)
27. [COMPARACIÓN FLY LAB JARVIS](archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/COMPARACIÓN_FLY_LAB_JARVIS.md)
28. [CONCLUSIONES Y PRIORIDADES](archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/CONCLUSIONES_Y_PRIORIDADES.md)
29. [DISEÑO ARQUITECTÓNICO](archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/DISEÑO_ARQUITECTÓNICO.md)
30. [PROPUESTAS ALGORÍTMICAS JARVIS](archivo/auditorias/claude/investigaciones/2026-11-15_fly-lab/PROPUESTAS_ALGORÍTMICAS_JARVIS.md)
31. [GUIA JARVIS INICIAL](archivo/docs/investigaciones/antecedentes/GUIA_JARVIS_INICIAL.md)
32. [INVESTIGACION SEGURIDAD ANTIGRAVITY](archivo/docs/investigaciones/gemini/INVESTIGACION_SEGURIDAD_ANTIGRAVITY.md)
33. [gemini](archivo/docs/investigaciones/gemini/README.md)
34. [REGISTRO RECUPERACION SESIONES](archivo/docs/investigaciones/gemini/REGISTRO_RECUPERACION_SESIONES.md)
35. [ARQUITECTURA PERSONALIDAD](archivo/docs/investigaciones/grok/ARQUITECTURA_PERSONALIDAD.md)
36. [ESPECIFICACION COMPORTAMIENTO](archivo/docs/investigaciones/grok/ESPECIFICACION_COMPORTAMIENTO.md)
37. [INVESTIGACION PERSONALIDAD JARVIS](archivo/docs/investigaciones/grok/INVESTIGACION_PERSONALIDAD_JARVIS.md)
38. [PROMPT PERSONALIDAD JARVIS](archivo/docs/investigaciones/grok/PROMPT_PERSONALIDAD_JARVIS.md)
39. [grok](archivo/docs/investigaciones/grok/README.md)
40. [RECUPERACION INVESTIGACION ANTERIOR](archivo/docs/investigaciones/grok/RECUPERACION_INVESTIGACION_ANTERIOR.md)
41. [REGISTRO INVESTIGACIONES](archivo/docs/investigaciones/grok/REGISTRO_INVESTIGACIONES.md)
