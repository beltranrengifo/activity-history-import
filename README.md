# 🏃 Garmin → Strava

Sube a Strava las actividades antiguas de Garmin Connect que nunca se sincronizaron, para que cuenten en el histórico y en los Best Efforts.

## ⚡ Resumen

1. Pide tus datos a Garmin y deja el zip en `data/garmin_export`, dentro del proyecto.
2. Crea una app en Strava y guarda sus claves en LastPass.
3. Desde la carpeta del proyecto, ejecuta en este orden:

```bash
./garmin-to-strava scan             # ver qué hay; no sube nada
./garmin-to-strava login            # autorizar la app; solo la primera vez
./garmin-to-strava upload --limit 1 # probar con una actividad
./garmin-to-strava upload           # subir todo; se puede cortar y relanzar
```

Cada paso está explicado abajo.

## ✅ Requisitos

| Qué | Para qué |
|---|---|
| Python 3.9 o superior | Ejecutar el programa |
| Exportación de datos de Garmin | Son las actividades que se suben |
| Suscripción de Strava | Strava la exige para crear una app de su API |
| App de Strava | Da el Client ID y el Client Secret |
| LastPass CLI (`lpass`), opcional | Leer las credenciales sin escribirlas a mano |

## 1️⃣ Pedir los datos a Garmin

Es lo que más tarda: suelen ser unas 48 h, pero puede llegar a 30 días.

1. Entra en <https://www.garmin.com/account/datamanagement/>. Es la web de la cuenta Garmin, no la configuración de Garmin Connect.
2. Pulsa **Export Your Data** → **Request Data Export**.
3. Cuando llegue el email, descarga el zip cuanto antes: el enlace caduca a los pocos días. Si caduca, repite la solicitud.
4. Déjalo en `data/garmin_export`, dentro del proyecto (crea la carpeta si no existe). No hace falta descomprimirlo, y git ignora todo `data/`.

## 2️⃣ Crear la app de Strava

1. Entra en <https://www.strava.com/settings/api>.
2. Rellena el formulario:
   - **Website**: `http://localhost`
   - **Authorization Callback Domain**: `localhost`
3. Sube un icono: Strava no enseña las credenciales sin él.
4. Guarda las credenciales en una entrada de LastPass:
   - usuario: el **Client ID**
   - contraseña: el **Client Secret**

## 3️⃣ Preparar el programa

No hay que instalar nada a mano. Desde la carpeta del proyecto:

```bash
./garmin-to-strava --help
```

- La primera vez instala lo necesario en `.venv`, sin tocar el Python del sistema, y crea `config/local.ini`.
- En `config/local.ini` pon el nombre de la entrada de LastPass (`lastpass_entry`) y, si cambia, la carpeta de la exportación (`export_dir`).
- Si dejas `lastpass_entry` vacío, el programa pide las credenciales por teclado cuando las necesita.

## 4️⃣ Usar

1. **Mirar qué hay**, sin conexión y sin subir nada:

   ```bash
   ./garmin-to-strava scan
   ```

2. **Autorizar la app.** Abre el navegador; acepta el permiso de subir actividades:

   ```bash
   lpass login TU_EMAIL   # si usas LastPass
   ./garmin-to-strava login
   ```

3. **Probar con una sola actividad** y revisarla en Strava:

   ```bash
   ./garmin-to-strava upload --limit 1
   ```

4. **Subir el resto:**

   ```bash
   ./garmin-to-strava upload
   ```

5. **Ver el progreso guardado**, cuando quieras:

   ```bash
   ./garmin-to-strava status
   ```

`scan` y `upload` usan la carpeta `export_dir` de la configuración. Para usar otra, añádela al comando: `./garmin-to-strava scan ~/otra_carpeta`.

### 📅 Filtro por fecha (opcional)

Por defecto se sube **todo** y Strava descarta lo que ya tiene. Con `--before` solo se suben las actividades **anteriores** a una fecha, sin incluir ese día:

```bash
./garmin-to-strava scan --before 2020-01-01     # ver cuántas serían
./garmin-to-strava upload --before 2020-01-01   # subir solo esas
```

- **Cuándo usarlo:** si desde cierta fecha ya lo tienes todo en Strava. Cada duplicado gasta peticiones del límite diario.
- **Cuándo no:** si puede haber huecos posteriores a esa fecha; no se subirían.
- Lo excluido no queda marcado: si luego quitas el filtro, se sube.
- Las actividades sin fecha legible se suben siempre.

> ⚠️ Strava no tiene sandbox: `upload` crea actividades reales en tu cuenta. Antes de la prueba, revisa en Strava la visibilidad por defecto de las actividades nuevas. Para deshacer una subida, borra la actividad en Strava.

## 📋 Resultados

| Resultado | Significado | Siguiente ejecución |
|---|---|---|
| `ok` | Subida | Se salta |
| `duplicate` | Ya estaba en Strava | Se salta |
| `pending` | Strava aún la procesa | Se consulta, sin volver a subirla |
| `error` | Ha fallado | Se reintenta |
| `not_activity` | FIT de otro tipo (sueño, ajustes…) | No se sube |
| `excluded_folder` | En una carpeta ignorada (`exclude_folders` en la configuración) | No se sube |
| `out_of_range` | Fuera de `--before` | No se sube |
| `already_done` | Terminada en otra ejecución | Se salta |

Por defecto se ignora `INREACH`: son tracks y rutas de los mapas de Garmin Explore, muchas veces copias de actividades que ya están en FIT.

Si no se puede leer el tipo o la fecha de un archivo, se sube igualmente y decide Strava.

## ⏱️ Límites de Strava

| Límite por defecto | Cada 15 min | Al día |
|---|---|---|
| Total | 200 | 2.000 |
| Consultas (todo menos subir) | 100 | 1.000 |

- Cada archivo gasta al menos una subida y una consulta: como mucho, unos 1.000 al día.
- Al llegar al límite de 15 minutos, el programa espera solo.
- Al llegar al diario, se para. Se reinicia a medianoche UTC: relanza el mismo comando.
- Puedes cortar con `Ctrl+C` cuando quieras; el progreso queda guardado.

## 🔒 Dónde se guarda cada cosa

| Dato | Sitio |
|---|---|
| Client ID y Client Secret | LastPass; el programa no los guarda |
| Tokens de Strava | Llavero de macOS, entrada `garmin-to-strava` |
| Exportación de Garmin | `data/garmin_export`, no versionada |
| Progreso | `data/upload_state.json`, no versionado |
| Valores comunes | `config/settings.ini` |
| Valores de este Mac | `config/local.ini`, no versionado |

## 🧪 Tests

```bash
.venv/bin/pytest
```

- Usan archivos sintéticos y un servidor local que imita la API de Strava.
- No necesitan cuenta, credenciales ni conexión.

## 🆘 Si algo falla

| Mensaje | Qué hacer |
|---|---|
| `no such file or directory: ./garmin-to-strava` | Entra antes en la carpeta del proyecto |
| `Export folder not found` | Crea `data/garmin_export` y deja dentro el zip de Garmin |
| `Could not read the LastPass entry` | Ejecuta `lpass login` y revisa el nombre de la entrada |
| `Not logged in` | Ejecuta `./garmin-to-strava login` |
| `Strava rejected the request` | Repite `login` y revisa la app en <https://www.strava.com/settings/api> |
| `Strava daily limit reached` | Relanza el mismo comando al día siguiente |

## 🏅 Comprobar los récords

1. Mira los Best Efforts en Strava cuando termine la importación.
2. Si falta un 10k antiguo, puede que su GPS tenga saltos: el tiempo se puede editar a mano en la actividad.
