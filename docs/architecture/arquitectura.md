# Arquitectura

Describe lo que hay implementado. Lo que no existe todavía está al final, en
[Fuera de esta versión](#fuera-de-esta-versión).

## Principios

1. **El modelo propone; el motor de seguridad decide.** El modelo solo emite texto y peticiones de
   herramientas. Nada se ejecuta sin pasar por `SecurityEngine`.
2. **Denegar por defecto.** Herramienta no registrada, argumento inválido, ruta dudosa o cualquier
   error interno terminan en denegación.
3. **Dependencias hacia dentro.** Cada módulo recibe lo que necesita ya construido; solo
   `core/application.py` sabe cómo se conectan las piezas.
4. **La interfaz no contiene lógica.** La terminal es un cliente de la aplicación.

## Módulos

| Paquete | Responsabilidad | No hace |
|---|---|---|
| `core` | Configuración (TOML), excepciones, logging, composición | Lógica de negocio |
| `ai` | Cliente de Ollama, prompt, recorte de contexto, bucle de un turno | Decidir permisos |
| `memory` | Recuerdos e historial con escritura atómica y bloqueo | Hablar con el modelo |
| `security` | Riesgo, identidad, política, autorizaciones, auditoría y motor | Tocar archivos |
| `tools` | Contrato de herramienta, registro, router, herramientas de archivos | Decidir permisos |
| `agents` | Perfiles, delegación atenuada y orquestador | Saltarse el router |
| `integrations` | Estado para la píldora del escritorio | Lanzar procesos |
| `interfaces` | Terminal y confirmación por teclado | Lógica |

```mermaid
flowchart TB
    CLI[interfaces: terminal y confirmación] --> APP[core.application]
    APP --> CONV[ai.conversation]
    APP --> ORQ[agents.orchestrator]
    CONV --> MODEL[ai.model_client -> Ollama]
    CONV --> MEM[memory.manager]
    CONV --> ROUTER[tools.router]
    ORQ --> MODEL
    ORQ --> ROUTER
    ROUTER --> REG[tools.registry]
    ROUTER --> ENGINE[security.engine]
    ENGINE --> POLICY[security.policy]
    ENGINE --> GRANTS[security.approval]
    ENGINE --> AUDIT[security.audit]
    ENGINE -.confirmación.-> CLI
    ENGINE -->|solo si está autorizado| TOOL[tools.filesystem.tools]
    TOOL --> FS[safe_fs.SafeRoot y Trash]
```

## Un turno de conversación

```mermaid
sequenceDiagram
    participant U as Usuario
    participant C as ConversationEngine
    participant M as Modelo
    participant R as ToolRouter
    participant S as SecurityEngine
    participant T as Herramienta
    U->>C: mensaje
    C->>M: sistema + historial recortado + mensaje + esquemas
    M-->>C: texto y/o peticiones de herramienta
    C->>R: execute_many(peticiones)
    R->>R: registrada, argumentos válidos, plan
    R->>S: run(principal, operación, acción, estado)
    S->>S: política -> riesgo -> decisión
    S-->>U: confirmación (R2, R3)
    S->>S: revalidar política y estado
    S->>T: ejecutar
    S->>S: auditar
    R-->>C: resultado estructurado
    C->>M: resultado como dato
    M-->>C: respuesta final
    C-->>U: texto
```

- Las rondas modelo → herramientas → modelo están limitadas (`conversation.max_tool_rounds`, 3 por
  defecto). En la última ronda no se ofrecen herramientas: el modelo tiene que responder.
- Las peticiones de herramienta se leen de todos los fragmentos del streaming, no solo del último.
- En el historial solo quedan el mensaje del usuario y la respuesta final.
- Si el modelo falla, no se guarda nada.

## Contrato de una herramienta

Cada herramienta (`tools/base.py`) declara nombre, descripción, efecto, riesgo base y un modelo
de argumentos estricto, e implementa tres métodos:

| Método | Para qué |
|---|---|
| `plan(args)` | Describe la operación sin ejecutarla: argumentos normalizados y recursos afectados |
| `state(args)` | Resume el estado actual de esos recursos |
| `execute(args)` | La ejecuta. Solo lo llama el router, a través del motor |

La separación es lo que permite que lo que el usuario aprueba (`plan`) sea exactamente lo que se
ejecuta, y que un cambio en el recurso entre la aprobación y la ejecución (`state`) la anule.

## Memoria

- `recuerdos.json` e `historial.json`, separados.
- Cada fichero lleva esquema, versión y suma SHA-256; se escribe en un temporal y se renombra.
- Las modificaciones se hacen bajo un bloqueo entre procesos.
- Un fichero dañado se aparta con el sufijo `.corrupto-<fecha>`; nunca se sobrescribe.
- `memoria.json` (versión original) se importa una sola vez y no se toca.

El modelo no accede a la memoria con herramientas: los recuerdos se gestionan con comandos del
usuario y se incluyen en el prompt del sistema.

## Orquestación

`/tarea` pide al modelo un plan (lista JSON de subtareas con perfil). El plan se valida; si no
sirve, la tarea entera va al perfil de solo lectura. Cada subtarea se ejecuta con contexto propio
y una identidad derivada de la del agente principal.

| Perfil | Herramientas | Techo | ¿Pide confirmación? |
|---|---|---|---|
| `lector` | Solo consulta | R1 | No |
| `organizador` | Consulta, crear, modificar, mover, papelera | R2 | Sí |

Límites: número de subtareas, pasos por subtarea, tiempo por subtarea, corte tras tres fallos
idénticos, reintentos limitados ante errores del modelo. Las subtareas duplicadas se ejecutan una
vez. Un subagente no puede delegar. Todo corre en serie.

## Decisiones

| Decisión | Motivo |
|---|---|
| Un solo proceso | Suficiente para la terminal; el motor de seguridad ya es el único camino hacia las herramientas. Separarlo en otro proceso queda como mejora |
| Memoria en JSON, no en base de datos | Los datos actuales son una lista de textos y 30 mensajes; legible con un editor. El almacenamiento está tras una clase y se puede sustituir |
| Autorizaciones en memoria | Una aprobación no debe sobrevivir a la sesión en la que se dio |
| Sin herramienta de shell | Requisito del proyecto |
| Orquestador propio, sin framework | El control de permisos tiene que pasar por el router de todos modos; con una GPU todo es secuencial |
| Rechazar siempre enlaces simbólicos | Hace que la ruta evaluada sea exactamente la ruta abierta |

## Fuera de esta versión

Voz, visión, navegación web, análisis de documentos, MCP, memoria semántica, interfaz gráfica
propia, procesos separados y cualquier integración externa. Están investigados en
`docs/research/`, no implementados.
