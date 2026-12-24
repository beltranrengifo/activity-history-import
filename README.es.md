# 🏃 Garmin → Strava

[English](README.md)

Sube a Strava tus actividades antiguas de Garmin Connect, para que cuenten en tu histórico y en los Best Efforts. Al conectar las dos cuentas solo se sincroniza lo nuevo; esta herramienta importa el resto desde tu exportación de datos de Garmin.

- **Solo tuyo:** funciona en tu ordenador y con tu propia app de Strava. No hay ningún servidor.
- **Se puede reanudar:** córtalo cuando quieras y vuelve a lanzarlo.
- **Cuidadoso:** descarta lo que no son actividades, evita duplicados y respeta los límites de Strava.

## ⚡ Resumen

1. Pide tus datos a Garmin y deja el zip en `data/garmin_export`.
2. Crea una app en Strava.
3. Desde la carpeta del proyecto:

```bash
./garmin-to-strava scan             # ver qué hay; no sube nada
./garmin-to-strava login            # autorizar la app; solo la primera vez
./garmin-to-strava upload --limit 5 # probar con unas pocas
./garmin-to-strava upload           # subir todo
```

¿Prefieres no escribir comandos? [Úsalo desde Claude Code](#-usarlo-desde-claude-code).

## ✅ Requisitos

- Python 3.9 o superior.
- Suscripción de Strava: la exige para crear una app de su API.
- macOS. En Linux, o en Windows con WSL, debería funcionar, pero no está probado.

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
| `./garmin-to-strava scan` | Cuenta las actividades por año, sin conexión |
| `./garmin-to-strava login` | Autoriza la app en el navegador |
| `./garmin-to-strava upload` | Sube lo que falte |
| `./garmin-to-strava status` | Enseña el progreso guardado |
| `./garmin-to-strava logout` | Borra del llavero los tokens y las credenciales |

Opciones de `scan` y `upload`:

- `--before 2020-01-01`: solo actividades **anteriores** a esa fecha. Útil si desde entonces ya lo tienes todo en Strava, porque cada duplicado gasta peticiones. Sin esta opción se sube todo y Strava descarta los duplicados.
- `--limit 5` (solo `upload`): se para tras ese número de archivos.
- Una carpeta, si la exportación está en otro sitio: `./garmin-to-strava scan ~/otra_carpeta`.

En macOS, evita que el ordenador se duerma en una importación larga. La pantalla puede apagarse, pero no cierres la tapa:

```bash
caffeinate -i ./garmin-to-strava upload
```

## 🤖 Usarlo desde Claude Code

El repo incluye una skill, así que puedes pedir las cosas con tus palabras en vez de escribir comandos:

1. Abre [Claude Code](https://claude.com/claude-code) en la carpeta del proyecto.
2. Escribe `/garmin-to-strava`, o di directamente lo que quieres:

| Tú dices | Ejecuta |
|---|---|
| `/garmin-to-strava` | Un resumen y el siguiente paso |
| «¿Qué hay en mi exportación de Garmin?» | `scan` |
| «Prueba con las 5 primeras» | `upload --limit 5` |
| «Sube solo lo anterior a 2020» | `upload --before 2020-01-01` |
| «¿Cómo va?» | `status` |

- Claude tiene instrucciones de preguntarte antes de subirlo todo y de no pedirte nunca el Client Secret.
- Si escribes las credenciales a mano, haz tú el primer `./garmin-to-strava login` en una terminal.
- Tiene que ejecutarse en tu ordenador. No funciona en el chat de claude.ai ni en sesiones en la nube, que no llegan a tus archivos, tu navegador ni tu llavero.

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
| `No Strava app credentials found` | Ejecuta `./garmin-to-strava login` en una terminal |
| `Could not read ...` | Desbloquea tu gestor de contraseñas y revisa el nombre de la entrada |
| `Not logged in` | Ejecuta `./garmin-to-strava login` |
| `Strava rejected the request` | Repite `login` y revisa tu app en <https://www.strava.com/settings/api> |
| Credenciales mal guardadas | Ejecuta `logout` y después `login` |
| Falta un Best Effort | Puede que el GPS tenga saltos; el tiempo se puede editar en Strava |

## 🔒 Tus datos

- Las actividades van de tu ordenador a Strava, y a ningún otro sitio.
- Los tokens de Strava se guardan en el llavero del sistema.
- La exportación y el progreso se quedan en `data/`, que git ignora.

## 🧪 Desarrollo

```bash
.venv/bin/pytest
```

Los tests usan archivos sintéticos y un servidor local que imita la API de Strava: no hacen falta cuenta, credenciales ni conexión. Lo que hemos aprendido de las dos plataformas está en [docs/garmin-y-strava.md](docs/garmin-y-strava.md).

## 📄 Licencia

[MIT](LICENSE). Proyecto no oficial, sin relación con Garmin ni con Strava.
