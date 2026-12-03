# Excepciones de lint

Alertas de `pylint`, `ruff` y `mypy` que hoy se silencian en el código. El estándar (`.claude/rules/estandar-python.md`)
solo admite silenciar una alerta con `# pylint: disable-next=<regla>` justo encima de la línea (nunca `# pylint: disable=`,
que apaga la regla hasta el final del bloque) y con su fila en este archivo. Este inventario se hizo el 2026-12-03; la columna «Estado» dice qué falta para cumplir el estándar.

Estados: **Justificada** (la causa no es corregible en nuestro código: falso positivo, firma impuesta por una librería o
barrera de aislamiento), **Pasar a `disable-next`** (la excepción es válida pero está escrita en el formato prohibido) y
**Corregir la causa** (el estándar pide otra solución).

## `pylint`

| Archivo | Regla | Motivo | Estado |
|---|---|---|---|
| `src/agent/agent.py:79` | `contextmanager-generator-missing-cleanup` | Falso positivo (W0135): con `@asynccontextmanager` los `async with` anidados se cierran al terminar el generador. | Pasar a `disable-next` |
| `src/database/checkpointer.py:39` | `contextmanager-generator-missing-cleanup` | Mismo falso positivo. | Pasar a `disable-next` |
| `src/agent/internal_tools/base.py:47` y `:58` | `broad-exception-caught` | Barrera de aislamiento: cualquier fallo de una tool debe llegar al LLM como `ToolException` (el traceback va al log) en lugar de abortar el turno; no hay un tipo cerrado de excepción que capturar. | Pasar a `disable-next` |
| `src/agent/runtime/runner.py:266` y `:333` | `broad-exception-caught` | Barrera de seguridad: garantiza persistir el run ante cualquier fallo inesperado. Ya usa `disable-next`. | Justificada |
| `src/agent/internal_tools/bmc_work_order_tools.py` (`create_work_order`, `add_attachment`) y `src/agent/internal_tools/bmc_incident_tools.py` (`create_incident`, `add_attachment`) | `too-many-arguments`, `too-many-positional-arguments` | **Contrato con BMC y con el LLM.** El formulario de creación de BMC exige todos esos campos (categorizaciones, producto, prioridad, grupo…) y las notas con adjunto llevan los suyos; LangChain construye el esquema que rellena el LLM a partir de la firma plana de la función (un parámetro por campo, cada uno con su tipo y valor por defecto). Empaquetarlos en un solo modelo no funciona: LangChain sigue llamando a la función con los campos sueltos. `disable-next` solo sobre esas cuatro funciones; el `disable` de módulo anterior se eliminó (ocultaba cualquier otra función larga de esos archivos). | Justificada |
| `src/agent/interceptors/agent_run_callback.py` (`on_chat_model_start`, `on_tool_start`) | `too-many-arguments`, `too-many-positional-arguments` | Firma impuesta por `AsyncCallbackHandler` de LangChain: quien llama pasa esos argumentos. | Justificada |
| `src/http_api/lifecycle.py:30` | `unnecessary-dunder-call` (+ `noqa: PLC2801`) | El `AsyncExitStack` debe seguir abierto hasta `stop_agent`; un `async with` lo cerraría demasiado pronto. | Pasar a `disable-next` |
| `src/services/persistence/agent_runs_stats_service.py:27` | `not-callable` (+ `noqa: PGH003`) | Falso positivo: `func.count(...)` de SQLAlchemy. | Pasar a `disable-next` |
| `src/type_defs/models/bmc/ar_api.py:31` | `no-member` (con `enable` en la línea siguiente) | Falso positivo sobre un atributo de Pydantic (`self.data`). | Pasar a `disable-next` |

## `ruff` (`# noqa`)

| Archivo | Regla | Motivo | Estado |
|---|---|---|---|
| `src/agent/interceptors/agent_run_callback.py` (6 líneas) | `ANN401` | `**kwargs: Any` impuesto por la firma de `AsyncCallbackHandler` (LangChain). | Justificada |
| `src/agent/middleware/not_verified_stop.py:66` y `:71` | `ARG002` | El hook recibe `runtime` aunque no lo use (firma impuesta por el middleware). | Justificada |
| `src/agent/prompts.py:112` | `BLE001` | `Langfuse.get_prompt()` documenta que propaga excepciones arbitrarias; la recuperación es la misma (registrar y usar el prompt local). | Justificada |
| `src/agent/runtime/runner.py:267` y `:334` | `BLE001` | Las mismas barreras de arriba. | Justificada |
| `src/agent/observability/langfuse_tracing.py:72` | `S501` | `verify=False` solo con `LANGFUSE_SSL_VERIFY=false` (opt-in explícito para entornos con inspección TLS). | Justificada (revisar que nunca quede activo en producción) |
| `src/http_api/lifecycle.py:30` y `src/services/persistence/agent_runs_stats_service.py:27` | `PLC2801`, `PGH003` | Las mismas de la tabla de `pylint`. | Pasar a `disable-next` |

## `mypy` (`# type: ignore`)

| Archivo | Código | Motivo | Estado |
|---|---|---|---|
| `src/agent/internal_tools/bmc_work_order_tools.py:216` y `:479`, `bmc_incident_tools.py:147` | `valid-type` | `Literal[<tupla de constantes>]` no es un tipo válido para mypy aunque funciona en ejecución. El estándar pide un `StrEnum` en lugar de `Literal` (ya existen `WorkOrderStatus`/`IncidentStatus`). | Corregir la causa |
| `src/agent/runtime/runner.py:254` y `:359` | `attr-defined` | `graph.ainvoke`/`astream` sobre el tipo con el que se guarda el grafo. | Corregir la causa (tipar el grafo) |
| `src/database/store.py:62` y `:64` | `arg-type`, `override` | Firma de `BaseStore` (LangGraph) que no coincide con nuestros tipos. | Justificada (firma impuesta), a revisar al subir LangGraph |
| `src/services/bmc/tool_handler.py:112` | `arg-type` | Se pasa un modelo a `ToonResponseEncoder.encode_model` con un tipo más estrecho. | Corregir la causa |

## Límites del estándar

`max-returns=3`, `max-args=5`, `max-locals=15` están activos en `.pylintrc` y `ruff.toml`. Las únicas funciones que superan
los parámetros están en la tabla de `pylint` de arriba (contrato con BMC/LangChain); el resto del código los cumple.
