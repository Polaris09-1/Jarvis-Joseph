# Investigación técnica de Astryx (Meta) para JARVIS

**Fecha de consulta:** 11 de noviembre de 2026
**Alcance:** solo investigación y documentación. No se modificó el repositorio de JARVIS, no se instalaron dependencias, no se ejecutaron scripts de instalación ni la CLI de Astryx, y no se copió nada al proyecto. El repositorio público se clonó en un directorio temporal **solo para lectura**.
**Revisión examinada:** `meta/astryx`, rama `main`, commit `7238fed144bd331580a937791ca0febb4c96efcd` (10-nov-2026 23:52 PST). En `main` los paquetes declaran `0.7.14`; la última versión **estable publicada en npm** es `0.7.13` (canary `0.7.14-canary.gd9d7b10`).

## Convenciones

Mismas etiquetas que `INVESTIGACION_ECOSISTEMA_JARVIS.md`, más una:

| Etiqueta | Significado |
|---|---|
| **[H]** | Hecho verificado en código fuente, documentación oficial del repositorio o metadatos de npm/PyPI en la fecha de consulta. |
| **[O]** | Opinión técnica razonada, no medida. |
| **[R]** | Recomendación para JARVIS. |
| **[E]** | Estimación sin medición propia ni benchmark verificable. Orden de magnitud, no dato. |
| **[NC]** | No confirmado: no se encontró evidencia verificable o no se pudo comprobar. |

**Limitación importante de método.** [H] Como la tarea prohíbe instalar dependencias y ejecutar scripts, **la CLI no se ejecutó**. Todos los comandos citados provienen del código fuente (`packages/cli/clients/cli/commands/*.mjs` y sus `*.doc.mjs`) y del README de la CLI, cuya tabla de comandos está **generada automáticamente** desde `astryx manifest` (marcador `BEGIN GENERATED: commands`). Eso da alta confianza en que existen, pero no prueba su comportamiento en Arch.

**Sitio oficial.** [H] La herramienta de descarga no permitió abrir `https://astryx.atmeta.com/` directamente. Su contenido se verificó en el código del propio sitio, que vive en el repositorio (`apps/docsite`), incluidos el servidor MCP y las entradas del blog.

Enlaces permanentes al commit examinado:
`AX = https://github.com/meta/astryx/blob/7238fed144bd331580a937791ca0febb4c96efcd`

---

## 1. Resumen ejecutivo

1. **Astryx es un sistema de diseño React, no un agente de IA.** [H] Es una biblioteca de componentes de interfaz (más de 150 según el README), temas, plantillas de páginas y una CLI, construida sobre **React 19+** y **StyleX**. "Agent-friendly" significa que está pensado para que **agentes de programación** (Claude Code, Cursor, Codex…) escriban interfaces con él: documentación consultable por CLI en JSON, un manifiesto de capacidades y un servidor MCP **de documentación**. No ejecuta herramientas, no razona, no tiene backend. No aporta nada al núcleo de JARVIS (voz, memoria, herramientas, autorización).

2. **Lo único que podría aportar es la interfaz gráfica**, y ahí tiene una ventaja concreta: [H] trae una familia completa de componentes de chat de IA (`ChatLayout`, `ChatMessageList`, `ChatComposer`, `ChatToolCalls`, `ChatSystemMessage`…), un renderizador de Markdown propio con **modo streaming** y sin ejecución de HTML crudo, y 58 plantillas de página (entre ellas `ai-chat`, `settings`, `incident-console`, `kanban-board`, `file-explorer`, `table-*`). Ninguna de las alternativas evaluadas trae ese conjunto de chat de serie [O].

3. **Pero introduce costos y riesgos reales:**
   - [H] Está **en beta** (versión `0.x`) y cambia a un ritmo extremo: ~2 800 commits en los últimos 30 días y 3 369 versiones publicadas de la CLI en npm (casi todas canary). [O] Para un proyecto que mantiene una sola persona, eso significa cambios frecuentes que absorber.
   - [H] `@astryxdesign/core` y `@astryxdesign/cli` ejecutan **scripts `postinstall`** (inofensivos según el código revisado: solo imprimen un aviso).
   - [H] La CLI **instalada globalmente** lanza un proceso en segundo plano que consulta el registro de npm una vez al día y **escribe por defecto** `~/.agents/skills/astryx/SKILL.md` con un enlace simbólico en `~/.claude/skills/astryx` y en las carpetas de otros agentes que existan. Es decir, modifica la configuración de los agentes de programación de toda la máquina.
   - [H] Los archivos `fonts.css` de los siete temas importan fuentes desde `fonts.googleapis.com` (red y fuga de IP hacia Google si se usan tal cual).
   - [H] El botón de dictado de chat usa la API `SpeechRecognition` del navegador. [O] En navegadores basados en Chromium esa API suele depender de servicios remotos; para JARVIS, que tiene ASR local, hay que **desactivarla**.
   - [H] El servidor MCP oficial es **remoto** (`https://astryx.atmeta.com/mcp`) y solo sirve documentación (`search`, `get`).

4. **Compatibilidad técnica: viable, con matices.** [H] React 19 (actual: 19.3.1), Node `>=22.13.0` para la CLI. [O] El frontend compilado es estático: **Node.js solo se necesita para compilar**, no en tiempo de ejecución, y Python 3.14 no interviene en el frontend. El núcleo en Python puede servir el bundle y exponer una API local. [NC] Quickshell (QML) no está pensado para alojar páginas web; la GUI de Astryx iría en una ventana aparte (navegador en modo app o Tauri), gestionada por niri.

5. **Decisión: INVESTIGAR MÁS (prototipo acotado), no adoptar ahora.** [R]
   - La GUI no es prioridad: el informe del ecosistema ya fija que primero va la **Fase 0** (ciclo de herramientas con autorización central) y la **Fase 3** (trabajadores e IPC). Sin una API de eventos estable en el núcleo, no hay qué mostrar.
   - Cuando llegue la fase de GUI, hacer un **prototipo comparativo** de tres pantallas (chat con streaming, panel de aprobaciones, tabla de memoria) con **Astryx frente a shadcn/ui + Radix**. Astryx gana en componentes de IA listos; shadcn/ui gana en estabilidad, propiedad del código y facilidad para una identidad visual propia.
   - Los **indicadores siempre visibles** (micrófono, cámara, estado de voz, confirmaciones críticas) deben vivir en **Quickshell**, no en la GUI web. La ventana web renderiza salidas del modelo (contenido no confiable) y debe ser una superficie de **menor confianza** que Quickshell.

| Pregunta | Respuesta corta |
|---|---|
| ¿Merece incorporarse? | Todavía no. Es candidato serio para la futura ventana de JARVIS, pendiente de prototipo. |
| ¿Qué aprovecharíamos? | Componentes de chat, Markdown con streaming, tablas, diálogos, toasts, plantillas como referencia, sistema de temas por variables CSS. |
| ¿Qué no necesitamos? | CLI global, MCP remoto, dictado del navegador, Google Fonts, `swizzle`/codemods salvo necesidad, integración con shadcn, charts canary. |
| ¿Mejor que las alternativas? | En componentes de IA, sí [O]. En madurez y estabilidad de API, no (MUI, Mantine, Ant Design, Radix llevan años). |
| ¿Costo técnico? | Cadena Node/pnpm para compilar, React 19, actualizaciones frecuentes, endurecer instalación (sin scripts, sin CLI global), una API local nueva en el núcleo. |
| ¿Siguiente paso? | Ninguno sobre Astryx hasta cerrar Fase 0 y diseñar la API de eventos del núcleo. Luego, prototipo G1 (sección 13). |

---

## 2. Qué es Astryx

| Dato | Valor | Fuente |
|---|---|---|
| Definición | Sistema de diseño open source, "totalmente personalizable y construido para cómo construimos ahora: por personas y los agentes que trabajan con ellas" | [H] `AX/README.md` |
| Origen | Sistema de diseño interno de Meta durante 8 años; según el README, usado en más de 13 000 apps internas | [H] `AX/README.md` (afirmación de Meta, no verificable externamente) |
| Lanzamiento público | Blog "Introducing Astryx by Meta", 18-jun-2026; primera publicación de `@astryxdesign/core` en npm: 24-jun-2026 | [H] `apps/docsite/src/content/blog/posts/introducing-astryx.md`; `npm view` |
| Estado | "Currently in Beta" | [H] `AX/README.md` |
| Licencia | MIT, © 2026 Meta Platforms, Inc. | [H] `AX/LICENSE` |
| Nombre interno | XDS (el CHANGELOG de core se titula `@xds/core`; la descripción de la herramienta MCP dice "Astryx (XDS)") | [H] `packages/core/CHANGELOG.md`, `apps/docsite/src/app/mcp/route.ts` |
| Repositorio | `github.com/meta/astryx` (el README enlaza ahí). Artículos de terceros (InfoQ, sep-2026) enlazan `github.com/facebook/astryx` | [H] / [NC] posible traslado de organización |

### 2.1 Problema que intenta resolver

[H] Según el README y el blog: dar a equipos un sistema de componentes coherente, accesible y tematizable **sin obligarles** a adoptar StyleX ni un plugin de compilación, y que **un agente de programación y una persona usen la misma referencia** (API, documentación y CLI diseñadas juntas). Principios declarados: "guía sobre imposición", "convenciones fuertes y documentadas", "un sistema para humanos e IA", "ganado por medición".

### 2.2 Interfaz frente a agente: aclaración obligatoria

| Capacidad | ¿La tiene Astryx? | Comentario |
|---|---|---|
| Mostrar un chat, burbujas, llamadas a herramientas | **Sí** (componentes de UI) | [H] `packages/core/src/Chat/` |
| Ejecutar herramientas, llamar a un LLM, gestionar memoria | **No** | [H] No existe backend ni runtime de agente en los paquetes publicados. La plantilla `ai-chat` usa datos simulados en el propio componente. |
| Ayudar a un agente de programación a escribir código de UI | **Sí** | CLI con salida JSON, manifiesto, `AGENTS.md`, skill para Claude Code, servidor MCP de documentación. |
| Dictado por voz | **Parcial**: un *hook* de React sobre la API `SpeechRecognition` del navegador | [H] `packages/core/src/Chat/useSpeechRecognition.ts` |

### 2.3 Disponible frente a beta/experimental

| Elemento | Estado | Fuente |
|---|---|---|
| `@astryxdesign/core`, `cli`, `build`, `richtext`, 7 temas | Publicados, `0.7.13` en npm | [H] `npm view` |
| `@astryxdesign/charts` | Solo canary (`latest` es `0.0.0-bootstrap.0`) | [H] `npm view`; README |
| `@astryxdesign/vega` | Solo canary según README | [H] README; [NC] no consultado en npm |
| `@astryxdesign/lab` | No publicado (uso interno: Storybook, sandbox) | [H] README |
| `@astryxdesign/native` | `private: true`, `0.1.0` | [H] `packages/native/package.json` |
| `astryx experimental …` (iconos, `render`, edición de temas) | Experimental, "puede cambiar en un parche" | [H] tabla de comandos de la CLI |

[H] **Contradicción menor:** en `main`, `packages/charts/package.json` y `packages/vega/package.json` tienen `private: true`, pero el README dice que se publican bajo `@canary`, y npm sí muestra canaries de `charts`. [NC] Probablemente el flag se ajusta en el proceso de publicación.

---

## 3. Arquitectura y tecnologías

### 3.1 Pila

| Capa | Tecnología | Fuente |
|---|---|---|
| Componentes | React 19 (peer `react`/`react-dom >=19.0.0`), TypeScript | [H] `packages/core/package.json` |
| Estilos (autoría) | StyleX (`@stylexjs/stylex ^0.19.0`, peer) | [H] idem |
| Estilos (consumo) | CSS precompilado + variables CSS; sobrescritura con `className` (Tailwind, CSS Modules o CSS plano) | [H] README, `packages/core/README.md` |
| i18n | `intl-messageformat` (única dependencia directa de core) | [H] `npm view` / package.json |
| Iconos de temas | `lucide-react` (ISC) | [H] `packages/themes/*/package.json` |
| Texto enriquecido | Lexical `^0.52` (peer de `richtext`) | [H] `packages/richtext/package.json` |
| CLI | Node `>=22.13.0`; `commander`, `zod`, Babel, `jscodeshift`, `recast`, `postcss`, `jiti`, `linkedom` | [H] `packages/cli/package.json` |
| Monorepo | pnpm 11, Node 24.22.1 (`.nvmrc`), Vitest, Playwright (Chromium y WebKit), ESLint | [H] raíz del repo |
| Docsite | Next.js, con ruta `/mcp` mediante `mcp-handler` (Apache-2.0) | [H] `apps/docsite/src/app/mcp/route.ts` |

### 3.2 Relación entre React, StyleX y Astryx

[H] Los componentes **se escriben** con StyleX (archivos `*.stylex.ts`, `componentStyles.ts`), pero se **publican compilados**: el consumidor importa tres hojas de estilo (reset, `astryx.css` y el CSS del tema) y envuelve la app en un proveedor de tema. El README insiste en que **no hace falta** plugin de Babel, PostCSS ni configuración de StyleX. `@stylexjs/stylex` sigue siendo dependencia *peer* del runtime. El paquete `@astryxdesign/build` existe solo para quien quiera compilar desde el código fuente con StyleX.

[O] Para JARVIS esto es positivo: se puede usar con Vite simple y CSS propio, sin adoptar StyleX.

### 3.3 Cómo funciona internamente (temas)

[H] Según `docs/architecture/theme-application.md`:
- `Theme` recibe un `DefinedTheme`, un modo de color y los hijos; registra el tema por nombre.
- Si el tema **no** se compiló antes, pide CSS al compilador web y lo inserta en el documento; si está precompilado, asume que la hoja ya se cargó.
- El proveedor raíz escribe el nombre del tema y el modo claro/oscuro en `<html>`; los proveedores anidados no.
- Un tema es un conjunto de sobrescrituras de **propiedades CSS personalizadas**, por eso se puede cambiar el aspecto sin envolver ni bifurcar componentes.

[H] Cada componente declara en su `*.doc.mjs` sus **objetivos de tematización** (clases `astryx-*`, propiedades visuales, variables `--_…`). Ejemplo real (resumido) de `packages/core/src/Chat/Chat.doc.mjs`:

```js
theming: {
  targets: [
    {className: 'astryx-chat-layout', visualProps: ['density']},
    {className: 'astryx-chat-message-bubble', visualProps: ['sender', 'variant', 'density']},
    {className: 'astryx-chat-tool-calls'},
  ],
}
```

### 3.4 Qué significa "agent-friendly" en la práctica

[H] Verificado en código:
1. **La documentación es código**: cada componente tiene un `*.doc.mjs` tipado (`ComponentDoc`) con descripción, anatomía, guías, props, ejemplos, palabras clave y temas. De ahí se generan el sitio, la CLI y el MCP.
2. **CLI con salida JSON tipada** (`--json` con sobre `{ apiVersion, type, data, meta? }` y códigos de error estables como `ERR_PROJECT_REQUIRED`, `ERR_CODEMOD_FAILED`).
3. **Manifiesto de capacidades**: `astryx manifest --json` describe cada comando, opción y tipo de respuesta.
4. **Niveles de detalle y formato denso** (`--detail brief|compact|full`, `--dense`) para ahorrar tokens.
5. **Archivos de instrucciones para agentes**: `astryx init` escribe un bloque gestionado en `AGENTS.md` (y copias en `CLAUDE.md`, `GEMINI.md`, `.cursorrules`… según exista).
6. **Skill/plugin para Claude Code** en `plugins/astryx/skills/astryx/SKILL.md` y `.claude-plugin/marketplace.json`.
7. **Servidor MCP** en el docsite.
8. **"Vibe tests"** (`internal/vibe-tests`): evaluaciones de cómo los agentes construyen UIs con Astryx frente a otras bibliotecas.

---

## 4. Análisis del repositorio

### 4.1 Estructura

| Ruta | Contenido | Fuente |
|---|---|---|
| `packages/core` | Componentes, sistema de temas, hooks, utilidades. 123 directorios en `src/` (incluye utilidades como `hooks`, `i18n`, `theme`, `virtualization`); muchos directorios agrupan varios componentes (p. ej. `Chat` exporta 14) | [H] |
| `packages/cli` | CLI, API programática (`./api`, `./host`, `./authoring`), docs propias (`assets/docs`), plantillas (`assets/templates`), codemods (`assets/codemods`) | [H] |
| `packages/themes/*` | `neutral`, `butter`, `chocolate`, `matcha`, `stone`, `gothic`, `y2k` (+ `theme-probe` privado) | [H] |
| `packages/build` | Plugins para compilar desde fuente con StyleX (Vite/unplugin, Babel, lightningcss) | [H] |
| `packages/richtext` | Editor de texto enriquecido sobre Lexical | [H] |
| `packages/charts`, `packages/vega` | Gráficos (d3 / Vega-Lite), solo canary | [H] |
| `packages/lab`, `packages/native` | Experimental / no publicado | [H] |
| `apps/` | `docsite` (Next.js, incluye MCP), `storybook`, `sandbox`, ejemplos Next.js y Vite (con y sin Tailwind/StyleX), `template-viewer` | [H] |
| `internal/` | `a11y-spec`, `eslint-plugin-astryx`, `interaction-harness`, `shadcn-registry`, `test-utils`, `vibe-tests` | [H] |
| `docs/` | Conocimiento para mantenedores: `architecture/` (contratos e invariantes), `specs/` (decisiones `AST-xxx`), `design/`, `themes/`, esquemas | [H] `docs/README.md` |
| `AGENTS.md`, `CLAUDE.md` | Instrucciones para agentes que contribuyen al repo (`CLAUDE.md` solo remite a `AGENTS.md`) | [H] |

### 4.2 Componentes relevantes para JARVIS (verificados en `packages/core/src`)

| Familia | Componentes | Notas verificadas |
|---|---|---|
| Chat | `ChatLayout`, `ChatMessageList`, `ChatMessage`, `ChatMessageBubble`, `ChatMessageMetadata`, `ChatSystemMessage`, `ChatComposer` (+ `Input`, `Drawer`, `TokenElement`), `ChatSendButton`, `ChatToolCalls`, `ChatTokenizedText`, `ChatLayoutScrollButton`; hooks `useChatStreamScroll`, `useChatNewMessages`, `useChatComposerTokens`, `useChatPasteAsToken`, `useSpeechRecognition` | [H] `Chat/index.ts`. `ChatToolCalls` acepta estados `pending`, `running`, `complete`, `error`; **no** tiene estado de aprobación. |
| Contenido | `Markdown` (parser propio, streaming incremental, URL saneadas, sin HTML crudo), `CodeBlock`, `Code`, `Citation`, `Blockquote` | [H] `Markdown/url.ts`, `Markdown.doc.mjs`, CHANGELOG 0.7.13 |
| Datos | `Table` (con virtualización de filas), `TreeList`, `List`, `MetadataList`, `Pagination`, `PowerSearch`, `Tokenizer` | [H] |
| Superposiciones | `Dialog`, `AlertDialog`, `Drawer`, `BottomSheet`, `Popover`, `HoverCard`, `Tooltip`, `Toast`, `CommandPalette` | [H] |
| Estado | `Badge`, `StatusDot`, `Indicator`, `ProgressBar`, `Spinner`, `Skeleton`, `Timer`, `Timestamp`, `EmptyState`, `Banner` | [H] |
| Formularios | `TextInput`, `TextArea`, `Switch`, `Selector`, `MultiSelector`, `Typeahead`, `DateInput`, `FileInput`, `Slider`, `Stepper`, `FormLayout`, `Field` | [H] |
| Estructura | `AppShell`, `SideNav`, `TopNav`, `TabList`, `Resizable`, `Layout`, `Stack`/`HStack`/`VStack`, `Grid`, `Card`, `Section` | [H] |

### 4.3 Sistema de configuración

[H] La CLI lee un archivo `astryx.config.*` del proyecto y manifiestos `astryx.integration.*` de paquetes de integración (cargados con `jiti`, es decir, **código JS/TS ejecutado** al cargar la configuración). Configuración por usuario en `astryx/settings.json` dentro de la carpeta de configuración del usuario, y estado en `astryx/state.json` (`foundation/env/user-settings.mjs`, `foundation/release/global-state.mjs`).

### 4.4 Documentación

[H] Tres capas: `*.doc.mjs` por componente (fuente única), `packages/cli/assets/docs/*.doc.mjs` (guías: tokens, temas, migración, soporte de navegadores, trabajo con IA), y el docsite que genera registros (`generated/componentRegistry`, `docsRegistry`, `templateRegistry`) consumidos también por el MCP. Las guías tienen traducción al chino simplificado (`--zh`); [H] **no hay español**.

### 4.5 Plantillas

[H] `packages/cli/assets/templates/` contiene `pages/` (58 plantillas), `blocks/` y `themes/`. Relevantes para JARVIS: `ai-chat`, `ai-chat-landing`, `messaging-shell`, `settings`, `settings-dialog`, `settings-sidebar`, `incident-console`, `kanban-board`, `file-explorer`, `ide`, `table-inbox`, `table-filter`, `dashboard-*`, `work-item-detail`. Las plantillas son **código de página** que importa componentes de `@astryxdesign/core`; la de `ai-chat` no hace llamadas de red ni asume backend.

### 4.6 Integración con herramientas de desarrollo

- [H] Registro compatible con **shadcn** (`internal/shadcn-registry`, blog "Meet people where they already build", 2-sep-2026): `npx shadcn add <origen>/templates/dashboard.json` copia la composición pero instala el paquete real `@astryxdesign/core`.
- [H] Ejemplos para Next.js y Vite, con y sin Tailwind.
- [H] Plugin de ESLint propio (`internal/eslint-plugin-astryx`, interno).

---

## 5. CLI y herramientas para agentes

### 5.1 Instalación y requisitos

[H] Paquete `@astryxdesign/cli` `0.7.13`, `engines.node >=22.13.0`, binarios `astryx` y `cli`. Tres formas documentadas:

```bash
npx @astryxdesign/cli --help              # uso puntual
npm install -D @astryxdesign/cli          # dependencia del proyecto
npm i -g @astryxdesign/cli                # global ("recomendado: ambos")
```

[H] El README advierte: **no ejecutar `npx astryx` sin el scope**, porque `astryx` sin scope es **otro paquete de npm, ajeno al proyecto**. [O] Es un vector clásico de *typosquatting*: un agente que "adivine" el comando podría ejecutar código de un tercero.

### 5.2 Comandos existentes (fuente: tabla generada en `packages/cli/README.md` y `clients/cli/commands/*.mjs`)

| Comando | Qué hace | Fuera de un proyecto |
|---|---|---|
| `search <texto>` | Búsqueda difusa en componentes, hooks, docs, plantillas y temas; opciones `--type`, `--limit`, `--verbose`, `--json` | igual |
| `component [Nombre]` | Lista componentes o imprime su documentación | igual |
| `hook [nombre]` | Lista o documenta **hooks de React** (no son *hooks* de eventos) | igual |
| `docs [tema]` | Documentación de referencia en árbol (`docs cli/commands`, `docs tokens`, `docs migration`…) | igual |
| `template` | Lista, muestra o genera plantillas (`--list`, `--cdn`) | igual |
| `build [consulta]` | Devuelve la plantilla de partida para una página, o el "playbook" del flujo | igual |
| `theme` | Añadir, cambiar, compilar y crear temas | por subcomando |
| `init` | Inicializa el sistema en el proyecto y escribe instrucciones para agentes; `--user` escribe el texto a nivel de equipo; `--remove-agents`; `--agent <claude\|cursor\|codex\|hermes\|muse\|all>`; `--agent-docs-path` | propio |
| `swizzle` | Copia el código fuente de un componente al proyecto para modificarlo | rechaza |
| `upgrade` | Codemods tras actualizar Astryx; refresca componentes copiados vía shadcn | propio |
| `doctor` | Diagnóstico del proyecto y de paquetes de integración | propio |
| `discover` | Explora integraciones instaladas y disponibles | igual |
| `integration` | Crear y verificar paquetes de integración | por subcomando |
| `gap-report` | Reporta un componente o función faltante al paquete responsable | igual |
| `blog` | Lee el blog desde el feed publicado (red) | igual |
| `manifest --json` | Describe todos los comandos, opciones y tipos | — |
| `experimental` | `icon`, `render` (renderizar páginas), edición comprobada de temas | por subcomando |

Opciones globales [H]: `--json`, `--detail <brief|compact|full>`, `--zh`, `--dense`, `--lang <en|zh|dense>`.

### 5.3 Respuestas a las comprobaciones pedidas

| Comprobación | Resultado |
|---|---|
| Consultar documentación | **Existe** [H]: `docs`, `component`, `hook`, `search`, `--json`. |
| Explorar componentes | **Existe** [H]: `component --list`, `search --type component`. |
| Generar componentes | **No como generador** [H]. Lo más cercano: `template` (código de página) y `swizzle` (copiar fuente). No hay un generador de componentes nuevos a partir de una descripción. |
| Crear/modificar temas | **Existe** [H]: `theme` (añadir, cambiar, compilar, crear); edición comprobada en `experimental`. |
| Scaffolding | **Existe** [H]: `init`, `template`, `build`. |
| Codemods | **Existe** [H]: `upgrade` con códigos `ERR_UNKNOWN_CODEMOD`, `ERR_CODEMOD_FAILED` (con recibo de archivos modificados), `ERR_CODEMOD_PROTECTED`. |
| Integración con agentes de programación | **Existe** [H]: `AGENTS.md`/`CLAUDE.md` gestionados, skill global, plugin de Claude Code, JSON tipado, manifiesto. |
| Usar la documentación desde Claude | **Existe** [H] por tres vías: CLI, skill de Claude Code, MCP remoto. |
| MCP | **Existe, comprobado en código** [H]: `apps/docsite/src/app/mcp/route.ts`, transporte *Streamable HTTP*, dos herramientas: `search(query, limit?)` y `get(name)`. Configuración documentada: `claude mcp add --transport http astryx https://astryx.atmeta.com/mcp`. **Solo lectura de documentación**; no genera ni modifica código. **No forma parte de la CLI**: es una ruta del docsite (Next.js). [NC] Autoalojarlo requeriría ejecutar el docsite localmente; no se probó. |
| API programática | **Existe** [H]: `@astryxdesign/cli/api`, `/host`, `/json`, `/authoring`, `/config`. |

### 5.4 Qué haría falta desarrollar por nuestra cuenta

[O] Nada de lo anterior conecta **JARVIS** (el asistente) con Astryx. Si se quisiera que el propio JARVIS generara pantallas, habría que construirlo; **no se recomienda**: daría a un modelo de 4B la capacidad de escribir y servir código JS, lo que contradice el principio "el modelo propone, el núcleo dispone".

[R] Uso razonable: que **el desarrollador** (Joseph, con Claude Code u otro agente) use la CLI o el MCP **durante el desarrollo** de la GUI. El MCP remoto es la vía de menor impacto: no instala nada ni escribe en `~/.claude`.

---

## 6. Componentes e interfaz para JARVIS

### 6.1 Viabilidad de "núcleo Python + frontend Astryx"

[H] Astryx no proporciona backend. [O] Es plenamente viable mantener el núcleo en Python: el frontend compilado es un conjunto de archivos estáticos (HTML/JS/CSS) que el núcleo puede servir o que una envoltura de escritorio puede cargar.

### 6.2 Mapeo pantalla por pantalla

| Pantalla de JARVIS | Componentes de Astryx | Uso | Trabajo propio necesario |
|---|---|---|---|
| Conversación principal | `ChatLayout`, `ChatMessageList`, `ChatMessage`, `ChatComposer`, `Markdown isStreaming`, `useChatStreamScroll`, `ChatSystemMessage` | **Directo** | Conectar al flujo de eventos; desactivar dictado del navegador; renderizador de imágenes propio en Markdown. |
| Llamadas a herramientas | `ChatToolCalls` | **Modificar/componer** | Añadir estado "esperando aprobación" y enlace al panel de permisos. |
| Panel de aprobaciones y permisos | `AlertDialog`, `Dialog`, `Table`, `Switch`, `Badge`, `Banner` | **Componer** | Diseño completo del flujo (ver 12.4). |
| Memoria | `Table` (virtualizada), `PowerSearch`, `Tokenizer`, `Drawer`, `MetadataList`, `Timestamp` | **Componer** | Vistas de procedencia (`owner/agent/untrusted`) y consentimiento. |
| Personas y objetos | `Table`, `Card`, `Avatar`, `Dialog`, `FormLayout`, `TreeList` | **Componer** | Flujo de consentimiento y propuestas pendientes. |
| Voz y hablante | `StatusDot`, `Indicator`, `Badge`, `ProgressBar` | **Componer** | El **indicador real** debe estar en Quickshell (ver 12.3). |
| Cámara y detecciones | Ninguno específico | **Propio** | `<canvas>` o `<img>` con cuadros superpuestos; flujo de vídeo desde el núcleo. |
| OCR / análisis de pantalla | `CodeBlock`, `Markdown`, `Resizable`, `Lightbox` | **Componer** | Texto marcado como no confiable. |
| Automatizaciones | `Table`, `Switch`, `Stepper`, plantillas `kanban-board`, `table-filter` | **Componer** | — |
| Configuración | Plantillas `settings`, `settings-sidebar`, `settings-dialog` | **Adaptar plantilla** | — |
| Notificaciones y estado | `Toast`, `Banner` | **Directo** dentro de la ventana | Notificaciones del sistema: Quickshell o `notify-send`. |
| Subagentes y tareas | Plantilla `incident-console`, `Table`, `ProgressBar`, `Timer` | **Adaptar plantilla** | — |
| Paleta de comandos | `CommandPalette` | **Directo** | Solo acciones con nombre, pasando por el Authorizer. |

### 6.3 Comunicación frontend ↔ backend

| Mecanismo | Pros | Contras | Recomendación |
|---|---|---|---|
| **REST** (HTTP/JSON) | Simple, fácil de probar, esquemas Pydantic → OpenAPI | Sin *push* | Para consultas y órdenes puntuales. |
| **WebSocket** | Bidireccional, ideal para streaming de tokens, estado de voz, eventos | Más estado; requiere autenticación propia | Para el **bus de eventos** de la UI. |
| **SSE** (Server-Sent Events) | Unidireccional, sencillo sobre HTTP | Sin canal de subida | Alternativa al WebSocket si las órdenes van por REST. |
| **Socket Unix** | Sin puerto de red; permisos de archivo | **Un navegador no puede conectarse a un socket Unix** | Solo vía envoltura nativa (Tauri: el lado Rust puede hablar con el socket). |
| **IPC de Tauri** | Sin puerto abierto; *allowlist* de comandos en Rust | Añade Rust y WebKitGTK | Opción para fase posterior. |

[H] Las piezas Python necesarias publican wheels válidos para 3.14 (PyPI, 11-nov-2026): `fastapi` 0.162.4 (MIT, puro), `starlette` 1.10.0 (BSD-3, puro), `uvicorn` 0.54.0 (BSD-3, puro), `websockets` 17.4 (`cp314`), `pydantic-core` 2.50.4 (`cp314`), `httptools` 0.9.0 (`cp314`), `uvloop` 0.23.0 (`cp314`). [NC] No se probó su ejecución en 3.14.9.

[R] **Empezar con HTTP + WebSocket en `127.0.0.1`** (nunca `0.0.0.0`), protegido como se describe en 8.3, y valorar Tauri + socket Unix cuando la GUI madure.

---

## 7. Compatibilidad

| Aspecto | Evaluación |
|---|---|
| React 19 | [H] Requisito (peer `>=19.0.0`; `vega` pide `>=19.2.0`). React actual: 19.3.1. Sin conflicto para un proyecto nuevo. |
| Node.js | [H] CLI: `>=22.13.0`. Repositorio: Node 24.22.1, pnpm 11. [O] Arch empaqueta Node actual; **solo se necesita para compilar** la GUI. |
| Python 3.14 | [O] Irrelevante para el frontend. El backend de la GUI usa bibliotecas con soporte 3.14 (6.3). |
| Linux / Arch | [O] Sin dependencias nativas en core (JS/CSS puro). La CLI usa Babel/jscodeshift (JS puro). [NC] No probado en Arch. |
| Navegadores | [H] Política "Baseline": nivel 1 = Baseline del año actual, nivel 2 = Baseline − 2 años (`packages/cli/assets/docs/browser-support.doc.mjs`). Pruebas E2E en Chromium y WebKit (`playwright.config.ts`). [NC] WebKitGTK (Tauri en Linux) no es idéntico al WebKit de Playwright. |
| niri | [O] Sin conflicto: la GUI es una ventana más. Reglas de ventana de niri (por `app_id`) para ubicarla. |
| Quickshell | [NC] Quickshell es QML/Qt; no se verificó soporte para incrustar contenido web. [R] No intentarlo: ventana separada y Quickshell para indicadores. |
| Funcionamiento local | [O] Sí, si se compila el bundle y se **auto-alojan las fuentes**. [H] Los `fonts.css` de los temas importan Google Fonts; el CDN es opcional (README). |
| Internet | Necesario solo para instalar paquetes (npm). En ejecución: ninguno, con las mitigaciones de la sección 8. |
| Accesibilidad | [H] Especificación interna (`internal/a11y-spec`), pruebas de accesibilidad con Playwright, regiones *live* para anuncios, RTL auditado (`docs/architecture/rtl-audit-evidence.md`). [O] Es uno de sus puntos fuertes. [NC] Accesibilidad de WebKitGTK con Orca en niri no verificada. |
| Rendimiento | [H] Hay pruebas de rendimiento (`playwright.perf.config.ts`, `Markdown.fr23.perf.test.ts`) y virtualización de tablas. [NC] No se encontraron cifras publicadas aplicables a este equipo. |
| Tamaño | [H] Tamaño **desempaquetado** en npm: core ≈ 30,6 MB, CLI ≈ 14,1 MB, tema neutral ≈ 0,23 MB. Esto **no** es el tamaño del bundle final (se importa por componente: `@astryxdesign/core/Button`). [NC] Tamaño del bundle real no medido. |

### 7.1 Consumo de recursos

[NC] No se encontraron mediciones de RAM/CPU publicadas por el proyecto.
[E] Estimaciones de orden de magnitud para **la ventana**, no para Astryx en sí (cualquier biblioteca React tendría un costo similar):
- Ventana de Chromium en modo app: **≈150–400 MB** de RAM.
- Ventana Tauri (WebKitGTK): **≈80–250 MB**.
- Backend FastAPI/uvicorn dentro o junto al núcleo: **decenas de MB**.
- CPU en reposo: cercana a cero; durante streaming de Markdown, picos breves por re-render.

[O] Con 16 GB de RAM es asumible, pero compite con Ollama, ASR y visión. [R] La GUI debe ser **opcional** y poder cerrarse sin afectar al núcleo; medir con la ventana abierta durante una conversación con streaming como criterio de la fase G1.

### 7.2 Complejidad de mantenimiento

[H] ~2 800 commits en los últimos 30 días, 56 autores distintos en 90 días, 3 369 versiones de la CLI en npm (mayoría canary), varias versiones `0.7.x` en un mes. [O] Muy activo y con buena documentación de cambios, pero la API puede moverse entre versiones `0.x`. Mitigación: fijar versiones exactas, actualizar por lotes y revisar el CHANGELOG.

---

## 8. Auditoría de seguridad

### 8.1 Scripts de instalación

| Paquete | Script | Qué hace (código revisado) | Riesgo |
|---|---|---|---|
| `@astryxdesign/core` | `postinstall: node scripts/postinstall.mjs` | [H] Comprueba si el proyecto ya ejecutó `init` e **imprime una línea** sugiriéndolo. Solo módulos nativos de Node; nunca falla la instalación. | Bajo en esta versión. [O] Pero es código arbitrario en cada instalación y puede cambiar en cualquier versión. |
| `@astryxdesign/cli` | `postinstall: node scripts/postinstall.mjs` | [H] Igual que el anterior; usa `INIT_CWD` y `npm_command`. | Bajo. |

[R] Instalar con scripts desactivados (`npm ci --ignore-scripts` o la aprobación explícita de scripts de pnpm) y versiones fijadas en el *lockfile*. Los scripts revisados no son necesarios para que los componentes funcionen.

### 8.2 CLI: ejecución de comandos, red y sistema de archivos

| Hallazgo | Detalle | Fuente |
|---|---|---|
| Procesos hijos | [H] `spawn`/`execFile` en: comprobación de versión en segundo plano, *handoff* a la versión del proyecto, `theme` (modo vigilancia), `render`, `upgrade`, validación de integraciones, `gap-report`. | `foundation/release/*.mjs`, `api/upgrade/_adapter.mjs`, `foundation/render/render-page.mjs` |
| Comprobación de versión | [H] Instalación global: como máximo una vez al día (nunca el primer día) lanza un proceso **desacoplado** que consulta la etiqueta `latest` del registro. **Nunca instala** nada. Se desactiva con `CI` o `NO_UPDATE_NOTIFIER`. | `foundation/release/global-state.mjs` |
| Escritura en `$HOME` | [H] La copia global escribe por defecto `~/.agents/skills/astryx/SKILL.md` y crea un **enlace simbólico** en `~/.claude/skills/astryx` (siempre) y en carpetas de otros agentes si existen (`.kiro`, `.codeium/windsurf`, `.letta`, `.config/agents`, `.continue`…). Respeta archivos editados o sin marcadores. Se desactiva con `astryx init --user --remove-agents` (guarda `install: false`). | `foundation/agent-docs/computer-agent-text.mjs`, `foundation/env/user-settings.mjs`, `foundation/release/agent-text-worker.mjs` |
| Escritura en el proyecto | [H] `init` escribe un bloque gestionado en `AGENTS.md` y lo replica en el `CLAUDE.md` existente, crea `GEMINI.md` con `@./AGENTS.md` si falta, y actualiza `.cursorrules`/`HERMES.md` si existen. Según el código, el modo de proyecto **no escribe** en la carpeta personal. | `foundation/agent-docs/agent-docs.mjs` |
| `gap-report` | [H] Sin manejadores configurados, el respaldo crea un **issue en GitHub** con `gh issue create` (usa las credenciales de `gh` del usuario). Los manejadores "públicos" requieren `confirmPublic`. Cada manejador corre en un *worker* con 30 s de límite. | `api/gap-report/gap-report.mjs` |
| Configuración ejecutable | [H] `astryx.config.*` e `astryx.integration.*` se cargan con `jiti` → ejecutan código JS/TS. | `packages/cli/package.json`, README "Configuration/Integrations" |
| Red | [H] `blog` (feed del sitio), comprobación de versión (npm), `gap-report` (GitHub), referencias al registro shadcn (`astryx.atmeta.com/shadcn`). | `api/blog/_adapter.mjs`, `authoring/shadcn/receipt.mjs` |
| Typosquatting | [H] `astryx` sin scope en npm es un paquete ajeno. | `packages/cli/README.md` |

[O] **Conclusión sobre la CLI:** no es maliciosa, y su código es cuidadoso (marcadores, sin sobrescribir archivos editados, sin auto-actualizaciones). Pero está **diseñada para extender su presencia** en los agentes de la máquina, lo cual es justo lo que JARVIS no quiere en su entorno.

[R]
1. **No instalar la CLI globalmente** en la máquina de JARVIS. Si se usa, que sea como dependencia de desarrollo del subproyecto de GUI, ejecutada en un contenedor o en un `bwrap` sin acceso a `~/.claude` ni `~/.agents`.
2. Exportar `NO_UPDATE_NOTIFIER=1` en ese entorno.
3. No ejecutar `gap-report` desde agentes.
4. Preferir el **MCP remoto** (o la documentación web) para consultar componentes desde Claude Code.
5. Revisar en cada actualización cualquier cambio en `scripts/postinstall.mjs` de core y CLI.

### 8.3 La GUI en tiempo de ejecución

[O] El riesgo principal **no es Astryx**: es que la ventana muestra **salidas del modelo**, que pueden contener texto controlado por un atacante (páginas web, PDFs, OCR). Medidas:

| Riesgo | Hallazgo en Astryx | Medida para JARVIS |
|---|---|---|
| XSS por Markdown | [H] Parser propio; no ejecuta HTML crudo ("never executes raw HTML"); URL saneadas con `sanitizeUrl`; desde 0.7.13 descarta toda URL `data:`. Sin `dangerouslySetInnerHTML` en `Markdown`, `Chat`, `Code` o `CodeBlock` (búsqueda en el código). | Mantener el renderizador por defecto; no añadir plugins que inserten HTML. Pruebas con un corpus de Markdown hostil. |
| Exfiltración por imágenes | [H] El renderizador por defecto muestra imágenes de URL "seguras" (p. ej. `https:`). [O] Una imagen remota en una respuesta del modelo puede filtrar datos en la URL. | Renderizador de imagen propio que **solo** acepte rutas locales servidas por el núcleo; CSP `img-src 'self' blob:`. |
| Enlaces | [H] `onLinkClick` permite interceptar la navegación. | Interceptar todos los enlaces; abrir externos solo tras confirmación y fuera de la ventana de JARVIS. |
| Dictado | [H] `useSpeechRecognition` usa la API del navegador y `AudioContext`. | No usar `ChatDictationButton`; el micrófono pertenece al trabajador de voz. Política de permisos que deniegue `microphone` y `camera` a la página. |
| Fuentes remotas | [H] `fonts.css` → `fonts.googleapis.com`. | Auto-alojar las fuentes (Figtree y demás tienen licencia OFL [NC: verificar cada una]); CSP `font-src 'self'`. |
| API local expuesta | — | Escuchar solo en `127.0.0.1`; token aleatorio por arranque entregado a la ventana (no en la URL); comprobar `Origin` y `Host` (contra *DNS rebinding*); CSP estricta (`default-src 'self'; connect-src 'self' ws://127.0.0.1:<puerto>`); sin CORS. |
| Autoridad de la UI | — | La UI **nunca** llama a herramientas ni a trabajadores: solo envía mensajes del usuario y respuestas a aprobaciones al núcleo. Ver 12.4. |

### 8.4 Dependencias

[H] Core solo depende de `intl-messageformat` en tiempo de ejecución (más los *peers* React, React DOM y StyleX). Los temas añaden `lucide-react`. La CLI arrastra Babel, jscodeshift, recast, postcss, zod, commander, jiti y linkedom. [O] La superficie en **producción** (bundle del navegador) es pequeña; la de **desarrollo** (CLI, Vite, Babel) es la típica de un proyecto Node y es donde está el riesgo de cadena de suministro.

### 8.5 Valoración

[O] Usado como **frontend aislado** —compilado en un entorno de desarrollo controlado, servido como archivos estáticos, sin CLI global y con la API local endurecida— Astryx **no añade riesgos significativos** frente a cualquier otra biblioteca React. Los riesgos concretos están en la CLI global y en los valores por defecto de red (fuentes, dictado, imágenes), y todos tienen mitigación.

---

## 9. Licencias y mantenimiento

### 9.1 Licencias

| Componente | Licencia | Fuente |
|---|---|---|
| Repositorio | MIT | [H] `LICENSE` |
| `@astryxdesign/core`, `cli`, `build`, `richtext`, temas, `charts` | MIT (cada `package.json`) | [H] |
| `@stylexjs/stylex`, `@stylexjs/babel-plugin` | MIT | [H] npm |
| `intl-messageformat` | BSD-3-Clause | [H] npm |
| `lucide-react` | ISC | [H] npm |
| `lexical` | MIT | [H] npm |
| `jscodeshift`, `recast`, `commander`, `zod`, `jiti`, `node-diff3` | MIT | [H] npm |
| `linkedom` | ISC | [H] npm |
| `d3-scale` (charts) | ISC | [H] npm |
| `vega` (peer de `@astryxdesign/vega`) | BSD-3-Clause | [H] npm |
| `mcp-handler` (docsite) | Apache-2.0 | [H] npm |
| Fuentes de Google (Figtree, etc.) | [NC] Normalmente SIL OFL; verificar cada familia | — |
| Iconos y recursos de marca de Meta | [NC] La licencia MIT cubre el código; no se revisó si el nombre/logo "Astryx" tiene restricciones de marca | — |

[O] Todas permisivas y compatibles con uso personal, modificación y redistribución con aviso. No hay copyleft en la cadena revisada. [R] Añadir las entradas a `THIRD_PARTY_NOTICES.md` si se adopta.

### 9.2 Actividad y madurez

| Indicador | Valor | Fuente |
|---|---|---|
| Último commit | 10-nov-2026 | [H] git |
| Commits en el historial público | 2 973, el primero del 7-oct-2026 | [H] git |
| Commits últimos 30 días | ~2 800 | [H] git |
| Autores distintos (90 días) | 56 | [H] git |
| Etiquetas | `v0.7.8` … `v0.7.13` y etiquetas `evidence/pr-*` | [H] git |
| Versiones npm de la CLI | 3 369 (incluye canary) | [H] npm |
| Política de seguridad | Reporte vía Meta Bug Bounty; solo la última versión recibe correcciones | [H] `SECURITY.md` |
| Comunidad | Discord oficial; wiki de contribución | [H] README |
| Percepción externa | InfoQ (13-sep-2026): más de 150 componentes, MIT, MCP; preocupaciones en Reddit sobre gobernanza y mantenimiento a largo plazo de un framework patrocinado por Meta; ejectar componentes traslada el mantenimiento al usuario | [H] InfoQ |

[H] **Contradicción a señalar:** el lanzamiento público fue en junio de 2026, pero el historial git disponible empieza el 7-oct-2026. [NC] Probablemente hubo reescritura de historial o migración de organización (`facebook` → `meta`); no se pudo verificar porque la API de GitHub no estaba disponible en esta sesión (sin acceso a releases, issues ni estrellas). **Releases e issues de GitHub no se consultaron directamente**; la información de versiones viene de etiquetas git, CHANGELOG y npm.

[O] **Madurez:** código y documentación muy cuidados, pruebas abundantes, pero **beta pública de cinco meses** con API en `0.x`. Respaldo corporativo fuerte, con el riesgo habitual de cambio de prioridades de una gran empresa.

---

## 10. Comparación con alternativas

Datos de versión y licencia: npm, 11-nov-2026.

| Criterio | Astryx | Material UI | shadcn/ui (+ Radix) | Mantine | Radix UI | Ant Design |
|---|---|---|---|---|---|---|
| Versión | 0.7.13 (beta) | `@mui/material` 9.5.0 | CLI `shadcn` 4.23.0 | 9.8.0 | `radix-ui` 1.8.1 | 6.7.0 |
| Licencia | MIT | MIT (núcleo; MUI X tiene partes comerciales [O]) | MIT | MIT | MIT | MIT |
| Modelo | Paquete + temas por variables CSS; *swizzle* para ejectar | Paquete con sistema de temas propio | **Código copiado** a tu proyecto | Paquete completo | Primitivas sin estilo | Paquete completo |
| Variedad | 150+ componentes, 58 plantillas | Muy amplia [O] | Amplia, centrada en primitivas + bloques [O] | Muy amplia, incluye hooks y formularios [O] | Solo primitivas | Muy amplia, orientada a backoffice [O] |
| Componentes de chat IA | **Sí, familia completa** [H] | No en el núcleo [NC] | Bloques de terceros [NC] | No [NC] | No | No en el núcleo [NC] |
| Personalización | Alta (variables CSS, `className`, ejectar) | Alta pero con un aspecto Material reconocible [O] | **Máxima** (el código es tuyo) | Alta [O] | Total (sin estilos) | Media, aspecto reconocible [O] |
| Accesibilidad | Fuerte, con especificación y pruebas propias [H] | Buena [O] | Hereda de Radix [O] | Buena [O] | **Referente** [O] | Correcta [O] |
| Integración con agentes | CLI JSON, manifiesto, MCP oficial, skill, `AGENTS.md` [H] | MCP solo de la comunidad encontrado [NC oficial] | **MCP oficial** (`ui.shadcn.com/docs/mcp`) [H] | **`llms.txt` oficial** (`mantine.dev/guides/llms`) [H] | Sin herramientas específicas [NC] | MCP solo de la comunidad encontrado [NC oficial] |
| Facilidad | Buena; documentación excelente [O] | Buena, muy documentado [O] | Buena si se sabe Tailwind [O] | **Muy buena** [O] | Requiere diseñar todo [O] | Buena [O] |
| Madurez | Beta, pública desde jun-2026 | Años, muy estable [O] | Muy adoptado [O] | Años, estable [O] | Años, estable [O] | Años, estable [O] |
| Interfaz distintiva para JARVIS | Posible con tema propio | Difícil sin pelear con Material [O] | **Muy fácil** | Posible | **Total** | Difícil [O] |

### 10.1 Lectura

[O]
- **Astryx** es el único que trae, de serie, lo que la ventana principal de JARVIS necesita: chat con streaming, llamadas a herramientas, Markdown seguro y plantillas de consola/ajustes. Su punto débil es la juventud y el ritmo de cambio.
- **shadcn/ui + Radix** es la alternativa más fuerte para JARVIS: el código queda en el repositorio (propiedad total, sin sorpresas al actualizar), accesibilidad de Radix, identidad visual completamente propia y MCP oficial. Requiere construir el chat (o adaptar bloques de terceros) y arrastra Tailwind.
- **Mantine** es la opción "todo incluido" más madura y sencilla, con `llms.txt` oficial, pero sin componentes de IA.
- **Material UI y Ant Design** no encajan: aspecto muy reconocible, orientados a productos web/empresariales, y no aportan nada específico a un asistente.
- **Radix solo** tiene sentido si se quiere diseñar cada componente; es la base de shadcn/ui.

[R] La comparación decisiva es **Astryx frente a shadcn/ui + Radix**, y debe resolverse con el prototipo G1, no con opiniones.

---

## 11. Aplicabilidad a JARVIS

| Elemento | Función en Astryx | Utilidad en JARVIS | Dificultad | Decisión |
|---|---|---|---|---|
| Componentes `Chat*` | Interfaz de chat de IA con streaming | Ventana principal de conversación | Baja | **INVESTIGAR MÁS** → candidato a REUTILIZAR tras G1 |
| `ChatToolCalls` | Lista de llamadas con estado | Mostrar herramientas en curso | Media (falta estado de aprobación) | **ADAPTAR** |
| `Markdown` (streaming, sin HTML crudo) | Renderizar texto de IA | Respuestas del modelo | Baja (más renderizador de imágenes propio) | **ADAPTAR** |
| `Table`, `PowerSearch`, `Tokenizer`, `TreeList` | Datos, filtros | Memoria, personas, objetos, auditoría | Media | **INVESTIGAR MÁS** |
| `Dialog`, `AlertDialog`, `Toast`, `Banner` | Superposiciones y avisos | Aprobaciones dentro de la ventana, avisos | Baja | **INVESTIGAR MÁS** |
| `CommandPalette` | Paleta de comandos | Acciones rápidas con nombre | Baja | **INVESTIGAR MÁS** |
| Plantillas (`ai-chat`, `settings`, `incident-console`, `kanban-board`) | Páginas de partida | Referencia de diseño | Baja | **INSPIRACIÓN** |
| Sistema de temas por variables CSS | Tematizar sin bifurcar | Identidad visual de JARVIS | Media | **INSPIRACIÓN** (válido aunque no se adopte Astryx) |
| Documentación como código (`*.doc.mjs`) | Fuente única para sitio, CLI y MCP | Patrón para documentar las herramientas de JARVIS (un `ToolSpec` → esquema, docs y pruebas) | Media | **INSPIRACIÓN** |
| Manifiesto de capacidades (`manifest --json`) y sobre JSON con códigos de error | Descubrimiento por agentes | Patrón para el protocolo núcleo ↔ trabajadores y para la API de la GUI | Baja | **INSPIRACIÓN** |
| Marcadores gestionados en archivos ajenos (no sobrescribir lo editado; hash dentro del bloque) | Escritura segura en `AGENTS.md` | Patrón para archivos de personalidad/memoria que JARVIS reescribe | Baja | **INSPIRACIÓN** |
| `useSpeechRecognition` / `ChatDictationButton` | Dictado en el navegador | Ninguna (JARVIS tiene ASR local) | — | **DESCARTAR** |
| CLI como dependencia de desarrollo | Docs, plantillas, temas | Ayuda al desarrollar la GUI | Baja | **INVESTIGAR MÁS** (solo aislada) |
| CLI global | Disponibilidad para todos los agentes | Ninguna; modifica `~/.claude/skills` | — | **DESCARTAR** |
| Servidor MCP remoto | Docs para agentes de programación | Consultar componentes desde Claude Code durante el desarrollo | Baja | **REUTILIZAR** (solo como herramienta de desarrollo, nunca dentro de JARVIS) |
| `swizzle` | Ejectar fuente de un componente | Solo si un componente bloquea una necesidad | Media | **INVESTIGAR MÁS** |
| Codemods (`upgrade`) | Migrar código entre versiones | Mantener la GUI al día | Baja | **INVESTIGAR MÁS** |
| Registro shadcn | Instalar vía `shadcn add` | Ninguna | — | **DESCARTAR** |
| `@astryxdesign/charts`, `vega` | Gráficos | Métricas (latencia, VRAM) | Media | **DESCARTAR por ahora** (solo canary) |
| `@astryxdesign/richtext` | Editor Lexical | Editar notas o `SOUL.md` desde la GUI | Media | **DESCARTAR por ahora** |
| `fonts.css` de los temas | Cargar tipografías | — | — | **DESCARTAR** (auto-alojar fuentes) |
| Astryx como base del núcleo o "framework de agente" | — | Ninguna | — | **DESCARTAR** (no es eso) |

---

## 12. Arquitectura propuesta

Todo este apartado es **[R]/[O]**. Es compatible con la arquitectura de la sección 7 del informe del ecosistema: la GUI es **un cliente más** del núcleo, con menos privilegios que la terminal y que Quickshell.

### 12.1 Diagrama

```mermaid
flowchart LR
  subgraph USER["Usuario"]
    U((Joseph))
  end

  subgraph DESK["Escritorio niri"]
    QS["Quickshell (QML)<br/>indicadores mic/cámara<br/>confirmaciones críticas"]
    GUI["Ventana JARVIS<br/>React + Astryx<br/>(Chromium --app o Tauri)<br/>CONFIANZA BAJA"]
    TTY["Terminal / TUI"]
  end

  subgraph CORE["Núcleo JARVIS · Python 3.14"]
    API["API local de clientes<br/>HTTP + WebSocket en 127.0.0.1<br/>token por arranque, Origin, CSP"]
    CONV["Conversación<br/>jarvis.py"]
    ROUTER["Router de herramientas<br/>tools/router.py"]
    AUTH["Authorizer<br/>política · riesgo · taint"]
    AUD["Auditoría"]
    MEM["Memoria y conocimiento<br/>SQLite + sqlite-vec"]
  end

  subgraph AI["Motor de IA"]
    OLL["Ollama<br/>qwen3.5:4b"]
  end

  subgraph WORK["Trabajadores aislados"]
    VOZ["Voz (ASR/TTS/VAD)"]
    VIS["Visión / OCR"]
    FS["Archivos / escritorio"]
  end

  U --> GUI & TTY & QS
  GUI <-->|"eventos y órdenes de usuario"| API
  TTY <--> API
  QS <-->|"socket Unix (confianza alta)"| API
  API --> CONV
  CONV <--> OLL
  CONV --> ROUTER --> AUTH
  AUTH --> AUD
  AUTH -->|"ASK de riesgo alto"| QS
  AUTH -->|"ASK de riesgo bajo"| API
  AUTH -->|"orden autorizada + binding"| VOZ & VIS & FS
  CONV <--> MEM
```

### 12.2 Flujo de información

1. **Usuario → GUI → núcleo.** La GUI solo envía tipos de mensaje cerrados (esquemas Pydantic, sin campos extra): `user.message`, `turn.cancel`, `approval.respond`, `memory.query`, `settings.read`, `settings.propose`. Nunca nombres de herramientas ni argumentos.
2. **Núcleo → GUI.** Eventos versionados (`{type, version, seq, id, payload}`, mismo estilo que el protocolo de trabajadores): `assistant.delta`, `assistant.done`, `tool.status`, `approval.requested`, `voice.state`, `memory.result`, `error`. Cada evento lleva el `origin` (`owner`/`agent`/`untrusted`) de su contenido para que la UI lo muestre visualmente.
3. **Medios** (imágenes de cámara, capturas): el núcleo los sirve por URL local de un solo uso (`/media/<id>?t=<token>`), nunca rutas de disco.

### 12.3 Límites de confianza

| Superficie | Confianza | Motivo |
|---|---|---|
| Terminal (TTY) | Alta | Proceso local del usuario. |
| Quickshell | **Alta** | QML propio, no renderiza HTML del modelo, conectado por socket Unix con `SO_PEERCRED`. |
| Ventana GUI (Astryx) | **Baja** | Renderiza texto del modelo y contenido externo; motor de navegador con mayor superficie de ataque. |
| Contenido mostrado en la GUI | No confiable | Puede proceder de webs, PDFs, OCR. |

### 12.4 Dónde viven las autorizaciones

- **Todas** las decisiones están en el `Authorizer` del núcleo. La GUI no tiene código que decida nada.
- `approval.respond` solo es válido si: el `approval_id` existe y está pendiente, el `nonce` coincide con el emitido, el *binding* (argv, ruta resuelta, hash) no cambió, y el canal tiene nivel suficiente para ese riesgo.
- **Riesgo `DESTRUCTIVE` y `SENSORY` (cámara, micrófono continuo, captura de pantalla):** la aprobación **no se acepta desde la GUI web**; se pide en Quickshell (o TTY), análogo a la regla del informe anterior de que la voz no confirma acciones destructivas. Así, una inyección que logre ejecutar JS en la ventana no puede auto-aprobarse.
- Los cambios de configuración desde la GUI son **propuestas** que el núcleo valida; ninguna amplía permisos sin confirmación en canal de confianza alta.

---

## 13. Roadmap

**Precondición:** Fase 0 (Authorizer, auditoría) y, al menos, el diseño del protocolo de eventos de la Fase 3 del informe del ecosistema. Ninguna fase de GUI empieza antes.

### G0 — API de clientes del núcleo (sin GUI)
- **Objetivo:** que el núcleo exponga un canal de eventos y órdenes independiente de la interfaz.
- **Archivos/módulos:** `jarvis/api/schemas.py` (mensajes Pydantic), `jarvis/api/server.py` (FastAPI + WebSocket), `jarvis/api/auth.py` (token, Origin, Host), `tests/test_api_*.py`.
- **Dependencias:** `fastapi`, `uvicorn`, `websockets` (wheels 3.14 verificados en 6.3).
- **Cambios de arquitectura:** `jarvis.py` deja de imprimir directamente y publica eventos; la TTY se convierte en un cliente más.
- **Riesgos:** abrir un puerto; acoplar la API a detalles internos.
- **Pruebas:** rechazo sin token, con `Origin` ajeno, con `Host` distinto de `127.0.0.1`; mensajes con campos extra → error; ningún mensaje de cliente puede invocar herramientas (prueba que instrumenta el router).
- **Criterios de fin:** la TTY funciona sobre la API; las 65 pruebas existentes y las nuevas pasan; escaneo de puertos muestra escucha solo en loopback.

### G1 — Prototipo comparativo (Astryx frente a shadcn/ui + Radix)
- **Objetivo:** decidir la biblioteca con evidencia.
- **Archivos:** `gui/prototype-astryx/`, `gui/prototype-shadcn/` (fuera del paquete Python), `docs/GUI_DECISION.md`.
- **Dependencias:** Node ≥22.13, Vite 8, React 19; Astryx `0.7.13` fijado, sin CLI global, instalación con scripts desactivados.
- **Pantallas:** chat con streaming real desde G0, panel de aprobación (riesgo bajo), tabla de memoria con 10 000 filas.
- **Riesgos:** sesgo hacia el prototipo más vistoso.
- **Pruebas/medidas:** RAM de la ventana durante 5 minutos de streaming; tamaño del bundle; corpus de Markdown hostil (imágenes remotas, `javascript:`, `data:`, HTML); navegación por teclado y Orca; horas de trabajo invertidas.
- **Criterios de fin:** documento de decisión con las mediciones; ninguna petición de red fuera de `127.0.0.1` durante la sesión (verificado con las herramientas de red del navegador).

### G2 — Ventana de conversación
- **Objetivo:** chat completo, cancelación, estados de herramientas.
- **Archivos:** `gui/app/` (Vite), `gui/app/src/transport.ts`, `gui/app/src/markdown/ImageRenderer.tsx`.
- **Dependencias:** las elegidas en G1, versiones exactas en el *lockfile*.
- **Cambios:** el núcleo sirve `gui/app/dist` como estático.
- **Riesgos:** XSS, exfiltración por imágenes y enlaces.
- **Pruebas:** E2E con Playwright contra un núcleo simulado; CSP sin violaciones; enlaces externos interceptados.
- **Criterios de fin:** se puede cerrar la ventana a mitad de una respuesta sin afectar al núcleo; ninguna fuente o recurso remoto.

### G3 — Aprobaciones y Quickshell
- **Objetivo:** flujo de aprobaciones de dos niveles.
- **Archivos:** componente de aprobación en la GUI; módulo QML en los dotfiles de Quickshell; `jarvis/api/quickshell.py` (socket Unix).
- **Riesgos:** que la GUI pueda aprobar riesgo alto.
- **Pruebas:** un cliente web que envía `approval.respond` para una acción `DESTRUCTIVE` recibe rechazo; *nonce* reutilizado → rechazo; binding modificado tras aprobar → la ejecución se rechaza.
- **Criterios de fin:** matriz canal × riesgo cubierta al 100 % por pruebas.

### G4 — Memoria, personas y configuración
- **Objetivo:** vistas de memoria con procedencia y consentimiento; ajustes como propuestas.
- **Riesgos:** mostrar datos de terceros sin consentimiento.
- **Pruebas:** registros `consent=pending` no se muestran como confirmados; cambios de ajustes sin confirmación no se aplican.
- **Criterios de fin:** toda escritura desde la GUI deja rastro en la auditoría.

### G5 — Estado de voz, visión y subagentes
- **Objetivo:** paneles de estado (no control directo de dispositivos).
- **Riesgos:** que la página solicite micrófono o cámara.
- **Pruebas:** la política de permisos de la ventana deniega `getUserMedia`; los indicadores de Quickshell reflejan el estado real del trabajador, no el de la GUI.
- **Criterios de fin:** con la GUI cerrada, voz y visión siguen funcionando y sus indicadores siguen visibles.

---

## 14. Decisión final

**¿Astryx merece incorporarse a JARVIS?** Hoy no. Merece quedar como **candidato principal para la ventana gráfica**, a decidir con el prototipo G1 cuando el núcleo tenga una API de eventos. No aporta nada al núcleo, la voz, la memoria ni la seguridad.

**¿Qué partes concretas aprovecharíamos?** Los componentes `Chat*`, `Markdown` con streaming, `Table`, `Dialog`/`AlertDialog`, `Toast`, `CommandPalette`, las plantillas `ai-chat`, `settings` e `incident-console` como referencia, y el sistema de temas por variables CSS. Como **ideas** independientes de la adopción: documentación como código, manifiesto de capacidades con sobre JSON y códigos de error estables, y bloques gestionados con marcadores y hash.

**¿Qué partes no necesitamos?** La CLI global (y su escritura en `~/.claude/skills`), `gap-report`, el dictado del navegador, las fuentes de Google, el registro shadcn, `charts`/`vega` (canary), `richtext` y cualquier idea de que JARVIS genere interfaces.

**¿Es mejor que las alternativas?** En componentes específicos de IA y en herramientas para agentes de programación, sí. En estabilidad y madurez, no: MUI, Mantine, Ant Design y Radix llevan años. Para la identidad visual propia de JARVIS, shadcn/ui + Radix es igual o más flexible. La diferencia real está entre **Astryx y shadcn/ui + Radix**.

**¿Qué costo técnico introduce?** Una cadena Node/pnpm de compilación, React 19, una API local en el núcleo (necesaria con cualquier GUI web), actualizaciones frecuentes de una beta `0.x`, y medidas de endurecimiento (sin scripts de instalación, sin CLI global, fuentes locales, CSP, renderizador de imágenes propio). [E] En ejecución, una ventana web de ≈100–400 MB.

**¿Cuál es el siguiente paso razonable?**
1. Continuar con la **Fase 0** del roadmap del ecosistema; Astryx no la adelanta ni la cambia.
2. Al diseñar el protocolo de la Fase 3, incluir desde el principio los **eventos para clientes** (G0), de modo que TTY, Quickshell y una GUI futura usen el mismo contrato.
3. Mientras tanto, si se quiere explorar Astryx sin riesgo, usar **solo el MCP remoto o la documentación web** desde Claude Code, sin instalar nada.
4. Cuando G0 esté listo, ejecutar el prototipo **G1** y decidir con mediciones.

---

## 15. Fuentes consultadas

Fecha de consulta de todas las fuentes: 11-nov-2026.

### Repositorio de Astryx (commit `7238fed`)
`AX = https://github.com/meta/astryx/blob/7238fed144bd331580a937791ca0febb4c96efcd`

- Repositorio: https://github.com/meta/astryx
- README y licencia: `AX/README.md`, `AX/LICENSE`, `AX/SECURITY.md`, `AX/AGENTS.md`, `AX/CLAUDE.md`
- Plugin para Claude Code: `AX/.claude-plugin/marketplace.json`, `AX/plugins/astryx/skills/astryx/SKILL.md`
- Core: `AX/packages/core/package.json`, `AX/packages/core/README.md`, `AX/packages/core/CHANGELOG.md`, `AX/packages/core/scripts/postinstall.mjs`
- Chat: `AX/packages/core/src/Chat/index.ts`, `AX/packages/core/src/Chat/Chat.doc.mjs`, `AX/packages/core/src/Chat/ChatToolCalls.tsx`, `AX/packages/core/src/Chat/useSpeechRecognition.ts`, `AX/packages/core/src/Chat/useChatDictation.ts`
- Markdown: `AX/packages/core/src/Markdown/Markdown.doc.mjs`, `AX/packages/core/src/Markdown/url.ts`
- CLI: `AX/packages/cli/package.json`, `AX/packages/cli/README.md`, `AX/packages/cli/scripts/postinstall.mjs`, `AX/packages/cli/clients/cli/commands/` (`init.doc.mjs` y módulos de comandos)
- CLI, comportamiento global: `AX/packages/cli/foundation/release/global-state.mjs`, `AX/packages/cli/foundation/release/agent-text-worker.mjs`, `AX/packages/cli/foundation/release/handoff.mjs`, `AX/packages/cli/foundation/agent-docs/agent-docs.mjs`, `AX/packages/cli/foundation/agent-docs/computer-agent-text.mjs`, `AX/packages/cli/foundation/env/user-settings.mjs`
- CLI, otros: `AX/packages/cli/api/gap-report/gap-report.mjs`, `AX/packages/cli/api/blog/_adapter.mjs`, `AX/packages/cli/api/upgrade/_adapter.mjs`, `AX/packages/cli/assets/docs/working-with-ai.doc.mjs`, `AX/packages/cli/assets/docs/browser-support.doc.mjs`, `AX/packages/cli/assets/templates/pages/ai-chat/page.tsx`
- Temas: `AX/packages/themes/neutral/fonts.css`, `AX/packages/themes/*/package.json`
- Otros paquetes: `AX/packages/build/package.json`, `AX/packages/charts/package.json`, `AX/packages/vega/package.json`, `AX/packages/richtext/package.json`, `AX/packages/native/package.json`
- MCP: `AX/apps/docsite/src/app/mcp/route.ts`
- Arquitectura: `AX/docs/README.md`, `AX/docs/architecture/theme-application.md`, `AX/docs/architecture/react-component-runtime.md`
- Blog (en el repo): `AX/apps/docsite/src/content/blog/posts/introducing-astryx.md`, `one-month-of-astryx.md`, `meet-astryx-from-shadcn.md`, `astryx-v0-7-0.md`
- Pruebas: `AX/playwright.config.ts`

### Sitio oficial
- https://astryx.atmeta.com/ (no accesible con la herramienta de descarga; verificado vía `apps/docsite`)
- MCP: https://astryx.atmeta.com/mcp (configuración documentada en `working-with-ai.doc.mjs`; no se conectó)

### Registros de paquetes
- npm (`npm view`): `@astryxdesign/core`, `@astryxdesign/cli`, `@astryxdesign/theme-neutral`, `@astryxdesign/charts`, `@astryxdesign/richtext`, `@stylexjs/stylex`, `@mui/material`, `@mantine/core`, `radix-ui`, `antd`, `shadcn`, `react`, `@tauri-apps/cli`, `electron`, `vite` y dependencias citadas en 9.1
- PyPI (API JSON): `fastapi`, `starlette`, `uvicorn`, `websockets`, `pydantic-core`, `httptools`, `uvloop`

### Fuentes secundarias
- InfoQ, "Meta Astryx design system" (13-sep-2026): https://infoq.com/news/2026/09/meta-astryx-design-system
- depscope (snapshot desactualizado, versión 0.2.0): https://depscope.dev/pkg/npm/@astryxdesign/core
- shadcn/ui MCP: https://ui.shadcn.com/docs/mcp
- Mantine con LLMs: https://mantine.dev/guides/llms
- MCP de MUI y Ant Design encontrados solo de la comunidad (p. ej. https://glama.ai/mcp/servers/@codedthemes/mui-mcp-codedthemes, https://mcpservers.org/servers/wxzhishang/antd-mcp)

### Documento relacionado
- `INVESTIGACION_ECOSISTEMA_JARVIS.md` (11-nov-2026): arquitectura de trabajadores, Authorizer, niveles de riesgo y roadmap de fases 0–9.

### No consultado (limitaciones)
- API de GitHub (releases, issues, estrellas): sin acceso en esta sesión.
- Ejecución de la CLI y del docsite: prohibida por las restricciones de la tarea.
- Mediciones de rendimiento en el equipo de JARVIS: no realizadas.
