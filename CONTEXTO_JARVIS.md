# JARVIS — Contexto general del proyecto

## 1. Propósito

JARVIS es un proyecto de desarrollo independiente cuyo objetivo es construir un asistente personal local, inteligente, multimodal y extensible.

No queremos simplemente un chatbot con acceso a herramientas. Queremos un sistema capaz de conversar, comprender su entorno, recordar información, investigar, planificar y ejecutar acciones autorizadas.

El proyecto debe desarrollarse con arquitectura propia, modular y mantenible. Se pueden estudiar y reutilizar ideas, patrones y componentes de proyectos open source, pero no queremos instalar un framework completo y cambiarle el nombre.

## 2. Objetivo general

La visión de JARVIS contempla:

1. Conversación natural por voz en tiempo real.
2. Reconocimiento de voz y reconocimiento/verificación del hablante.
3. Memoria a largo plazo y conocimiento estructurado.
4. Aprendizaje de preferencias con consentimiento.
5. Control del ordenador y automatización segura.
6. Visión mediante cámara, pantalla, OCR y detección de objetos.
7. Investigación web y análisis de documentos.
8. Planificación, herramientas y subagentes.
9. Integración con servicios y dispositivos.
10. Interfaz gráfica propia.

Estas capacidades no existen todavía en su totalidad. Deben implementarse progresivamente y verificarse mediante pruebas.

## 3. Hardware y entorno actual

Equipo principal:
- ASUS TUF A15 FA507NU-LP037A.
- AMD Ryzen 7 7735HS.
- NVIDIA RTX 4050 de 6 GB.
- 16 GB de RAM DDR5.
- SSD de 1 TB.

Software:
- Arch Linux.
- Entorno gráfico basado en niri y Quickshell.
- Python 3.14.9.
- Ollama local.
- Modelo utilizado: qwen3.5:4b.
- Dependencia Python Ollama: versión 0.6.3, verificada en el entorno original.
- Entorno virtual original: ~/jarvis/.venv.

El desarrollo debe considerar las limitaciones de VRAM y RAM. No asumir que se dispone de hardware de servidor.

## 4. Estado actual del proyecto

> Sección actualizada en la rama `improvement/full-audit`. Describe lo implementado; el detalle
> está en `README.md`, `docs/architecture/arquitectura.md` y `docs/security/seguridad.md`.
> La versión original (un único `jarvis.py`, `tools/files.py` y `tools/router.py`) es el commit
> `86962da`.

El código vive en `src/jarvis/`:

    src/jarvis/
    ├── main.py          arranque
    ├── core/            configuración, excepciones, logging, composición
    ├── ai/              cliente de Ollama, prompt, contexto, motor de conversación
    ├── memory/          recuerdos e historial
    ├── security/        riesgo R0-R4, política, autorizaciones, auditoría, motor
    ├── tools/           registro, router y herramientas de archivos
    ├── agents/          subagentes y orquestador
    ├── integrations/    estado para la píldora del escritorio
    └── interfaces/      terminal y confirmación por teclado

### 4.1. Aplicación principal

- Conversación en streaming con Ollama mediante un cliente propio (tiempos de espera, reintentos,
  errores diferenciados).
- Comandos `/recuerda`, `/memoria`, `/olvida`, `/nuevo`, `/tarea`, `/herramientas`, `/auditoria`,
  `/ayuda` y `/salir`.
- El ciclo completo de llamadas a herramientas está integrado, con un máximo de tres rondas.

Configuración por defecto (`~/.config/jarvis/config.toml`, opcional):
- Modelo: qwen3.5:4b.
- Nombre: JARVIS. Tratamiento: Señor.
- Historial máximo: 30 mensajes.
- Contexto: 4096 tokens.
- Datos: ~/.local/share/jarvis/ (`recuerdos.json`, `historial.json`, auditoría y papelera).
  `memoria.json` se importa la primera vez y no se modifica.

### 4.2. Herramientas de archivos

Diez herramientas: listar, buscar, información, leer, crear, modificar, mover, enviar a la
papelera, restaurar y listar la papelera.

Conservan las protecciones de la versión original (límite al directorio personal, directorios y
nombres protegidos, rechazo de enlaces simbólicos y duros, límite de lectura de 1 MB, descriptores
de archivo, solo archivos regulares de texto) y las extienden a la escritura.

### 4.3. Router y motor de seguridad

El router valida nombre y argumentos y entrega cada petición al motor de seguridad, que clasifica
el riesgo (R0-R4), aplica la política, pide confirmación humana cuando corresponde, revalida antes
de ejecutar y audita. No existe una herramienta de shell arbitraria.

### 4.4. Integración de escritorio

`integracion/` está organizada en `niri/`, `quickshell/`, `tmux/` y `bin/`, sin rutas fijas a
`~/jarvis`. El instalador es idempotente, tiene modo de simulación y solo deshace lo que instaló.
Ver `JARVIS.md`.

## 5. Estado de pruebas

Comando:

    scripts/check.sh

Ejecuta ruff, mypy en modo estricto y pytest. Resultado en la rama `improvement/full-audit`:
315 pruebas aprobadas en Python 3.11, 3.13 y 3.14.

Las 65 pruebas de la versión original se reorganizaron: los comportamientos que protegían siguen
cubiertos por las pruebas nuevas, ahora a través del motor de seguridad.

No cubierto por pruebas automáticas: un servidor Ollama real con el modelo real, y la integración
con niri, Quickshell, tmux y Alacritty.

Toda nueva implementación debe conservar las pruebas existentes y añadir pruebas para cada nueva
capacidad.

## 6. Tool calling con Ollama

Se comprobó experimentalmente que Ollama Python 0.6.3 permite enviar herramientas a ollama.chat.

Qwen 3.5 4B generó llamadas reales a herramientas.

Observaciones:
- Con streaming, las llamadas pueden aparecer en chunks intermedios.
- No se debe depender únicamente del último chunk.
- Es necesario acumular las llamadas recibidas durante todo el streaming.
- El modelo puede generar argumentos incorrectos o rutas no autorizadas.
- El router debe validar todas las solicitudes.

Flujo propuesto:

    Usuario
       |
       v
    Modelo local
       |
       v
    Solicitud de herramienta
       |
       v
    Autorización centralizada
       |
       v
    Validación de argumentos
       |
       v
    Herramienta permitida
       |
       v
    Resultado tratado como dato no confiable
       |
       v
    Modelo local
       |
       v
    Respuesta final

Se propuso limitar las rondas de herramientas a un máximo inicial de tres. Esta decisión debe evaluarse durante el diseño.

Las llamadas y resultados de herramientas deben ser transitorios inicialmente. La memoria actual debe conservar solamente los mensajes del usuario y las respuestas finales del asistente, salvo que se diseñe y pruebe una migración compatible.

## 7. Seguridad: requisito transversal

La seguridad no es una fase opcional ni algo que se agregará al final.

Principios obligatorios:

1. Denegar por defecto.
2. Privilegio mínimo.
3. Lista permitida de herramientas.
4. Validación estricta de argumentos.
5. Autorización centralizada.
6. Separación entre modelo y sistema operativo.
7. Protección de archivos y datos privados.
8. Auditoría de acciones.
9. Límites de recursos y tiempo.
10. Confirmación humana para operaciones sensibles.

El modelo nunca debe tener acceso arbitrario al shell ni al sistema operativo.

El modelo puede proponer acciones. Un componente independiente debe decidir si están permitidas.

Los resultados de herramientas, archivos, documentos y páginas web son datos no confiables. No deben convertirse automáticamente en instrucciones para JARVIS.

Las acciones destructivas o sensibles deben requerir autorización humana explícita. El reconocimiento de voz no es suficiente como único mecanismo de autenticación.

No implementar mecanismos que permitan evadir el control central de seguridad.

## 8. Voz e identidad del hablante

Se investigaron como candidatos:

- SpeechBrain.
- ECAPA-TDNN.
- sherpa-onnx.

SpeechBrain ECAPA-TDNN puede generar embeddings de hablantes y realizar verificación por similitud.

sherpa-onnx ofrece capacidades relacionadas con:
- ASR.
- TTS.
- VAD.
- Diarización.
- Identificación/verificación de hablantes.
- Keyword spotting.

No se debe asumir que estos componentes están instalados ni que su rendimiento está validado en el equipo real.

Arquitectura candidata:

    voice/
    ├── audio_capture.py
    ├── vad.py
    ├── asr.py
    ├── speaker_id.py
    └── tts.py

El usuario principal debe poder ser reconocido para personalizar la experiencia. Los demás usuarios deben tener privilegios limitados.

Un hablante desconocido debe recibir un modo de invitado.

Los perfiles de voz son información biométrica. Su registro y eliminación deben tener consentimiento y controles explícitos.

No crear perfiles de personas automáticamente por el simple hecho de detectarlas con la cámara.

## 9. Visión

Se consideran OpenCV y YOLO como tecnologías candidatas.

Posibles capacidades:
- Captura de cámara.
- Detección de objetos.
- Reconocimiento de elementos.
- OCR.
- Análisis de pantalla.
- Contexto visual para la conversación.

La visión debe tener controles claros de privacidad. No grabar ni almacenar imágenes de forma indiscriminada.

No confundir detección de una persona con identificación de su identidad.

## 10. Memoria y conocimiento

Actualmente la memoria es un JSON local.

La visión futura requiere separar:
- Historial de conversación.
- Memoria de preferencias.
- Personas.
- Objetos.
- Compras.
- Eventos.
- Relaciones.
- Archivos multimedia asociados.

Se han considerado bases de datos relacionales como PostgreSQL y servicios como Supabase o Neon. No existe todavía una decisión definitiva.

La futura arquitectura debe usar un administrador de memoria con operaciones controladas. El modelo no debe acceder directamente a la base de datos.

No inventar datos faltantes. Usar valores nulos cuando corresponda.

Los perfiles de personas, fotografías y voz necesitan consentimiento.

Requisito de discreción social: si el usuario presenta a una persona delante de ella, JARVIS debe saludar naturalmente. No debe preguntar delante de esa persona si desea registrarla. Puede consultar al usuario en privado después.

## 11. Investigación de proyectos externos

Se incluyen dos investigaciones:

- docs/research/INVESTIGACION_ECOSISTEMA_JARVIS.md
- docs/research/INVESTIGACION_ASTRYX_JARVIS.md

### OpenClaw

Repositorio de referencia:
https://github.com/openclaw/openclaw

Documentación:
https://docs.openclaw.ai

Objetivo:
Estudiar su arquitectura, gateway, sesiones, herramientas, canales, skills, subagentes, automatizaciones y capacidades multimodales.

No instalar OpenClaw como sustituto de JARVIS.

No copiar componentes sin revisar su código, licencia, dependencias y riesgos de seguridad.

La arquitectura y el control de permisos de JARVIS deben seguir siendo propios.

### Astryx de Meta

Repositorio:
https://github.com/meta/astryx

Sitio:
https://astryx.atmeta.com/

Astryx es un sistema de diseño para interfaces frontend, no un modelo de IA ni un agente.

Su posible utilidad está en la futura interfaz gráfica:
- Chat.
- Paneles.
- Configuración.
- Memoria.
- Controles.
- Dashboards.

La arquitectura considerada es mantener el núcleo de JARVIS en Python y evaluar Astryx como frontend separado.

No migrar todo el núcleo a React.

Revisar la investigación y verificar compatibilidad, licencia, dependencias y viabilidad antes de adoptar cualquier componente.

## 12. Personalidad y comportamiento

La personalidad debe ser propia, no una imitación literal de otro asistente.

Características deseadas:
- Inteligente.
- Analítico.
- Paciente.
- Tranquilo.
- Seguro sin arrogancia.
- Educado sin exceso de formalidad.
- Humor sutil.
- Natural en español.
- Capaz de reconocer errores.
- Capaz de cuestionar decisiones incorrectas.
- Discreto en situaciones sociales.
- Proactivo sin ser invasivo.

JARVIS no debe obedecer ciegamente. Debe explicar riesgos, incertidumbres y alternativas.

El usuario conserva el control de las acciones.

La personalidad definitiva todavía debe diseñarse y validarse con el usuario.

## 13. Interacción con el usuario y forma de trabajo

El usuario está aprendiendo programación y quiere comprender cómo se construye JARVIS.

Las explicaciones deben ser claras y progresivas. No ocultar decisiones técnicas importantes ni generar complejidad innecesaria.

El usuario valora:
- Código legible.
- Arquitectura modular.
- Seguridad.
- Pruebas verificables.
- Documentación.
- Honestidad sobre limitaciones.
- Progreso real, no porcentajes inventados.

No afirmar que una función está implementada si solo está propuesta o investigada.

No modificar el proyecto original sin autorización explícita.

No ejecutar comandos destructivos ni operaciones Git que alteren el historial sin autorización explícita.

## 14. Separación de proyectos

> Nota (rama `improvement/full-audit`): por decisión posterior del usuario, la reorganización y el
> desarrollo descritos en la sección 4 se hicieron en este mismo repositorio, en una rama de
> trabajo, sin tocar `main` ni el proyecto original en `~/jarvis`. El texto siguiente se conserva
> como contexto de la decisión inicial.

El código contenido en este repositorio representa una copia de referencia del JARVIS original.

El objetivo es que un agente de desarrollo pueda estudiar el código y su contexto antes de diseñar la siguiente versión.

La nueva implementación debe desarrollarse de forma independiente, bajo el nombre de trabajo JARVIS-NEXT.

No sobrescribir ni destruir el proyecto original.

La estructura y el repositorio definitivo de JARVIS-NEXT deben acordarse antes de comenzar a implementar.

## 15. Qué debe hacer el agente que reciba este repositorio

Antes de programar:

1. Leer este documento completo.
2. Leer JARVIS.md.
3. Inspeccionar todos los archivos Python.
4. Inspeccionar todas las pruebas.
5. Inspeccionar la integración de escritorio.
6. Leer las dos investigaciones Markdown.
7. Identificar qué existe realmente y qué solo está propuesto.
8. Revisar dependencias y licencias.
9. Evaluar la arquitectura y los riesgos.
10. Preparar un diagnóstico técnico con fortalezas, debilidades, deuda técnica y propuestas.

No comenzar a modificar el proyecto original durante esta etapa.

No asumir que una investigación equivale a una implementación.

No inventar resultados de pruebas.

Después de la revisión, presentar una arquitectura propuesta para JARVIS-NEXT y un roadmap por fases, con criterios verificables de finalización.

Esperar autorización para comenzar la implementación.

## 16. Criterio de éxito

JARVIS debe crecer como un sistema real, seguro, útil y mantenible.

La prioridad no es acumular funciones rápidamente. Es construir una base sólida que permita añadir capacidades sin comprometer la seguridad, la privacidad ni la estabilidad.

Cada fase debe entregar:
- Código funcional.
- Pruebas.
- Documentación.
- Evaluación de seguridad.
- Evidencia verificable.
- Limitaciones conocidas.

Este documento es el contexto inicial del proyecto. Debe actualizarse cuando se tomen decisiones nuevas o cambie el estado real de la implementación.
