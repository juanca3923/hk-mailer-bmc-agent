# Changelog

Registro de cambios **relevantes** del proyecto **agent-bmc**. Condensado a lo que no es
obvio desde el código; el detalle línea por línea sigue en `git log -- docs/CHANGELOG.md`.

---

## 2026-12-17 — fix: el agente vuelve a tomar propiedad del ticket antes de cerrarlo, solo si no tiene analista

- **Por qué**: desde el 26-nov el round robin de BMC en QA dejó de asignar analista a las órdenes de trabajo nuevas (`Enable Assignment Engine` = «No» en las WOs posteriores a la WO0000000010589), y BMC no deja pasar una WO a Completed sin analista (error 27000, HTTP 500): ningún cierre de WO funcionaba. La toma de propiedad se había quitado en `f6d4d36` (WO) y `07647c7` (incidentes) porque «en QA fallaba»; la causa era que BMC solo deja asignar a quien tiene el rol *Work Order Assignee* en el grupo (error 150497 con el usuario del agente, 204 con `AGENTES IA`, que sí lo tiene).
- **Qué**: el primer PUT del cierre (In Progress) lleva `ASCHG` (WO) o `Assignee` (incidente) con el nombre del propio agente solo si el ticket no tiene asignado; si ya hay analista, no se toca. El nombre sale de `CTM:People` (`First Name` + `Last Name` del `Remedy Login ID` = `BMC_USERNAME`), lo resuelve `ServiceIdentity` (`services/bmc/service_identity.py`), lo guarda el `BaseToolHandler` que lo recibe por constructor (sin variable de entorno ni global) y se registra al arrancar. Si no se puede resolver, el cierre falla sin tocar el ticket.
- **Acción operativa**: pedir a quien administra BMC que `nia.correo` (el usuario de `BMC_USERNAME`) tenga el rol *Work Order Assignee* en SOPORTE MESA DE SERVICIO (`SGP000000000355`) y el equivalente de incidente. Sin eso el cierre falla con el error 150497 aunque el código sea correcto.
- **Código**: `services/bmc/service_identity.py` (nuevo), `tool_handler.py`, `handler_context.py`, `work_order_operations.py`, `incident_operations.py`, `commons/bmc/ticket_guards.py` (`TicketState.assignee`), `ar_values.py` (`aschg`, `assignee`), `preflight.py`.

---

## 2026-12-04 — feature: `Acción: consultar` y la tool `bmc_lookup_ticket` para que el mailer consulte el estado de un ticket

- **Qué**: el mailer es solo un orquestador y no debe saber de BMC, así que la consulta va por A2A como `Acción: crear/cerrar/nota`: `Acción: consultar` + `Fuente: mailer` + `Ticket: <WO…|INC…>` + `Correo: <remitente>`. El agente llama a la tool nueva `bmc_lookup_ticket` una vez y responde en **español breve y en texto plano**, sin JSON: se decidió así porque lo que importa es el contenido, el LLM del mailer lo lee y puede volver a preguntar lo que le falte con un mensaje nuevo y completo (con o sin línea `Pregunta:`, sin `contextId`), que se atiende como consulta nueva con verificación y respuesta completa. La respuesta incluye «Correo del solicitante: …», la única excepción a no escribir correos, que el mailer usa para su guard de dueño, y un esquema fijo haría el sistema demasiado determinista y frágil ante cambios. Tampoco se intercepta el mensaje antes del LLM: el modelo lee el ticket y decide qué contar y qué no. Se probó antes con JSON (modelo reescribiendo el JSON: en 2 de 5 consultas del mismo incidente salió corrupto, una con el número de ticket cambiado) y con un `POST /tickets/lookup` REST; ambos se descartaron y no quedan en el código. Los datos factuales (número, estado, `abierto`) se piden copiados tal cual; el mailer puede contrastarlos porque sabe qué número preguntó.
- **Estado en español** (`Nuevo`, `Asignado`, `En curso`, `Pendiente`, `En espera de aprobación`, `En planificación`, `Resuelto`, `Completado`, `Rechazado`, `Cancelado`, `Cerrado`; un estado desconocido sale tal cual) y `abierto` (`false` con el ticket resuelto, completado, cerrado, cancelado o rechazado). El código de cierre y la resolución solo con el ticket resuelto o cerrado.
- **Privacidad**: número inválido, ticket inexistente y otro solicitante (`Internet E-mail` en incidentes, `Customer Internet E-mail` en WO) dan exactamente `{"found": false}`. Nunca se devuelve un nombre de persona. Las notas son las **públicas, no seguras y `General Information`** (quedan fuera las automáticas de BMC, p. ej. `Assignment Change`), sin las del propio agente (usuario de servicio o los textos `Rest API:`, `Archivos del correo adjuntos`, `El usuario consultó el estado`, `Se respondió al usuario con la fuente oficial`), en una línea y ≤500 caracteres, las últimas 10 en orden cronológico. El código enmascara correos, teléfonos y los nombres que BMC da para ese ticket (solicitante, contacto, asignado y autores de las notas) **antes** de que lleguen al modelo; el modelo no escribe nombres, correos ni teléfonos de personas. **Límite conocido**: un nombre desconocido en texto libre solo lo puede atrapar el modelo, así que no es una garantía de anonimato. El log enmascara el correo y el número.
- **Código**: `agent/internal_tools/bmc_ticket_lookup_tools.py`, `services/bmc/ticket_lookup.py` y `ticket_notes.py` (consulta a `HPD:WorkLog` / `WOI:WorkInfo` con `sort=Submit Date.desc`), `commons/text/masking.py` (+ `constants/text/masking.py`), `TicketType` (`type_defs/enums/bmc.py`). Las herramientas pasan de 15 a 16; la descripción de la Agent Card menciona `Acción: consultar`.
- **Verificado en QA** (nombres de campo contra los formularios reales, ordenamiento por fecha descendente y filtro de notas por tipo). Falta una prueba de extremo a extremo con el mailer.
- **Segunda pasada de traducción** (sin cambio de lógica): 58 módulos más con docstrings y comentarios al inglés. La primera pasada solo detectaba textos con tres o más palabras vacías y dejó los docstrings cortos; esta vez se revisaron todos con un detector más amplio y a mano. Los textos que ve el usuario o el LLM (mensajes de error, skills, prompts) siguen en español a propósito.

---

## 2026-12-03 — refactor: el código cumple los límites del estándar (5 parámetros, 15 variables locales)

- **Qué**: `.pylintrc` (`max-args` 9→5, `max-locals` 20→15) y `ruff.toml` (`max-args` 9→5) alineados con `.claude/rules/estandar-python.md`. Ya no hay funciones por encima de los límites salvo cuatro tools de BMC y dos callbacks de LangChain, con `disable-next` solo en sus líneas y su motivo (contrato con BMC y con el LLM) en `docs/LINT_EXCEPTIONS.md`; se eliminaron los `disable` de módulo de `bmc_work_order_tools.py` y `bmc_incident_tools.py`, que ocultaban además `add_attachment` (6 parámetros).
- **Cambios**: `AgentRunner.run_agent_turn`/`stream_agent_turn` reciben un `TurnRequest` (`type_defs`) en vez de 7 parámetros sueltos (llamadores: CLI, chat HTTP y A2A); `a2a_message_send` y las tools `create_*` sacan pasos a funciones auxiliares; `BmcClient._request_with_retry` pierde el parámetro `data`, que nadie usaba.
- **Sin cambio de comportamiento**: pruebas de caracterización nuevas de los turnos del runner (13) y de `_request_with_retry` (5) pasan antes y después.
- **Para quien tenga ramas abiertas**: el lint ahora falla si una función supera 3 `return`, 5 parámetros o 15 locales.
- **Revisión de código** (skill `review-file`, sin cambio de lógica): se renombraron las 20 variables de una letra de `src/`, se separó una asignación múltiple y se borró el código muerto heredado del servidor MCP (`config/logging_config.py`, `McpServerSettings`, `MCPValidationError`, `BmcValuesBody`: sin ninguna referencia en `src`, pruebas, documentación ni scripts). Los 197 docstrings y unos 40 comentarios que estaban en español pasaron al inglés (idioma del estándar), con `Args:`/`Returns:` de estilo Google convertidos a NumPy; los textos que ven el usuario o el LLM no se tocaron.
- **Revisado y no aplicado a propósito**: los `Literal[...]` que usan las tools de BMC (cambiarlos a `StrEnum` modifica el esquema JSON que recibe el LLM: pasaría de lista inline a `$ref`), los `type: ignore` de `runner.py` (tipar el grafo exige cambiar `build_agent` y todos los llamadores), y `api_client.py` (681 líneas, por debajo del límite de 1000). Quedan listados en `docs/LINT_EXCEPTIONS.md`.

---

## 2026-12-03 — chore: `max-returns` baja a 3 en pylint y ruff, como dice el estándar

- **Antes**: `.pylintrc` y `ruff.toml` admitían 6 `return` por función aunque el estándar del repo (`.claude/rules/estandar-python.md`) pide 3, así que ni pylint ni ruff avisaban de nada.
- **Ahora**: `max-returns=3` en ambos. Con ese límite solo fallaba `run_guarded_write` (5 `return`); se parte en dos funciones auxiliares (`_resolve_state` y `_guard`) sin cambiar su lógica ni su orden de guardas (las pruebas de guardas de órdenes de trabajo e incidentes la cubren).
- **Después**: `max-args=5` y `max-locals=15` también activos (ver la entrada siguiente). Los silenciadores de alertas están inventariados, con su motivo, en `docs/LINT_EXCEPTIONS.md`.

---

## 2026-12-03 — fix: los adjuntos del ticket se ven con su nombre y extensión, y en una sola nota

- **Problema** (WO0000000010760/10762): todos los adjuntos aparecían con el nombre `adjunto` (sin extensión), uno por nota, y las notas decían cosas distintas. **Causa**: el agente mandaba en la entrada el valor fijo `z2AF Work Log01 = "adjunto"` (`WORK_LOG_ATTACHMENT_MARKER`) y BMC usa ese valor como nombre del archivo (`FileNameAttachment1 = adjunto`), no el de la parte multipart.
- **Nombre**: el valor del campo de adjunto es ahora el nombre visible. El correo original (`correo_original.eml` del mailer) se ve como **`mensajeOriginal.eml`** y los demás, en el orden del manifest, como **`adjunto_<n>.<extensión>`** (extensión en minúsculas; se pierde el nombre original). También lo arregla `bmc_add_*_attachment` (queda con el nombre real del archivo).
- **Una nota por tres archivos**: `WOI:WorkInfo` y `HPD:WorkLog` tienen tres campos de adjunto (`z2AF Work Log01/02/03`); `bmc_attach_staged_files` sube hasta tres por nota (más de tres = más notas). Probado en QA: 3 adjuntos en una entrada con `FileNameAttachment1/2/3` y `Number of Attachments` correctos, en orden de trabajo e incidente.
- **Archivos omitidos**: ya no se avisaban todos. Ahora cada archivo que no se sube (extensión no permitida, sin extensión, demasiado grande, no encontrado, nombre o ruta no válidos) se lista con su motivo, en español, en la **última nota** (o en una nota sola si ninguno se pudo adjuntar).
- **Fallos de BMC al adjuntar**: si una nota con adjuntos falla (error de la plataforma, tiempo de espera, sin conexión), sus archivos se reintentan de a uno y solo el que vuelve a fallar se descarta; se lista en el bloque «No se adjuntaron» con su motivo («la plataforma (BMC) falló al adjuntarlo», «el servicio de BMC no respondió a tiempo al adjuntarlo», «no hubo conexión con BMC al intentar adjuntarlo»). Va en la última nota que se publique o, si no hubo ninguna, en una nota sin adjuntos. La tool devuelve `success=false` y esos archivos en `failed` (con `detail`), como antes. Probado en QA forzando el fallo del lote de 3 y de un archivo.
- **Archivos que el mailer descartó** (`discarded` del manifest): `manifest.json` puede traer `"discarded": [{"name": "LEEME.md", "reason": "extensión no permitida (.md)"}]` (lo escribe el mailer; los archivos descartados no llegan a la carpeta). Es opcional: si falta o viene mal formado se ignora sin fallar. Cada elemento entra en el bloque «No se adjuntaron» con el motivo tal como lo manda el mailer (una línea, espacios normalizados, nombre ≤150 y motivo ≤200 caracteres; sin motivo, uno genérico) y en `skipped` del reporte con `reason = discarded`. Probado en QA con la carpeta real del mailer (WO0000000010776).
- **Reporte de la tool**: `attached` trae los nombres visibles; cada elemento de `skipped` suma `detail` con el motivo.
- **Contrato con el mailer**: el correo original se reconoce por el nombre fijo `correo_original.eml`.
- **Acción operativa**: reiniciar/reconstruir el agente.

---

## 2026-12-03 — fix: el cierre de incidentes ya no toma propiedad ni pisa el título

- **Síntoma** (QA, INC000000005611/5647/5648/5649): el primer PUT del cierre (`Assignee` + `In Progress` + descripción «Toma de propiedad previa al cierre») respondía 204 pero el estado seguía `Assigned`, BMC reasignaba el responsable y se perdía el título; el segundo PUT fallaba con 1291115 («transición no permitida de Assigned a Resolved»). El cierre fallaba siempre.
- **Ahora**: `bmc_close_incident` hace `In Progress` (solo el estado) → `Resolved` con `Status_Reason=Closing` y `Resolution`. Sin `Assignee` y sin `Description` (es el título del ticket). Probado en QA con INC000000005652: `Resolved`, título intacto y responsable sin cambiar.
- **Cambio de contrato**: se quita el parámetro `description` (el resumen de ≤100 caracteres que se escribía como título) y `resolution` pasa a ser **obligatoria**, sin el texto de relleno «Solución no especificada». Es lo único que describe el cierre.
- **Eliminado**: `BMC_ASSIGNEE_DISPLAY_NAME` (obligatoria hasta ahora; ya nadie la usa) y la constante `DEFAULT_INCIDENT_CLOSE_OWNERSHIP_DESCRIPTION`. Si `bmc.env` aún la define, se ignora.
- **Acción operativa**: reiniciar el agente; se puede borrar `BMC_ASSIGNEE_DISPLAY_NAME` de `bmc.env`.

---

## 2026-11-25 — feat: el cliente del Work Order es el solicitante y se eliminan `BMC_DEFAULT_CUSTOMER_FIRST_NAME/LAST_NAME`

- **Antes**: `Customer First/Last Name` iban fijos (`Mosaico`/`WebServices`; el fallback del código era `IA`, distinto de lo documentado, y BMC rechazaba la creación con «Requested For user is not a registered user»). El ticket mostraba como Cliente a una persona ficticia, y `bmc_list_work_orders_by_email` no lo encontraba.
- **Ahora**: `bmc_create_work_order` envía como cliente el mismo First/Last Name que ya resuelve de `CTM:People` por `reporter_email` (igual que el contacto). `Customer Company` sigue fijo (`BMC_DEFAULT_CUSTOMER_COMPANY`, `ARUS`). La búsqueda en `CTM:People` no cambia.
- **Eliminado**: `BMC_DEFAULT_CUSTOMER_FIRST_NAME`, `BMC_DEFAULT_CUSTOMER_LAST_NAME` y los campos sin uso `default_first_name`/`default_last_name` de `BmcSettings`.
- **Acción operativa**: quitar esas dos variables de `bmc.env` (si quedan, se ignoran) y reiniciar el agente.

---

## 2026-11-25 — feat: el agente BMC también filtra por extensión los adjuntos de la carpeta compartida

- **Variable compartida**: `TICKET_FILES_ALLOWED_EXTENSIONS`, el mismo nombre, formato y lista por defecto que usa el mailer (`pdf,png,jpg,jpeg,gif,bmp,doc,docx,xls,xlsx,csv,txt`; se ignoran mayúsculas, espacios y el punto inicial; vacía = lista por defecto). El `.eml` del correo original se permite siempre: no es un adjunto del usuario y el mailer lo guarda en cada carpeta.
- **Defensa en profundidad**: `bmc_attach_staged_files` omite (sin subir) los archivos cuya extensión final no está permitida y los lista en la nota de omitidos; `load_attachment` (usado también por `bmc_add_*_attachment`) los rechaza con un mensaje claro. Sin extensión = no permitido.
- **`base.prompt.md`**: describe las líneas `staging_id:` y `Archivo:` de `Acción: crear`.
- **Acción operativa**: el contenedor del BMC debe recibir la variable con el mismo valor que el mailer (hoy el `compose.yml` solo se la pasa al mailer; sin ella se usa la lista por defecto, igual a la del mailer). Reiniciar el agente.

---

## 2026-11-25 — fix: la categorización de Work Orders es restrictiva (solo si el correo nombra el sistema de la fila)

- **Caso real**: el correo «creación de usuario mosaico — Requiero la creación de los usuarios X y Y en la aplicación mosaico» terminó en `Asignar Permisos` / `Directorio Activo` porque el modelo dedujo por su cuenta que Mosaico usa el DA (ninguna palabra clave estaba en el texto). Debía ir a la categoría por defecto `MailDrive`. El modelo de Hugging Face no permite bajar la temperatura, así que se refuerza con reglas.
- **Catálogo** (`skills/categorias-mail-drive.md`): las cinco filas de `Asignar Permisos` suman palabras de acción de creación de usuario (`crear usuario`, `creación de usuario`, `nuevo usuario`, `alta de usuario`…): pedir permisos y crear un usuario se interpretan igual.
- **Regla**: una fila aplica solo si el correo nombra su sistema o producto (palabras clave de producto o Categoría de Producto 2); una palabra de acción sola no basta; prohibido deducir que una aplicación usa otro sistema; si el sistema no está en la tabla → `MailDrive`. Con tres ejemplos en el catálogo. `guia-creacion-tickets` §3 ya no manda usar una fila «general/aproximada»; `base.prompt.md` (pasos de elección y modo automático) lo refleja.
- **Pendiente (decisión del usuario)**: reforzar en código, haciendo que la tool reciba la palabra clave que justificó la fila y la compruebe contra el asunto/descripción.
- **Acción operativa**: reiniciar el agente (`base.prompt.md`); las skills se leen al vuelo.

---

## 2026-11-25 — feat: la fuente del mensaje (`Fuente: mailer`) es obligatoria para crear y cerrar Work Orders

- **Contrato**: el mailer agrega `Fuente: mailer` (segunda línea) a `Acción: crear` y `Acción: cerrar`; la nota no la lleva. El agente BMC la copia al parámetro `source` de `bmc_create_work_order` y `bmc_close_work_order`, **requerido** en ambas: sin ella la tool falla y no crea ni cierra nada.
- **Traducción en BMC**: `TicketSource.MAILER` → `ReportedSource` = `Email` al crear y `AA_ResolutionMethod_WO` = `Correo` al cerrar (`constants/bmc/ticket_source.py`). El valor sale solo de ese mapeo.
- **Eliminado**: `BMC_DEFAULT_WORK_ORDER_REPORTED_SOURCE` y `BMC_DEFAULT_WORK_ORDER_RESOLUTION_METHOD` (introducidas hace unas horas, sin uso en producción).
- **Incidentes**: sin cambios.
- **Acción operativa**: desplegar este agente junto con el mailer que envía `Fuente:`; un mailer viejo no podría crear ni cerrar Work Orders. Quitar las dos variables de `bmc.env` si se habían definido.

---

## 2026-11-25 — feat: Fuente reportada y Método de resolución en el Work Order; ortografía de BMC en Software

- **Fuente reportada**: `bmc_create_work_order` envía `ReportedSource` = `Email` (`BMC_DEFAULT_WORK_ORDER_REPORTED_SOURCE`). Se comprobó en QA que BMC lo guarda; antes quedaba vacío y la UI lo marca obligatorio.
- **Método de resolución**: el formulario `WOI:WorkOrderInterface` no tiene ese campo (BMC responde «Field ID specified is not found»); vive en `WOI:WorkOrder` como `AA_ResolutionMethod_WO`. El cierre lo fija con un PUT extra a `WOI:WorkOrder` (`BMC_DEFAULT_WORK_ORDER_RESOLUTION_METHOD`, `Correo`, nuevo `form_wo_full`, por defecto `WOI:WorkOrder`) tras pasar a `In Progress` y antes de `Completed`.
- **Cierre de los 5 tickets «Software»**: fallaban con «Debe completar las categorías Operativa y de Producto» porque el catálogo de BMC escribe `Sofware` (sin «t»), `Sap`, `Gestiona tu acceso` y `Correo electronico`. `categorias-mail-drive` usa ahora esa escritura en Requerimientos; se revierte cuando BMC corrija `Sofware`. Incidentes sin tocar ni validar.
- **Acción operativa**: reiniciar el agente; variables opcionales nuevas en `.env.example`.

---

## 2026-11-25 — fix: el cierre del Work Order ya no toma propiedad (sin `ASCHG`)

- **Antes**: `bmc_close_work_order` hacía `In Progress` + `ASCHG` → `Completed` + `ASCHG` → `Closed`. En QA la toma de propiedad fallaba (`The Request Assignee Group fields are invalid`) porque el usuario de IA no es el asignado del grupo.
- **Ahora**: la mesa confirmó que el agente ya no necesita tomar propiedad. El cierre solo cambia estados: `In Progress` → `Completed` (+ nota) → `Closed` (+ nota); ninguna petición envía `ASCHG`. Se mantienen los guards (no `Closed`, `Submitter` = `BMC_USERNAME`).
- **Sin cambios** en el cierre de incidentes: sigue usando `Assignee` con `BMC_ASSIGNEE_DISPLAY_NAME`; esa variable sigue siendo obligatoria.
- **Acción operativa**: reiniciar el agente.

---

## 2026-11-25 — feat: catálogo de Requerimientos y categoría por defecto actualizados desde el Excel de MailDrive

- **Catálogo** (`skills/categorias-mail-drive.md`): 11 filas de Requerimientos con `Prioridad` ya informada (`ALTO`/`MEDIO`/`BAJO`); desaparece la fila `Crear / cambiar contraseña → Gestion de casos/Control/Casos` (ahora es la categoría por defecto). Los incidentes no cambian. Siguen aproximados el producto 3 de `Base de datos` (`Plataforma`) y de `Gestiona tu Acceso` (`Aplicacion`), vacíos en el Excel.
- **Categoría por defecto** (`guia-creacion-tickets` §1): Cat. Op. 2 pasa de `Acompañamiento` a `MailDrive` y ahora lleva `priority = Low`; el Cat. Op. 3 del Excel (`   - - `) se ignora. §2 traduce también `ALTO/MEDIO/BAJO`. `base.prompt.md` incluye `priority` en el catch-all.
- **Validación**: las 11 filas y la categoría por defecto se crearon sin error en QA (Work Orders de prueba). El cierre en QA sigue pendiente por la toma de propiedad.
- **Acción operativa**: reiniciar el agente (`base.prompt.md` se lee al arrancar; las skills se leen al vuelo).

---

## 2026-11-25 — refactor: la descripción de las tools de listado por correo vive en un solo lugar

- **Qué era el `duplicate-code`**: `pylint` (R0801) marcaba 7 líneas casi idénticas entre `bmc_incident_tools.py` y `bmc_work_order_tools.py`: el texto que ve el LLM de `bmc_list_incidents_by_email` y `bmc_list_work_orders_by_email`, igual salvo «incidents»/«work orders». Se reportaba sobre `constants/bmc/messages.py` solo por ser el primer módulo analizado. Dejaba `pylint` con salida distinta de 0 aunque el puntaje fuera 10/10.
- **Cambio**: plantilla `LIST_BY_EMAIL_DESCRIPTION` en `constants/bmc/tool_descriptions.py`, usada por ambas tools con `.format(ticket_kind=...)`. El texto que recibe el LLM no cambia (lo fija una prueba nueva). Además, el nombre del grupo por defecto pasa a una constante privada en `defaults.py` para no superar los 120 caracteres.
- **Sin acción operativa**.

---

## 2026-11-25 — fix: el grupo asignado por defecto pasa de `MESA MARCO` a `SOPORTE MESA DE SERVICIO`

- **Síntoma**: los Work Orders creados por el agente quedaban en `MESA MARCO` y `bmc_close_work_order` fallaba en la toma de propiedad (`You do not have the authority to modify work order`): el usuario de servicio ya no pertenece a ese grupo.
- **Cambio**: los fallbacks de `BMC_DEFAULT_ASSIGNED_GROUP` (incidente) y `BMC_DEFAULT_WORK_ORDER_ASSIGNED_GROUP` (Work Order) ahora son `SOPORTE MESA DE SERVICIO` (organización `MAYA`, la que ya se envía). El commit anterior puso `MESA ARUS`, que no existe en QA y BMC reasignaba solo.
- **Pendiente**: en QA la toma de propiedad (`ASCHG`) de ese grupo aún devuelve `The Request Assignee Group fields are invalid`; lo revisa quien administra BMC.
- **Acción operativa**: reiniciar el agente; si `bmc.env` define alguna de esas variables, actualizarla.

---

## 2026-11-25 — fix: el Work Order envía `Location Company` (campo obligatorio de BMC)

- **Síntoma**: en QA las 12 creaciones de Work Order de una prueba real fallaron con HTTP 400 `Required field cannot be blank. WOI:WorkOrder : Location Company` (messageNumber 326): el payload nunca enviaba ese campo.
- **Cambio**: `CreateWorkOrderValues` incluye `Location Company`, inyectado como valor fijo desde `BMC_DEFAULT_WORK_ORDER_LOCATION_COMPANY` (por defecto `ARUS`, confirmado por la mesa de servicio). No es parámetro de la tool: el LLM no lo ve. Solo Work Order; el incidente no lo usa.
- **Acción operativa**: reconstruir el agente. Sin la variable, se usa `ARUS`.

---

## 2026-11-25 — chore: refresca dependencias sobre Python 3.14 y corrige la tabla Tech Stack

- **Python**: sin cambios, ya estaba en 3.14 desde el 2026-11-12 (`.venv` 3.14.8, `uv lock --check` consistente).
- **Dependencias directas**: `sqlalchemy[asyncio]` 2.1.8 → 2.1.9, `psycopg[binary]` 3.3.8 → 3.3.9 y `pylint` 4.1.3 → 4.1.4; el `uv.lock` sube además las transitivas publicadas hasta el 2026-11-18 (misma política de 7 días). Quedan fuera por ser más recientes: `fastapi` 0.165, `langchain` 1.5, `langgraph` 1.2.24, `pydantic` 2.14.4, `ruff` 0.17.6 y `certifi` 2026.11.20. `mcp` sigue en 1.x: la 2.x es incompatible con `langchain-mcp-adapters` (`mcp<2`).
- **`CLAUDE.md`**: la tabla "Tech Stack" mostraba versiones antiguas; ahora coincide con `pyproject.toml`.
- **Acción operativa**: ejecutar `uv sync --group dev` y reconstruir las imágenes Docker. Sin cambios en variables de entorno ni en la API.

---

## 2026-11-13 — feat: el mailer puede pedir el cierre de un ticket (`Acción: cerrar`) y la Agent Card lo declara

- Modo automático: el mensaje del orquestador empieza con `Acción: crear` (por defecto) o `Acción: cerrar` + `Ticket:`. Solo con `cerrar` el agente cierra, y únicamente ese ticket (`bmc_close_work_order`/`bmc_close_incident`, que ya exigen que el ticket sea del usuario de servicio) y responde `Estado final: Cerrado` o `Error — …`. Al crear, el solicitante es siempre quien envió el correo; si el cuerpo habla de otra persona va en la descripción. `Clasificación: duda` solo añade esa nota.
- Agent Card: nombre por defecto `Agente BMC Helix` y descripción nueva (crea a nombre del remitente, deja abiertos, cierra solo con `Acción: cerrar`). Se puede seguir sobreescribiendo con `AGENT_DISPLAY_NAME`/`AGENT_CARD_DESCRIPTION`.
- **Acción operativa**: reconstruir el agente BMC; si `bmc.env` define `AGENT_CARD_DESCRIPTION`, actualizarla.

---

## 2026-11-16 — feat: `Acción: nota` para documentar un ticket que el mailer no pudo cerrar

- Modo automático: además de `crear` y `cerrar`, el mensaje del orquestador puede ser `Acción: nota` con `Ticket:` y `Texto:`. El agente solo agrega esa nota al ticket indicado (`bmc_add_work_order_note`/`bmc_add_incident_note`) y responde `Estado final: Nota agregada` o `Error — …`. El mailer lo usa cuando respondió una duda pero el cierre falló, para no dejar un caso sin documentar.
- Agent Card actualizada. **Acción operativa**: reconstruir el agente BMC.

---

## 2026-11-13 — fix: el prompt se carga en dos capas con una sola fuente cada una

- `system.promt.md` pasa a ser las reglas de oro fijas (guardrails, estilo de comunicación, memoria, uso de skills) y nunca viene de Langfuse. `base.prompt.md` pasa a ser el comportamiento (protocolo de creación de tickets, modo automático, tools): viene de Langfuse si `LANGFUSE_PROMPT_NAME` está definido y responde; si no, del archivo local. Nunca se suman ambos. El orden final es `system` + `base` + `<skills>` (antes iba `base` primero).
- Se elimina `system.promt.default.md` (plantilla heredada de Linux) y su `COPY` en los Dockerfiles.
- Sin cambios de comportamiento: los textos se reubicaron (se fusionó la regla duplicada de memoria con la de IDs de ticket).

---

## 2026-11-13 — feat: "la persona no existe" es `Estado final: No verificado` y detiene el run

- Que el solicitante no exista en `CTM:People` es un resultado de negocio, no una falla: el mensaje de la tool y el resumen del modo automático dicen `Estado final: No verificado — …` (sin "Error"); `Estado final: Error` queda para fallos reales.
- Nuevo middleware `agent/middleware/not_verified_stop.py`: si el último resultado de tool trae ese marcador, el run termina con el resumen estructurado sin volver a llamar al modelo (en la prueba el modelo ignoraba la instrucción de parar y gastaba 20 vueltas). Los topes por run siguen como red de seguridad.
- Sin cambios en `POST /people/verify` (decide por entradas vacías, no por el texto).

---

## 2026-11-13 — feat: topes por run para el modelo y las tools

- Ningún tope limitaba al agente (el default de LangGraph son ~10.000 pasos): ante un fallo persistente el modelo repitió `bmc_create_work_order` 28 veces seguidas (~21k tokens de entrada por vuelta) y siguió corriendo aunque el llamador (el mailer) ya había abandonado por tiempo.
- Nuevo `agent/middleware/run_limits.py` (`ToolCallLimitMiddleware` y `ModelCallLimitMiddleware` de LangChain), configurable: `AGENT_MAX_MODEL_CALLS_PER_RUN` (20; al superarlo el run termina con error, que el llamador A2A ve como fallo), `AGENT_MAX_TOOL_CALLS_PER_RUN` (15; las sobrantes se bloquean y el modelo responde) y `BMC_MAX_CREATE_CALLS_PER_RUN` (3 para cada `bmc_create_*`). `0` desactiva cada tope.

---

## 2026-11-13 — fix: tickets abiertos en modo automático y Agent Card con los datos requeridos

- En modo automático (A2A) el agente ya no cierra el ticket: solo lo crea (y agrega la nota) y lo deja abierto; `Estado final: Abierto`. El cierre sigue disponible en modo interactivo.
- La descripción por defecto de la Agent Card (antes "Agente operativo Linux…") dice qué necesita el agente: el correo real del solicitante y la descripción del caso para crear, y el número del ticket o el correo para consultar; y que los casos quedan abiertos. `AGENT_CARD_DESCRIPTION` sigue pudiendo sobrescribirla.

---

## 2026-11-13 — fix: `tool_end` y `tool_error` registran el nombre y la duración de la tool

- Los logs mostraban `tool=None duration=0.000s`: el callback buscaba el nombre por `tool_call_id`, que LangChain solo entrega al iniciar la tool. Ahora se usa el `run_id`, igual en los tres callbacks.

---

## 2026-11-13 — feat: catálogo único de categorización `categorias-mail-drive`

- Las skills `categorias-eventos` y `categorias-usuario` se reemplazan por `categorias-mail-drive`, con la tabla de Requerimientos (con palabras clave para elegir la fila) y la de Incidentes de la mesa de servicio. Sin cambios de código.
- Los niveles de producto 2 y 3 que la tabla original dejaba vacíos se completaron con combinaciones existentes del catálogo anterior (aproximadas); `Prioridad` y `Escalamiento 1` quedan vacíos y se usan los defaults de la tool. **Pendiente**: confirmar ambos con la mesa de servicio.
- **Acción operativa**: si el prompt vive en Langfuse, reemplazar allí las referencias a `categorias-eventos`/`categorias-usuario`.
## 2026-11-13 — fix: "la persona no existe" es un fallo definitivo

- El mensaje de persona no encontrada en `CTM:People` ahora termina con "Es definitivo: no reintentes ni busques otra forma de crearlo; informa este error." (el JSON `success:false` no cambia). Antes el modelo repetía `bmc_create_work_order` decenas de veces cambiando tildes y consultando `memory_*`.
- `system.promt.md`: un `success:false` de una tool de escritura es definitivo para esa solicitud; en modo automático se responde de inmediato con `Estado final: Error — <mensaje>`.
## 2026-11-13 — feat: trazas de Langfuse con nombre, sesión y tags; sesión compartida con el mailer

- Los traces salían todos como `LangGraph`, sin sesión ni tags. Ahora cada turno se ejecuta dentro de `propagate_attributes` (nuevo `trace_attributes` en `agent/observability/langfuse_tracing.py`): nombre `<slug>:<origen>` (`chat` o `a2a`), sesión, tags y metadata (`agent_run_id`, `own_chat_id`). El `CallbackHandler` sigue dando los spans internos y `AgentRunCallbackHandler` no cambia.
- A2A entrante: se lee `message.metadata` (`caller_agent`, `caller_chat_id`, `caller_run_id`; solo esas claves, ≤64 caracteres, lo inválido se ignora sin fallar). Si llega `caller_chat_id`, es la sesión del trace: el chat del mailer agrupa los traces de ambos agentes.
- Nuevo `docs/LANGFUSE_TRAZAS.md`.

---

## 2026-11-13 — refactor: tools del LLM en clases y errores siempre visibles

- Cada archivo de `agent/internal_tools/` expone una clase (`BmcTools`, `WorkOrderTools`, `IncidentTools`, `StagedFilesTools`, `DatetimeTools`, `MemoryTools`, `SkillTools`, `A2APeerTools`) con un `get_tools()` estático; `_ALL_BMC_TOOLS` y las funciones `get_*_tools` desaparecen.
- Nueva base `ToolSet` (`internal_tools/base.py`): exige `description` explícita y convierte cualquier excepción inesperada en un mensaje legible para el LLM (tool, tipo y texto recortado; el traceback queda en el log). Los argumentos inválidos se describen por campo, sin el valor recibido.
- Sin cambios en nombres, parámetros ni salida de las tools (contrato verificado idéntico).

---

## 2026-11-13 — refactor: logging para rastreo sin datos sensibles

- Niveles revisados: INFO con hitos (arranque, turno/run/tick con id y duración, llamadas a Graph/BMC/A2A con estado y duración, decisiones sobre correos o tickets) y DEBUG con el detalle (textos recortados a 200 caracteres, tamaños).
- El system prompt ya no sale dos veces a INFO: INFO muestra origen, nombre, label/versión y longitud; el texto completo va una sola vez en DEBUG.
- Se corrigieron fugas: URL de Postgres con contraseña en el checkpointer, entradas de tools y previews del LLM a INFO, cuerpos de BMC, URLs de peers A2A y consultas de búsqueda. `httpx` y `httpcore` quedan en WARNING porque registran la URL completa (con correos en la query de BMC). Las direcciones de terceros se enmascaran (`mask_email`).
- **Acción operativa**: ninguna; con `LOG_LEVEL=DEBUG` se obtiene el detalle de diagnóstico.

---

## 2026-11-13 — refactor: reorganización del repositorio por capas

- `src/bmc/` desaparece y su contenido se reparte por capas: `config/bmc_settings.py`, `constants/bmc/` (campos, mensajes, API, tickets, adjuntos, defaults), `type_defs/models/bmc/`, `type_defs/ports/`, `type_defs/enums/` (`StrEnum` de estados de WO/incidente y `StagedSkipReason`), `commons/bmc/` (lógica pura), `services/bmc/`, `services/startup/preflight.py`, `agent/runtime/`, `agent/observability/` y `http_api/`.
- Reglas nuevas (capas sin imports hacia arriba, un archivo una responsabilidad, nada suelto en `commons/` ni `services/`) en `docs/ARCHITECTURE.md`, `CLAUDE.md` y las reglas de `.claude/` y `.cursor/`.
- Sin cambios de comportamiento ni de contrato HTTP. Los paquetes de `pyproject.toml` y `mypy.ini` cambian (`src/bmc` → `src/constants`).
- **Acción operativa**: ninguna; las rutas de importación internas cambiaron.

---

## 2026-11-12 — fix: `Dockerfile.dev` no pierde `/bin/sh` al crear `appuser`

- **`Dockerfile.dev`**: `useradd` pasa al inicio de la imagen, y `uv sync` y `pip uninstall` quedan en capas distintas (`--link-mode copy`). En una sola capa, el image store containerd de Docker la guardaba vacía y el `RUN useradd` siguiente fallaba con `stat /bin/sh: no such file or directory`. También crea `/app/data/ticket_files` y `/app/logs` con dueño `appuser`.
- **Acción operativa**: reconstruir la imagen de desarrollo (`docker compose build` apuntando a `Dockerfile.dev`).

---

## 2026-11-12 — feat: autochequeo de arranque del campo de estado de `CTM:People`

- Al arrancar, una consulta de prueba a `CTM:People` (dirección ficticia `.invalid`; no busca a nadie) pide el campo `AR_FIELD_PEOPLE_STATUS`. Si BMC lo rechaza (HTTP 400) el log trae un warning `preflight:` que remite a confirmar el nombre del campo; otros fallos se registran sin culpar al campo. Tiempo límite de 60 s y **nunca bloquea el arranque** (`bmc/libs/preflight.py`).

---

## 2026-11-12 — feat: endpoint para verificar que un correo es un origen válido

- **`POST /people/verify`** (`{"email"}` → `{"exists", "enabled"}`): consulta `CTM:People` por `Internet E-mail` y comprueba el estado de la persona (`AR_FIELD_PEOPLE_STATUS`, `Profile Status`; **nombre del campo pendiente de confirmar contra la instancia BMC**). Mismo desempate que la creación de tickets (el bot `AgentesIA` que comparte correo no decide). Sin LLM ni tokens. `search_person_by_email` ahora pide también el estado.
- **Seguridad**: exige `X-API-Key` = `BMC_VERIFY_API_KEY` (comparación en tiempo constante); sin clave configurada responde 503; devuelve solo `exists`/`enabled`; el error de BMC sale como 502 sin detalle.
- **Acción operativa**: definir `BMC_VERIFY_API_KEY` (Secret de Kubernetes, el mismo valor en el mailer) y confirmar el nombre del campo de estado.

---

## 2026-11-12 — refactor: esqueleto compartido de las escrituras con guardas

- `run_guarded_write` (`bmc/libs/helpers/guarded_write.py`) reemplaza el bloque repetido (escritura habilitada, ticket resuelto, no `Closed`, `try/except MCPClientError`) de `add_note`, `add_attachment`, `update_status` y `close` en `IncidentOperations` y `WorkOrderOperations`; `WorkLogInput` unifica los campos del work log y `ticket_tool_helpers.py` las piezas comunes de las tools. Sin cambio de comportamiento ni de esquemas de las tools; pylint vuelve a 10,00 (sin los 6 avisos `R0801`).
- `Dockerfile`/`Dockerfile.dev`: `uv sync --link-mode copy` para evitar la capa vacía de containerd.

---

## 2026-11-12 — feat: adjuntar archivos staged desde carpeta compartida y confinar rutas de adjuntos

- **Seguridad (cambio de comportamiento)**: `BaseToolHandler.load_attachment` solo lee archivos dentro de `BMC_ATTACHMENT_BASE_DIR`; la ruta se resuelve por completo (`..` y enlaces simbólicos incluidos) y lo que quede fuera se rechaza. **Sin definir esa variable, los adjuntos quedan deshabilitados**, también `bmc_add_incident_attachment` / `bmc_add_work_order_attachment`, que antes aceptaban cualquier ruta legible del contenedor.
- **`bmc_attach_staged_files`** (tool nueva, 15 en total): recibe `ticket_type`, `ticket_number` y `staging_id`; sube cada archivo de `<BMC_ATTACHMENT_BASE_DIR>/<staging_id>/manifest.json` como una entrada del log de actividad. Los archivos que superan `BMC_MAX_ATTACHMENT_BYTES` o que falten no se suben y se listan en una nota del ticket. Nunca recibe rutas ni bytes. Lógica en `src/bmc/libs/helpers/staged_files.py`.
- **Acción operativa**: definir `BMC_ATTACHMENT_BASE_DIR` y montar esa carpeta (solo lectura) compartida con el agente que deja los archivos; en Kubernetes, un volumen `ReadWriteMany`. Sin cambios en la API HTTP.

---

## 2026-11-12 — chore: mypy como verificador de tipado estático

- **Dependencia dev**: `mypy==2.4.1` en el grupo `dev` de `pyproject.toml` (y `uv.lock`). Se ejecuta con `uv run mypy`.
- **`mypy.ini`** (nuevo, igual que en `hk-mailer-agent`): `mypy_path = src`, los 9 paquetes de `src/` (incluye `bmc`), plugin `pydantic.mypy`, `check_untyped_defs`, `disallow_untyped_defs`, `disallow_any_generics`, `warn_return_any`, `warn_unused_ignores`, `ignore_missing_imports`; `alembic.*` con `ignore_errors`. `warn_unreachable` queda desactivado a propósito.
- **Baseline en 0 errores** (74 iniciales): solo anotaciones y ajustes de tipos, sin cambios de lógica. Los archivos comunes con el mailer reciben las mismas correcciones (callback de eventos, `runner`, `store`, `cli`, `lifespan` de FastAPI, `StatsResponse.model_validate`). Específicos del BMC: `EntryValuesMapper.wrap_entry_body` devuelve `dict[str, JsonValue]` (los `dict` son invariantes en el valor y rechazaban el cuerpo en `BmcClient`), `cast` donde `httpx` y `ToonEncoder` devuelven `Any`, dos `# type: ignore` sobrantes eliminados y `HuggingFaceEndpoint` recibe `model=` en lugar de `repo_id=` (son excluyentes; `test_llm_huggingface.py` se ajusta).
- **`# type: ignore[valid-type]`** en 3 parámetros `Literal[<constante>]` de las tools (`WORK_ORDER_STATUSES`, `INCIDENT_STATUSES`): en runtime la tupla se expande a `Literal` con cada valor (y alimenta el `enum` del esquema que ve el LLM), pero mypy no admite una variable ahí.
- **Acción operativa**: ejecutar `uv sync --group dev` y, antes de merge, `uv run mypy` junto a `ruff` y `pylint`. Aún no corre en el pipeline de Azure/SonarQube.
- **Pendiente previo, no tocado**: 4 tests de `test_incident_operations_create.py` fallan desde antes (`CreateIncidentInput` exige `reporter_email` y los tests no lo envían).

---

## 2026-11-12 — chore: Python 3.14 y actualización de dependencias

- **Python**: el proyecto pasa a Python **3.14**, el mismo que `hk-mailer-agent`. `requires-python = ">=3.14"`, imágenes `python:3.14-slim` en `Dockerfile` y `Dockerfile.dev`, y `target-version`/`py-version` alineados en `ruff.toml` y `.pylintrc`. Antes: `>=3.11`, Docker en 3.12, ruff/pylint en 3.13.
- **Dependencias**: 25 de las 28 dependencias directas suben (quedan igual `langchain-ollama`, `httpx` y `toon-formatter`, ya en su última versión) y el `uv.lock` completo se resuelve con la última versión con **al menos 7 días de publicada** (corte 2026-11-05; ningún artefacto del lock es posterior). `pip-audit` sobre el lock: sin vulnerabilidades conocidas.
- **`Dockerfile`**: el `RUN` que instalaba `uv`, sincronizaba el venv y desinstalaba `uv` se divide en dos (`uv sync` / `pip uninstall`). En una misma capa, el image store containerd de Docker puede generar una imagen vacía que falla al arrancar con `unable to find user appuser`. El resultado funcional es el mismo.
- **`sqlalchemy[asyncio]`**: SQLAlchemy 2.1 ya no instala `greenlet` por defecto; el extra `asyncio` lo trae y evita un `ImportError` al importar los módulos de base de datos.
- **`src/commons/langfuse_tracing.py`**: `opentelemetry-exporter-otlp-proto-http` 1.45 cambió su transporte HTTP, y el parche de `_certificate_file` de `LANGFUSE_SSL_VERIFY=false` dejó de funcionar. Ahora se inyecta `RequestsHTTPTransport(verify=False)` vía `_transport`. Verificado contra un servidor HTTPS autofirmado: el exportador normal lo rechaza y el nuestro entrega el span.
- **Acción operativa**: reconstruir las imágenes Docker y ejecutar `uv sync --group dev`. Sin cambios en variables de entorno ni en la API.

---

## 2026-09-16 — refactor: separa descripción de tool (LLM) del docstring (humanos)

- `@tool` sin argumento enviaba al LLM el docstring NumPy completo (RST, `Returns`
  repetido en las 21 tools, y en 2 casos un placeholder de `Parameters` que violaba el
  propio estándar). Ahora cada tool pasa `@tool(description=...)` /
  `StructuredTool.from_function(description=...)` explícito y corto; el docstring queda
  solo para humanos. Convención en `estandar-python.md`/`.mdc`.
- `bmc_tools.py` superó las 1000 líneas al agregar las descripciones → dividido en
  `bmc_tools.py` (agregador) + `bmc_work_order_tools.py` + `bmc_incident_tools.py`. El
  import cíclico resultante se resolvió moviendo el singleton `BaseToolHandler` a
  `bmc/libs/tool_handler.py` (`get_shared_handler`, sin depender de `agent.internal_tools`).
- Auditoría de seguimiento: un `Field(description=...)` no debe mezclar "qué es el dato"
  con "cómo conseguirlo" (ej. "pregúntale al usuario, o tómalo de A2A" — eso es protocolo,
  ya vive en `system.promt.md`) ni nombrar mecanismos internos no accionables por el LLM
  (ej. `CTM:People`). Nuevo skill global `tool-ia-mcp` documenta el estándar (aplica igual
  a tools MCP: `Tool.description` + `inputSchema.properties.*.description`).

## 2026-09-16 — fix: recorta info de tickets a título/estado/grupo asignado (privacidad)

- `bmc_get_work_order`/`bmc_get_incident` devolvían el dict crudo completo de BMC (~150
  campos, incluida descripción detallada y notas). Las 4 tools de consulta (incluidas las
  `*_by_email` nuevas) ahora devuelven solo título/estado/grupo asignado.
- Hallazgo verificado contra BMC real: en Work Order, el alias de creación
  `"Support Group Name"` no refleja el grupo real al leerlo de vuelta (siempre muestra el
  desk fijo) — el campo correcto es `"ASGRP"`. En incidentes, `"Assigned Group"` sí es
  confiable.

## 2026-09-16 — feat: tools para listar tickets por correo del solicitante

- Nuevas `bmc_list_work_orders_by_email`/`bmc_list_incidents_by_email` (14 tools BMC en
  total). Verificado contra BMC real antes de implementar: WO filtra por
  `'Customer Internet E-mail'`, incidente por `'Internet E-mail'` — ambos son el correo
  crudo pasado a `reporter_email` al crear, no el login resuelto en `CTM:People`. Resultados
  capados en `MAX_TICKETS_BY_EMAIL_RESULTS` (30), con `total_found`/`truncated` en la
  respuesta.
- Bug preexistente corregido de paso: `bmc_get_work_order` leía el asunto desde
  `"Summary"` (vacío en este formulario); el campo real es `"Description"`.

## 2026-09-16 — deuda técnica: confirmación real (graph-level) antes de cerrar un ticket

- Confirmado en pruebas: el guardarraíl de prompt (pedir confirmación antes de cerrar un
  ticket cuyo ID vino de una búsqueda en memoria) no es garantizable solo con texto — el
  modelo encadena tool calls libremente dentro de un turno, sin pausar.
- Solución evaluada y viable, pendiente de implementar: `HumanInTheLoopMiddleware` de
  LangChain (usa `interrupt()` de LangGraph, persistido en el checkpointer ya en uso).
  Costo real: `runner.py` asume hoy que un turno siempre termina en respuesta final;
  requeriría un estado `awaiting_confirmation`, reinterpretar el siguiente mensaje del
  usuario como aprobación/rechazo, y decidir la política para A2A (`system.promt.md` dice
  hoy que A2A nunca pide confirmación — el middleware pausaría también esas llamadas salvo
  que se desactive ahí explícitamente).
- Mitigación actual: solo guardarraíles de prompt (reducen la frecuencia, no la eliminan).

## 2026-09-16 — feat: turnos concurrentes en HTTP/A2A, configurable por env

- Nueva `HTTP_ALLOW_CONCURRENT_TURNS` (default `True`). Antes, un segundo turno mientras
  había uno en curso siempre devolvía `409`; ahora es opcional porque cada turno ya está
  aislado por `chat_id`/`thread_id` en el checkpointer de Postgres.
- `AgentState` pasa de flag booleano a contador de turnos (`try_begin_task`/`end_task`),
  atómico sin `asyncio.Lock` (no hay `await` entre chequeo e incremento). Eliminado código
  muerto: `app.state.agent_lock`, `ChatHandler.check_not_busy_or_raise`.

---

## 2026-09-14

- **Catálogos genéricos ficticios → catch-all real de WO**: eliminados
  `categorias-incidentes.md`/`categorias-requerimientos.md` (muestras del ambiente de
  pruebas, no el catálogo real). Un caso fuera de todo dominio conocido ahora se crea
  siempre como Work Order con una categorización catch-all fija, documentada en
  `guia-creacion-tickets` — vive en el skill (no en código/env) porque `skill_get_guide`
  se lee en vivo en cada llamada, mientras que env vars solo se cargan una vez al iniciar.
- **`description` de incidente rechazado por BMC sobre 100 caracteres**: confirmado contra
  BMC real (`Maximum length -100`, rechaza toda la petición, no trunca). Nueva
  `INCIDENT_DESCRIPTION_MAX_LENGTH=100`; el límite se expresa como
  `Annotated[str, Field(max_length=...)]` — necesario para que llegue al schema que ve el
  LLM.
- **Identidad real del solicitante vía `CTM:People` (`reporter_email`)**: antes todo
  ticket se creaba con una identidad fija ("Agentes IA"). Ahora `reporter_email` es
  obligatorio; se resuelve `First/Last Name` real contra `CTM:People` y, si no se
  encuentra esa persona, no se crea ningún ticket. `Internet E-mail` no es único en BMC —
  la desambiguación prefiere un `Remedy Login ID` con forma de correo sobre uno tipo bot.
- **Nueva tool `get_current_date`**: el agente no tenía forma de saber la fecha/hora real.
  Lee el reloj del contenedor, lo convierte a `AGENT_TIMEZONE` (default `America/Bogota`),
  con nombres de día/mes en español por tablas fijas (sin depender del locale del SO).
- **Refuerza calidad de asunto/descripción de tickets**: `summary`/`description`/
  `detailed_description` solo tenían `min_length=1`, sin guía de contenido. Se agregaron
  criterios (+ ejemplo bueno/malo) en `guia-creacion-tickets` y en los
  `Field(description=...)` correspondientes.

## 2026-09-02 a 2026-09-07 — catálogos de categorización por dominio

- **`categorias-eventos.md`** (creado 2026-09-02, completado 2026-09-07 con Categoría
  Operacional 1/2/3): catálogo real de la mesa de servicio para "eventos" — disponibilidad
  (ausencia/caída/degradación) = Incidente; capacidad (aumento/adición planeada) = Work
  Order.
- **`categorias-usuario.md`** (2026-09-01): catálogo real de "usuario de red"; su columna
  `Tipo Servicio` decide Incidente vs. Work Order con **prioridad** sobre el heurístico
  semántico genérico de `guia-creacion-tickets` (que pasa a ser el fallback). Motivado por
  un caso real donde el LLM ignoró un catálogo de dominio ya cargado en el prompt y decidió
  por heurístico — la causa fue de orden/precedencia, no de código.
- **`guia-creacion-tickets` consolida el procedimiento** (2026-09-01): mapeo
  columna→parámetro, traducción de prioridad ES→EN y regla de fallback quedan en un solo
  lugar; las skills de dominio se recortan a solo su tabla de datos (~22% menos bytes en
  conjunto).

## 2026-09-01 — soporte Hugging Face como proveedor LLM

- `LLM_PROVIDER=huggingface` vía HF Inference Providers (`ChatHuggingFace` +
  `HuggingFaceEndpoint`), con `HUGGINGFACE_PROVIDER`/`HUGGINGFACE_BILL_TO` opcionales y
  `HUGGINGFACE_ALLOW_LEGACY_TLS` (solo dev, para redes corporativas con inspección TLS de
  clave débil). Riesgo conocido: el tool calling vía HF no está garantizado por
  modelo/proveedor, y este agente depende de tool calling para todo — validar el modelo
  elegido antes de producción.
- `llm_temperature`/`huggingface_max_new_tokens` pasan a ser configurables por env (antes
  hardcoded); cobertura de test agregada tras una auditoría cruzada desde otra sesión.

## 2026-07-29 y 2026-07-30 — sincronización con `bmc-mcp`

- Las 12 tools se renombran con prefijo `bmc_*` (paridad con el servidor MCP). Se portan
  guards de negocio (`require_not_closed`, `require_submitter`), se corrige el formulario
  de notas de incidente (escribía contra `WOI:WorkInfo` en vez de `HPD:WorkLog`), y se
  reescribe el cierre como 2-3 PUT con toma de propiedad previa (sin exigir `In Progress`).
- `bmc_create_work_order` gana `assigned_group` (antes se creaba sin grupo de soporte).
  `status` pasa de `str` a `Literal[...]` real — un intento previo con
  `Field(json_schema_extra={'enum': ...})` no llegaba al schema del LLM porque LangChain
  reconstruye el `FieldInfo` del `args_schema` sin copiar `json_schema_extra`; `Literal` sí
  sobrevive esa reconstrucción por quedar en la anotación, no en los metadatos.

## 2026-09-10/11 y 2026-06-26 — hallazgos de campos de BMC

- **Confirmado en Postman**: BMC ignora `Assigned Group` (incidente) o
  `Support Group Name` (Work Order) si no viajan junto con dos campos fijos adicionales —
  `Assigned Support Company/Organization` (incidente) o `Support Company/Organization`
  (WO); nombres de campo distintos entre formularios. Sin el fix, el ticket se creaba en
  la cola de asignación por defecto de BMC, sin error visible.
- **2026-06-26**: valores de negocio (compañía, identidad fija) movidos a
  `business_defaults.py`, fuera del schema de la tool — el LLM rellenaba estos campos con
  texto libre del usuario (ej. "Arus S.A.S." en vez de "ARUS"), causando error 400 en BMC.

## 2026-06-25 — creación del proyecto `agent-bmc`

- Proyecto nuevo basado en `agent_forge`; la capa BMC (`config`, `libs`, `type_defs`) se
  portó de `bmc-mcp` con 12 tools LangChain envolviendo BMC Helix AR REST directamente
  (sin servidor MCP).

---

## Historial previo (`agent_forge`) — resumen

A partir de 2026-04-19 se omiten cambios meramente documentales; detalle fino en `git log`.

- **2026-05-21**: manejo centralizado de errores de tool (`ToolAgentError`,
  `configure_tool_error_handling`), prompt caching OpenAI/Anthropic, servicios de runs
  dedicados (`agent_runs_service.py`).
- **2026-05-19**: catálogo de skills inyectado en el system prompt (bloque `<skills>`,
  descubrimiento por convención de archivo, sin inyección por turno); rama `agent-base`
  con `create_agent` de LangChain estándar (sin `deepagents`) en paralelo a
  `deep-agent-base`.
- **2026-05-13/14**: LLM multi-proveedor (Ollama/OpenAI/Anthropic) + Langfuse (trazas y
  prompt remoto); A2A outbound exige `url|agent_id`; versiones exactas y Docker/CI
  alineados con `uv.lock`.
- **2026-05-07**: refactor de legibilidad — tipos compartidos (`type_defs/dicts`),
  módulos HTTP separados (`agent_turn_guard.py`, `routers/rest_routes.py`), CORS
  configurable por `Settings`.
- **2026-04-27 / 2026-04-19**: tests con LLM fake (`GenericFakeChatModel`, sin Ollama ni
  API remota); soporte multi-instancia (slug, prompt por env, Compose + Postgres); A2A
  embebido (inbound + outbound) con tests pytest.

## Hitos críticos anteriores (resumen)

- **2026-04-19 — Deep Agents**: migración a `deepagents`/`create_deep_agent`, skills en
  `skills/<nombre>/SKILL.md`, `FilesystemBackend`, tag git `base-agent` como baseline previa.
- **2026-04-16 — Streaming HTTP**: `POST /chat/stream` (SSE) y `stream_agent_turn`
  unificado en `AgentRunner`.
- **2026-04-16 — Skills runtime** (antes de Deep Agents): carpeta `skills/`, tool
  `skill_get_guide` y catálogo por turno (luego sustituido por el modelo Deep Agents).
- **2026-04-16 — Memoria en docs**: guías `MEMORIA.md`/skills (luego consolidadas en
  skills-implementation).
- **2026-04-16 — Checkpointer + store LangGraph**: `AsyncPostgresSaver`,
  `AgentPostgresStore`/`agent_memory_facts`, migración Alembic asociada;
  `thread_id` = `chat_id`.
- **2026-04-15 — Renombre AgentForge**: `agent-forge`, script HTTP `agent-forge-http`,
  loggers y BD por defecto `agent_forge`; CLI `uv run agente`.
- **2026-04-15 — Modelo chats/trazas**: tablas `chats`, `chat_messages`,
  `agent_runs.chat_id`, tokens en `llm_end` vía callbacks, renombre `types` → `type_defs`
  (colisión con stdlib).
- **2026-04-15 y anteriores**: limpieza de código muerto, Alembic inicial, fixes de
  import circular `http_api`/`commons`, observabilidad Ollama. Ver `git log` para el
  detalle completo.
