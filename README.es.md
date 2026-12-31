<div align="center">

<img src=".github/logo.svg" alt="logotipo de legwork" width="120" height="120">

# legwork

**Claude piensa. Un modelo gratuito teclea.**<br>
Una skill de Claude Code que encarga las tareas mecánicas de programación a un modelo gratuito dentro de un worker enjaulado, para que la parte que más tokens consume quede fuera de tu límite de uso de Claude.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml/badge.svg)](https://github.com/obrenoalvim/legwork/actions/workflows/test.yml)
[![GitHub stars](https://img.shields.io/github/stars/obrenoalvim/legwork?style=flat&logo=github&color=FB7A5C)](https://github.com/obrenoalvim/legwork/stargazers)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-5B5BD6)](#inicio-rápido)

[English](README.md) · [Português](README.pt.md) · **Español**

[Qué hace](#qué-hace) · [Casi nada que configurar](#casi-nada-que-configurar) · [Inicio rápido](#inicio-rápido) · [Cómo funciona](#cómo-funciona) · [La jaula](#la-jaula) · [Perfiles](#perfiles) · [Preguntas frecuentes](#preguntas-frecuentes)

<img src=".github/social-preview.png" alt="legwork: Claude keeps the thinking. A free model types." width="860">

</div>

---

Llegas al límite de Claude Code a media mañana, y la mitad de lo que consumió fue escritura: código repetitivo, renombrados en 20 archivos, pruebas a partir de una especificación que ya habías escrito. legwork permite que Claude envíe ese tipo de tareas a un modelo gratuito y gaste sus propios tokens en las partes que requieren criterio.

## Qué hace

Claude detecta una subtarea que es mecánica y está completamente especificada. Escribe una solicitud autocontenida, y legwork la ejecuta a través de [Free Claude Code](https://github.com/Alishahryar1/free-claude-code), un proxy local que coloca un proveedor gratuito (NVIDIA NIM, Groq y otros) detrás del Claude Code CLI. El worker edita los archivos dentro de una jaula. Claude lee el diff, ejecuta las pruebas, corrige lo que haga falta y registra un veredicto.

```
Created greet.py with a greet(name) function that returns 'Hello, <name>!'.

legwork: run c3268ef1 done · groq/qwen/qwen3.8-27b · 2 turns · 7s · 7,843 tokens kept off your Claude limit
```

El marcador lo suma todo:

```
runs: 42 (3 failed)
tokens kept off your Claude limit: 1,284,310
worker time: 96.5 min
review: 29 ok, 8 fixed, 2 redo, 0 unreviewed
accepted as is: 74% of reviewed runs
```

## Casi nada que configurar

Configuras dos cosas, una sola vez: Free Claude Code con una clave gratis de algún proveedor, y el plugin. legwork se encarga del resto:

- **Config.** Opcional. Solo creas `~/.claude/legwork/config.json` si quieres perfiles de modelo.
- **Dependencias.** El script corre con la biblioteca estándar de Python, así que te saltas el `pip install`.
- **El proxy.** legwork arranca Free Claude Code cuando lo encuentra detenido.
- **Cuándo delegar.** Claude elige la tarea, lanza el worker, revisa el diff y registra el veredicto. Sigues hablando con Claude como antes.
- **Seguimiento.** Cada ejecución muestra su log en vivo en tu sesión de Claude Code y guarda una copia en disco. Cada respuesta que usó legwork termina con el tiempo total y los tokens que usaron Claude y el modelo gratis.

## Inicio rápido

**1. Instala Free Claude Code** (trae uv y Python consigo).

Windows, en PowerShell:
```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.ps1")))
```

macOS o Linux:
```sh
curl -fsSL "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/main/scripts/install.sh" | sh
```

Elige Claude Code cuando el instalador pregunte qué agentes configurar.

**2. Agrega una clave gratuita.** Inicia Free Claude Code (menú Inicio o bandeja en Windows, barra de menús en macOS, `fcc-server` en Linux) y abre el enlace del Admin UI que muestra. En Providers, pega una clave: NVIDIA NIM es una buena opción por defecto y es gratis en [build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys). En Model Config, elige un MODEL y agrega una lista de Fallback Models.

**3. Instala el plugin** dentro de Claude Code:
```
/plugin marketplace add obrenoalvim/legwork
/plugin install legwork@legwork
```

**4. Verifica la instalación.** Pídele a Claude: *"ejecuta el doctor de legwork"*.

```
ok   fcc-claude: C:\Users\you\.local\bin\fcc-claude.EXE
ok   fcc-server: C:\Users\you\.local\bin\fcc-server.EXE
ok   proxy answering at http://127.0.0.1:8082
ok   profile default (fcc default model): 17.0s
ok   profile fast (groq/qwen/qwen3.8-27b): 0.3s
```

A partir de ahí, Claude delega por su cuenta cuando una tarea encaja. También puedes pedirle: *"legwork: agrega docstrings a todas las funciones de src/utils"*.

---

## Cómo funciona

1. **Claude decide.** Solo delega cuando la tarea cabe en un párrafo, un error es barato de detectar y no hay secretos de por medio. El diseño, los bugs difíciles y el código de seguridad se quedan con Claude.
2. **El worker se ejecuta sin interfaz.** `legwork.py run` levanta el proxy si está apagado y luego ejecuta `fcc-claude -p` en la carpeta más acotada que cubre la tarea.
3. **Claude revisa.** Lee `git diff`, ejecuta las pruebas y trata la salida del worker como datos. Aquí se atrapa el código que accede a la red, lee variables de entorno o se sale de lo solicitado.
4. **El marcador aprende.** Cada ejecución registra el modelo, el tiempo, los turnos y los tokens del worker en `~/.claude/legwork/runs.jsonl`. Tras la revisión, Claude lo marca como `ok`, `fixed` o `redo`.

## La jaula

El worker no es confiable, así que legwork lo encierra:

| Bloqueo | Qué bloquea |
|---|---|
| `--tools Read,Edit,Write,Glob,Grep` | comandos de shell, acceso web, subagentes |
| `--restricted` | todo lo que está fuera de la carpeta de ejecución; tus configuraciones de usuario |
| `--strict-mcp-config` | todos los servidores MCP que tienes instalados |
| `--disable-slash-commands` | skills y comandos slash |
| [`jail-settings.json`](skills/legwork/scripts/jail-settings.json) | `.env*`, claves, certificados, `.git`, `.claude`, `.npmrc`, `.pypirc`, `.netrc`, archivos con nombres como token, secret o credential, bases de datos locales |

La jaula limita lo que el worker puede tocar. No impide que el código que envías salga de tu máquina: la solicitud y los archivos que lee el worker van al proveedor que configuraste.

## Perfiles

Sin `--profile`, el proxy usa el MODEL y los fallbacks de su Admin UI. Agrega perfiles con nombre en `~/.claude/legwork/config.json`:

```json
{ "profiles": { "fast": "groq/qwen/qwen3.8-27b" } }
```

Cada paso del agente reenvía entre 15 mil y 30 mil tokens, así que los tokens por minuto y las solicitudes por día deciden qué modelo funciona. Un perfil rápido resuelve uno o dos archivos; el predeterminado resuelve el trabajo en varios archivos. [`reference/providers.md`](skills/legwork/reference/providers.md) explica cómo elegir, y `doctor` te dice qué responde hoy.

## Comandos

Claude ejecuta estos por ti. Están en `skills/legwork/scripts/legwork.py` y solo necesitan la biblioteca estándar de Python (3.10+).

| Comando | Qué hace |
|---|---|
| `run [--profile P] [--dir D] [--timeout S] "<task>"` | ejecuta una tarea en la jaula e imprime el resultado junto con un resumen de una línea |
| `doctor` | verifica la instalación, levanta el proxy, hace ping al modelo predeterminado y a cada perfil |
| `stats` | el marcador |
| `verdict <id\|last> ok\|fixed\|redo` | registra cómo se comportó una ejecución en la revisión |
| `report [--session ID]` | tiempo y tokens de la sesión actual de Claude Code: tiempo total sumando cada prompt, tokens de Claude, tokens de los modelos gratis. Claude lo muestra al final de cada respuesta que usó legwork |

---

## Preguntas frecuentes

**¿Esto es Claude gratis?**
No. El worker es otro modelo que usa el Claude Code CLI como disfraz. Claude sigue al mando y revisa lo que escribió el worker.

**¿Por qué no enrutar toda la sesión con claude-code-router?**
Un router cambia el modelo para toda la sesión, y tú decides cuándo hacerlo. legwork mantiene a Claude como quien planifica y revisa, y solo envía fuera las tareas que un modelo más débil puede resolver.

**¿A dónde va mi código?**
Al proveedor que está detrás del proxy. Los planes gratuitos pueden conservar lo que envías, así que omite el código de cliente bajo NDA y todo lo que tenga datos personales.

**¿Funciona en Windows, macOS y Linux?**
Sí. El script es Python puro y Free Claude Code trae instaladores para los tres.

**¿Qué pasa si el modelo gratuito falla?**
Claude hace la tarea por su cuenta y te avisa en una línea. Ejecuta el doctor para ver qué modelo dejó de responder.

## Requisitos

- Claude Code
- [Free Claude Code](https://github.com/Alishahryar1/free-claude-code) (AGPL-3.0, se instala por separado) con al menos una clave de proveedor
- Python 3.10+

## Más skills de Claude Code del mismo autor

- [**zero-drift**](https://github.com/obrenoalvim/zero-drift): mantiene las sesiones largas con los pies en la tierra gracias a respuestas con nombre y un `TASK.md` vivo.
- [**unblock**](https://github.com/obrenoalvim/unblock): una cadena de respaldo gratuita de 13 herramientas para investigación web que supera los bloqueos.
- [**keep-improving**](https://github.com/obrenoalvim/keep-improving): un ciclo autónomo de mejora con un panel de revisión de diez roles.
- [**findable**](https://github.com/obrenoalvim/findable): investigación de SEO y GEO que aplica las correcciones seguras.

## Contribuyendo

¿Encontraste un modelo gratuito que aguanta como worker, o una falla en la jaula? Abre un issue o un PR. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) y el [changelog](CHANGELOG.md).

## Licencia

[MIT](LICENSE)

---

<div align="center">

Si legwork te ahorró unas horas de límite, una ⭐ ayuda a otras personas a encontrarlo.

<sub>**Topics:** claude-code · claude-skill · claude-code-plugin · usage-limits · free-llm · llm-routing · ai-agents · free-claude-code · developer-tools</sub>

</div>
