# 🔎 Garmin y Strava: lo que hemos aprendido

Datos comprobados al importar un histórico real en diciembre de 2026. Garmin y Strava pueden cambiarlos.

## Por qué hace falta importar

- Al conectar Garmin con Strava solo se sincronizan las actividades **nuevas**. Lo anterior hay que [exportarlo y subirlo](https://support.strava.com/hc/en-us/articles/216917877-Import-Historical-Data-From-Garmin-Connect).
- También se puede subir a mano desde la web de Strava, en tandas de 15 archivos (25 con suscripción).

## La exportación de Garmin

- Se pide en la [gestión de la cuenta Garmin](https://www.garmin.com/account/datamanagement/), no en la configuración de Garmin Connect.
- Suele tardar unas 48 h, aunque puede llegar a 30 días. El enlace de descarga caduca a los pocos días.
- Las actividades están en `DI_CONNECT/DI-Connect-Uploaded-Files/`, en zips dentro del zip.
- **Casi todos los `.fit` no son actividades**, sino sueño, ajustes y otros datos del reloj. En nuestra exportación eran 19.869, frente a 917 actividades. El tipo está en el mensaje `file_id`, al principio del archivo: `4` es actividad.
- `INREACH/` no son actividades: son tracks, rutas y puntos de los mapas de Garmin Explore. Hay copias de actividades, tracks repetidos y fechas imposibles (años 1 y 2064).
- `DI_CONNECT/DI-Connect-Fitness/*summarizedActivities.json` es el listado de actividades de Garmin. Sirve para comprobar que no falta ninguna.
- Las actividades apuntadas a mano generan archivos de unos 300 bytes, sin datos. Strava los rechaza con `The file is empty`.

## La API de Strava

- **No hay sandbox.** Todo se prueba con una cuenta real.
- Crear una app [exige suscripción](https://developers.strava.com/docs/getting-started/) y un icono; sin él no se ven las credenciales.
- Una app nueva solo admite a su dueño. Se puede ampliar a 10 personas; para más, Strava tiene que revisarla.
- **[Los límites](https://developers.strava.com/docs/rate-limits/) son por app**, no por usuario. Por eso esta herramienta usa la app de cada uno y no es una web.
- Hay dos límites a la vez: el total y el de consultas, que es la mitad. Al importar se agota antes el de consultas.
- Las cabeceras de límites a veces llegan **vacías**.
- El [refresh token cambia](https://developers.strava.com/docs/authentication/) y el anterior deja de valer al momento: hay que guardar siempre el último.
- Strava detecta los duplicados y contesta con el enlace a la actividad que ya existe, en HTML.

## Best Efforts

- Strava los calcula con el GPS de cada carrera y el tiempo total, no el tiempo en movimiento.
- Si el GPS tiene saltos, puede faltar un esfuerzo. El tiempo [se puede editar a mano](https://support.strava.com/hc/en-us/articles/216917127-Troubleshooting-Best-Efforts).

## Nombres y condiciones

- La [política de la API de Strava](https://www.strava.com/legal/api_policy) (4.1) prohíbe usar su marca como nombre de una app o parte de él. Mencionarla en una descripción sí se puede.
- Las [guías de marca de Garmin](https://developer.garmin.com/brand-guidelines/overview/), pensadas para quien usa su API, ponen como ejemplo no aceptable «Garmin speed model».
- Strava (5.3) prohíbe usar los datos de su API con aplicaciones de IA. Por eso la skill solo trabaja con la exportación de Garmin.
- Los datos de Strava no se pueden tener en caché más de 7 días (6.2). Por eso el progreso guarda solo el resultado de cada archivo.
