# Orbit: Fluxer con la cara de LGM-OS

Orbit (https://orbit.lgm-os.com) es [Fluxer](https://github.com/fluxerapp/fluxer) (AGPL-3.0) sin
modificar, en su propio contenedor. Lo único nuestro va por fuera, en un nginx delante:

| Archivo | Qué hace |
|---|---|
| `compose.yaml` | Fluxer (`fluxer-app`, solo escucha en `127.0.0.1`), el nginx `orbit-estilo` y el túnel de Cloudflare. Las claves van en `fluxer.env` y `tunel.env`, que no están aquí. |
| `estilo.conf` | El nginx: mete `nebula.css` y `lgm-connect.js` en cada página, manda a `https` lo que llega sin cifrar y frena a diez por minuto y conexión las rutas de entrar y de abrir cuenta. |
| `nebula.css` | El tema Nébula: cielo con nebulosa y estrellas, láminas de cristal, canales y botones de la marca, y el movimiento (con «menos movimiento» se queda quieto). |
| `lgm-connect.js` | Los botones de bajar la app llevan a LGM Connect, y la interfaz dice Orbit donde Fluxer se nombra a sí mismo (ni los mensajes ni el crédito a Fluxer Labs se tocan). |

El código de Fluxer es el de su repositorio, en la versión de la imagen de `compose.yaml`.

## Montarlo en el NAS

En la carpeta `~/orbit` del NAS, con `fluxer.env` y `tunel.env` ya puestos:

```sh
mkdir -p estilo && cp estilo.conf nebula.css lgm-connect.js estilo/
docker compose up -d
```

Si venía de un `compose.yaml` sin el nginx, el contenedor viejo de Fluxer tiene el nombre que
ahora lleva `fluxer-app`: `docker rm -f orbit-fluxer` antes del `up` (los datos están en el
volumen `fluxer-data` y no se tocan).

Cambiar solo el tema no reinicia Fluxer: `docker compose restart fluxer`.
