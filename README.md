# Agente BMC ARUS

Agente de inteligencia artificial para gestión de **incidentes** y **órdenes de trabajo** en
**BMC Helix ARUS**. Basado en `agent_forge` (LangGraph + LangChain) con 12 herramientas internas
que interactúan directamente con la API REST de BMC Helix AR.

---

## Qué puede hacer

| Dominio | Herramientas |
|---------|-------------|
| **Sesión** | `bmc_health_check` — verifica la sesión JWT |
| **Órdenes de trabajo** | `bmc_create_work_order`, `bmc_get_work_order`, `bmc_add_work_order_note`, `bmc_add_work_order_attachment`, `bmc_update_work_order_status`, `bmc_close_work_order` |
| **Incidentes** | `bmc_create_incident`, `bmc_get_incident`, `bmc_add_incident_note`, `bmc_add_incident_attachment`, `bmc_close_incident` |
| **Consulta** | `bmc_lookup_ticket` — estado de un ticket para quien lo abrió (`Acción: consultar`, ver [Consulta de tickets](#consulta-de-un-ticket-acción-consultar)) |
| **Archivos del correo** | `bmc_attach_staged_files` — adjunta a un Incidente/WO los archivos que otro agente dejó en la carpeta compartida (ver [Adjuntos](#adjuntos-y-carpeta-compartida)) |

Además hereda las capacidades de `agent_forge`:
- Memoria de conversaciones (checkpointer PostgreSQL).
- Skills locales en `skills/` (guías Markdown).
- API HTTP (FastAPI) y CLI interactiva.
- Soporte de LLM: Ollama, OpenAI o Anthropic.
- Observabilidad opcional con Langfuse.
- Comunicación A2A con otros agentes (opcional).

---

## Requisitos

- Python **≥ 3.14**
- [`uv`](https://docs.astral.sh/uv/) instalado
- PostgreSQL corriendo (para memoria y trazas)
- Credenciales de servicio de **BMC Helix ARUS** (`BMC_BASE_URL`, `BMC_USERNAME`, `BMC_PASSWORD`)
- Un proveedor LLM: Ollama (local), OpenAI o Anthropic

---

## Instalación y preparación

```bash
# 1. Instalar dependencias
uv sync

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env: completar BMC_PASSWORD, LLM_PROVIDER, DATABASE_URL, etc.

# 3. Inicializar la base de datos
uv run alembic upgrade head
```

---

## Ejecución

### CLI (modo interactivo)

```bash
uv run agente
```

Al iniciar, el agente hace login en BMC automáticamente. Si `BMC_BASE_URL` no está configurada,
arranca sin herramientas BMC (útil en desarrollo).

### Servicio HTTP (FastAPI)

```bash
# Desarrollo con autoreload
uv run uvicorn http_api.app:app --reload --port 8000

# Producción
uv run agent-bmc-http
```

### Docker

```bash
# Producción
docker build -t agent-bmc:latest .
docker run --rm -p 8000:8000 \
  -e BMC_BASE_URL=https://arus-dev-restapi.onbmc.com \
  -e BMC_USERNAME=webservice_mosaico@arus.com.co \
  -e BMC_PASSWORD=<clave> \
  -e DATABASE_URL=postgresql+asyncpg://postgres:postgres@host:5432/agent_bmc \
  -e LLM_PROVIDER=anthropic \
  -e ANTHROPIC_API_KEY=<clave> \
  agent-bmc:latest
```

---

## Configuración mínima (`.env`)

```bash
# BMC (obligatorio)
BMC_BASE_URL=https://arus-dev-restapi.onbmc.com
BMC_USERNAME=webservice_mosaico@arus.com.co
BMC_PASSWORD=<clave-api>
BMC_ALLOW_WRITE=true
# Única carpeta desde la que se pueden adjuntar archivos (sin definir: adjuntos deshabilitados)
BMC_ATTACHMENT_BASE_DIR=/app/data/ticket_files

# LLM
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=<clave>

# Base de datos
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/agent_bmc

# Identificador del agente
AGENT_SLUG=agent_bmc
```

---

## Adjuntos y carpeta compartida

Los archivos nunca viajan por el protocolo A2A ni por el contexto del LLM. Otro agente (p. ej. `hk-mailer-agent`) deja en una **carpeta compartida** `<BMC_ATTACHMENT_BASE_DIR>/<staging_id>/` los archivos y un `manifest.json`:

```json
{"files": [{"name": "correo_original.eml", "description": "Correo original recibido"},
           {"name": "captura.png", "description": "Captura del error"}]}
```

El agente solo recibe el `staging_id` y llama a `bmc_attach_staged_files(ticket_type, ticket_number, staging_id)`. Cada archivo se sube como su propia entrada del log de actividad (la `description` es el texto de la nota). Los archivos que superan `BMC_MAX_ATTACHMENT_BYTES` (10 MiB por defecto) o que falten no se suben y se listan en **una nota** del ticket.

**Seguridad:** `BMC_ATTACHMENT_BASE_DIR` es la **única** carpeta de la que se puede adjuntar. La ruta se resuelve por completo (`..` y enlaces simbólicos incluidos) y todo lo que quede fuera se rechaza, también en `bmc_add_*_attachment`. Sin definir, los adjuntos quedan deshabilitados. En el contenedor del BMC conviene montar la carpeta **solo lectura**; en Kubernetes, un volumen `ReadWriteMany` compartido con el agente que escribe.

---

## Consulta de un ticket (`Acción: consultar`)

El orquestador (el mailer) pide el estado de un ticket por A2A con `Acción: consultar`, `Fuente: mailer`, `Ticket: <WO…|INC…>` y `Correo: <remitente>`. El agente llama a la tool `bmc_lookup_ticket` **una vez** y responde en **español breve y en texto plano** (sin JSON ni esquema fijo): lo importante es el contenido, y el LLM del mailer lo lee y, si le falta algo, vuelve a preguntar con un mensaje nuevo y completo (`Acción`, `Fuente`, `Ticket`, `Correo` y, si quiere, una línea `Pregunta: <qué falta>`, sin `contextId`): el agente lo trata como una consulta nueva, repite la verificación con ese correo y responde completo. Un seguimiento corto en el mismo `contextId`, sin `Ticket:` ni `Correo:`, se contesta con lo que la tool ya devolvió.

- **Quién ve el ticket**: solo si el correo es el del solicitante guardado en BMC (`Internet E-mail` en incidentes, `Customer Internet E-mail` en órdenes de trabajo). Número inválido, ticket inexistente y otro solicitante dan la misma frase: «No se encontró un ticket con ese número para ese correo.», sin explicar cuál fue.
- **Qué contiene la respuesta**: número y tipo de ticket, `Correo del solicitante: <correo>` tal cual lo devuelve la tool (el único correo que escribe; siempre es el del propio remitente, porque otro solicitante da «No se encontró…»; el mailer lo compara en código con el remitente), estado en español (`Nuevo`, `Asignado`, `En curso`, `Pendiente`, `En espera de aprobación`, `En planificación`, `Resuelto`, `Completado`, `Rechazado`, `Cancelado`, `Cerrado`; un estado que BMC añada y el agente no conozca sale tal cual), si sigue abierto (`abierto`: `false` con el ticket resuelto, completado, cerrado, cancelado o rechazado), y, solo con el ticket resuelto o cerrado, el código de cierre y la resolución (`Status_Reason`/`Resolution` en incidentes; `Status Reason`/`Resolution_wo` en órdenes de trabajo). Las notas son las últimas 10 **públicas, no seguras y `General Information`**, en orden cronológico, de máximo 500 caracteres cada una, sin las que escribió este agente (usuario de servicio y textos fijos como `Rest API:`, `Archivos del correo adjuntos`, `El usuario consultó el estado` y `Se respondió al usuario con la fuente oficial`).
- **Privacidad en dos niveles**: el código enmascara correos, teléfonos y los nombres que BMC da para ese ticket (solicitante, contacto, asignado y autores de las notas) **antes** de que lleguen al modelo, y la tool nunca devuelve el nombre de una persona. El modelo sí lee las notas y decide qué contar: no escribe nombres, correos ni teléfonos de personas (instrucción en `base.prompt.md`). El modelo es la última barrera, así que no es una garantía de anonimato. El log enmascara el correo y el número.
- **Sin estructura fija a propósito**: no hay JSON que validar, así que añadir datos al ticket no rompe ningún contrato. El agente copia el número, el estado y `abierto` tal cual los recibe y no inventa nada que la tool no haya devuelto.
- Si BMC falla, responde `Estado final: Error — <mensaje>`.

## Cierre y toma de propiedad

Al cerrar un incidente o una orden de trabajo, si el ticket **no tiene analista**, el primer PUT (In Progress) lo toma con el nombre del propio agente: `First Name` + `Last Name` del usuario `BMC_USERNAME` en `CTM:People` (por ejemplo `nia correo`), que se consulta una vez y se guarda en el handler (no hay variable de entorno ni global). Si BMC ya asignó a alguien (round robin o una persona), no se toca. BMC exige analista para pasar una WO a Completed, y solo deja asignar a quien tenga el rol *Work Order Assignee* en el grupo del ticket: **el usuario del agente debe tener ese rol en BMC**, o el cierre falla con el error 150497 («The Request Assignee Group fields are invalid»). Al arrancar, el log indica con qué nombre tomará propiedad o por qué no pudo resolverlo.

## Endpoints HTTP principales

| Método | Ruta | Descripción |
|--------|------|-------------|
| `POST` | `/chat` | Chat bloqueante |
| `POST` | `/chat/stream` | Chat en streaming (SSE) |
| `GET` | `/status` | Estado del agente |
| `GET` | `/chats` | Historial de chats |
| `GET` | `/runs/last` | Último run detallado |
| `POST` | `/start` / `/stop` | Control del agente |
| `POST` | `/people/verify` | Dice si un correo existe en `CTM:People` y está habilitado (sin LLM). Requiere cabecera `X-API-Key` = `BMC_VERIFY_API_KEY` |

**`POST /people/verify`**: cuerpo `{"email": "persona@dominio"}` → `{"exists": true, "enabled": true}`. No devuelve nada más de la persona. Sin `BMC_VERIFY_API_KEY` el endpoint responde `503` (cerrado); con clave ausente o incorrecta, `401`; si BMC falla, `502`. Lo usa `hk-mailer-agent` para aceptar solo remitentes válidos. El campo de estado (`AR_FIELD_PEOPLE_STATUS`, `Profile Status`) hay que confirmarlo contra la instancia BMC: al arrancar, el agente hace una consulta de prueba (con una dirección `.invalid`, sin buscar a nadie real) y avisa en el log (`preflight:`) si BMC rechaza ese campo; el arranque nunca se bloquea.


---

## Documentación técnica

| Documento | Contenido |
|-----------|-----------|
| [`CLAUDE.md`](CLAUDE.md) | Guía completa para Claude Code (estructura, tools, extensión) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Arquitectura del agente y capa BMC |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | Historial de cambios |
| [`docs/MEMORIA.md`](docs/MEMORIA.md) | Checkpointer, historial y memory tools |
| [`docs/A2A.md`](docs/A2A.md) | Protocolo Agent-to-Agent |
| [`docs/MCP.md`](docs/MCP.md) | Herramientas MCP adicionales (opcionales) |
| [`docs/ALEMBIC.md`](docs/ALEMBIC.md) | Migraciones de base de datos |
| [`test/README.md`](test/README.md) | Inventario de tests |

---

## Variables de entorno completas

Ver [`.env.example`](.env.example) para la lista completa con descripciones.
