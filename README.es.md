# 🏃 Activity History Import

[![CI](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml/badge.svg)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/beltranrengifo/activity-history-import/badges/tests.json)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/beltranrengifo/activity-history-import/badges/coverage.json)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/beltranrengifo/activity-history-import)](https://github.com/beltranrengifo/activity-history-import/releases)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[English](README.md)

Sube a Strava tus actividades antiguas de Garmin Connect, para que cuenten en tu histórico y en los Best Efforts. Al conectar las dos cuentas solo se sincroniza lo nuevo; esta herramienta importa el resto desde tu exportación de datos de Garmin.

- **Solo tuyo:** funciona en tu ordenador y con tu propia app de Strava. No hay ningún servidor.
- **Se puede reanudar:** córtalo cuando quieras y vuelve a lanzarlo.
- **Cuidadoso:** descarta lo que no son actividades, evita duplicados y respeta los límites de Strava.

## ⚡ Empezar

```bash
git clone https://github.com/beltranrengifo/activity-history-import.git
cd activity-history-import
./activity-history-import setup
```

`setup` te guía paso a paso (en inglés):

1. Abre la página de Garmin para pedir tus datos, o añade el zip si ya lo tienes.
2. Te ayuda a crear tu app de Strava y la autoriza.
3. Sube 5 actividades de prueba y, si te convence el resultado, las demás.

Instala lo que necesita dentro de la carpeta del proyecto, pregunta antes de subir nada y puedes cortarlo y volver a lanzarlo cuando quieras. Los pasos de abajo explican cada parte, por si prefieres hacerlo a mano.

## ✅ Requisitos

- Python 3.9 o superior.
- Suscripción de Strava: la exige para crear una app de su API.
- macOS. En Linux, o en Windows con WSL, debería funcionar, pero aún no está probado.
- En Linux hace falta un llavero, como GNOME Keyring, para guardar los tokens.

## 1️⃣ Pedir los datos a Garmin

1. Entra en <https://www.garmin.com/account/datamanagement/>. Es la web de tu cuenta Garmin, no la configuración de Garmin Connect.
2. Pulsa **Export Your Data** → **Request Data Export**.
3. Espera el email: suele tardar unas 48 h, aunque puede llegar a 30 días. Descarga el zip cuanto antes, porque el enlace caduca a los pocos días.
4. Déjalo en `data/garmin_export`, dentro del proyecto (crea la carpeta si no existe). No lo descomprimas. Git ignora todo `data/`.

## 2️⃣ Crear tu app de Strava

1. Entra en <https://www.strava.com/settings/api>.
2. Rellena el formulario:
   - **Website**: `http://localhost`
   - **Authorization Callback Domain**: `localhost`
3. Sube cualquier imagen cuadrada como icono: sin él, Strava no enseña las credenciales.
4. Necesitarás el **Client ID** y el **Client Secret**.

## 3️⃣ Elegir dónde guardar las credenciales

No hace falta configurar nada: `login` las pide una vez y las guarda en el llavero del sistema. Si prefieres otra forma, se buscan en este orden:

| Opción | Cómo |
|---|---|
| Variables de entorno | `STRAVA_CLIENT_ID` y `STRAVA_CLIENT_SECRET` |
| Cualquier gestor de contraseñas | `client_id_command` y `client_secret_command` en `config/local.ini` |
| LastPass | `lastpass_entry` en `config/local.ini`: Client ID como usuario y Client Secret como contraseña |
| Llavero del sistema | Por defecto: escríbelas al hacer `login` |

Por ejemplo, con 1Password:

```ini
[credentials]
client_id_command = op read "op://Private/Strava API/username"
client_secret_command = op read "op://Private/Strava API/password"
```

`config/local.ini` se crea en la primera ejecución y git lo ignora. No escribas nunca el Client Secret en él.

## 4️⃣ Subir

> ⚠️ Strava no tiene sandbox: `upload` crea actividades reales con tu visibilidad por defecto, y no se pueden deshacer en bloque. Revisa ese ajuste en Strava y prueba antes con `--limit 5`.

| Comando | Qué hace |
|---|---|
| `./activity-history-import setup` | Te guía por todo el proceso |
| `./activity-history-import scan` | Cuenta las actividades por año, sin conexión |
| `./activity-history-import login` | Autoriza la app en el navegador |
| `./activity-history-import upload` | Sube lo que falte |
| `./activity-history-import status` | Enseña el progreso guardado |
| `./activity-history-import logout` | Borra del llavero los tokens y las credenciales |

Opciones de `scan` y `upload`:

- `--before 2020-01-01`: solo actividades **anteriores** a esa fecha. Útil si desde entonces ya lo tienes todo en Strava, porque cada duplicado gasta peticiones. Sin esta opción se sube todo y Strava descarta los duplicados.
- `--limit 5` (solo `upload`): se para tras ese número de archivos.
- Una carpeta, si la exportación está en otro sitio: `./activity-history-import scan ~/otra_carpeta`.

En macOS, el ordenador no se duerme durante la importación. La pantalla puede apagarse, pero no cierres la tapa.

## 🤖 Preguntar a Claude Code

El repo incluye una skill opcional que te ayuda con tus palabras. Abre [Claude Code](https://claude.com/claude-code) en la carpeta del proyecto y escribe `/activity-history-import`, o pregunta:

- «¿Qué hay en mi exportación de Garmin?»
- «Solo quiero lo anterior a 2020»
- «¿Qué significa este error?»

Analiza tu exportación, que no sale de tu ordenador salvo el resumen que lee Claude, y te da el comando exacto. **El login y la subida los lanzas tú en una terminal**: la política de la API de Strava prohíbe usar sus datos con aplicaciones de IA, así que la skill tiene instrucciones de no tocarlos.

## 📋 Resultados

| Resultado | Significado | Siguiente ejecución |
|---|---|---|
| `ok` | Subida | Se salta |
| `duplicate` | Ya estaba en Strava | Se salta |
| `pending` | Strava aún la procesa | Se vuelve a consultar |
| `error` | Ha fallado | Se reintenta |
| `not_activity` | Sueño, ajustes y otros archivos del reloj | No se sube |
| `excluded_folder` | En una carpeta ignorada (`exclude_folders`) | No se sube |
| `out_of_range` | Fuera de `--before` | No se sube |
| `already_done` | Terminada en otra ejecución | Se salta |

- `INREACH` se ignora por defecto: son datos de los mapas de Garmin Explore, muchas veces copias de actividades.
- `The file is empty` significa que no hay nada que subir; suele ser una actividad apuntada a mano en Garmin.

## ⏱️ Límites

| Por defecto en Strava | Cada 15 min | Al día |
|---|---|---|
| Total | 200 | 2.000 |
| Consultas (todo menos subir) | 100 | 1.000 |

- Calcula unas 95 actividades cada 15 minutos y algo menos de 1.000 al día.
- Al llegar al límite de 15 minutos, espera solo.
- Al llegar al diario, se para. Relanza el mismo comando después de la medianoche UTC.

## 🆘 Si algo falla

| Mensaje | Qué hacer |
|---|---|
| `Export folder not found` | Crea `data/garmin_export` y deja dentro el zip de Garmin |
| `No Strava app credentials found` | Ejecuta `./activity-history-import login` en una terminal |
| `Could not read ...` | Desbloquea tu gestor de contraseñas y revisa el nombre de la entrada |
| `Not logged in` | Ejecuta `./activity-history-import login` |
| `Strava rejected the request` | Repite `login` y revisa tu app en <https://www.strava.com/settings/api> |
| `The system keychain is not available` | Desbloquéalo o, en Linux, instala uno como GNOME Keyring |
| Credenciales mal guardadas | Ejecuta `logout` y después `login` |
| Falta un Best Effort | Puede que el GPS tenga saltos; el tiempo se puede editar en Strava |

## 🔒 Tus datos

- Las actividades van de tu ordenador a Strava, y a ningún otro sitio.
- Los tokens de Strava se guardan en el llavero del sistema.
- De lo que contesta Strava solo se guarda el resultado de cada archivo, para poder reanudar.
- La exportación y el progreso se quedan en `data/`, que git ignora.

## ⚖️ Aspectos legales

- Proyecto no oficial, sin relación con Garmin ni con Strava, que tampoco lo avalan ni patrocinan. Sus nombres son marcas de sus dueños y aquí solo se usan para describir qué hace la herramienta.
- Usas tu propia app de Strava, así que aceptas el [acuerdo de su API](https://www.strava.com/legal/api) y su [política](https://www.strava.com/legal/api_policy). No compartas nunca tu Client Secret ni pongas la palabra Strava en el nombre de tu app.
- Sube solo tus propias actividades.
- Esto no es asesoramiento legal.

## 🧪 Desarrollo

Mira [CONTRIBUTING.md](CONTRIBUTING.md) y el [historial de cambios](CHANGELOG.md), ambos en inglés. Lo que hemos aprendido de las dos plataformas está en [docs/garmin-y-strava.md](docs/garmin-y-strava.md).

## 📄 Licencia

[MIT](LICENSE)
