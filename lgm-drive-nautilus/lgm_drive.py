# SPDX-License-Identifier: MIT
#
# Copyright (c) 2026 LGM-OS
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software
# and associated documentation files (the "Software"), to deal in the Software without
# restriction, including without limitation the rights to use, copy, modify, merge, publish,
# distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or
# substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
# BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
# DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""LGM Drive en Nautilus: el emblema de cada archivo de una carpeta que LGM Connect sincroniza.

LGM Connect deja en `~/.local/share/lgm-drive/estado.json` cómo va cada carpeta
(`{"v": 1, "carpetas": [{"local": "/home/ana/Documentos", "estado": "al_dia"}]}`, y en `fallos`
las rutas que no pudo sincronizar) y esta extensión solo lo lee: no habla con el NAS ni con
Connect, y sin ese archivo no pinta nada. A la raíz de cada carpeta le pone además el logo de
LGM Drive (`lgm-drive.png`, junto al estado) como icono, y se lo quita cuando deja de serlo.

Se instala copiándola a `~/.local/share/nautilus-python/extensions/` (hace falta el paquete
`python3-nautilus`) y reiniciando Nautilus con `nautilus -q`.
"""
import json
import os
from collections import OrderedDict
from urllib.parse import unquote, urlparse

VERSION_DEL_ESTADO = 1

#: Lo que Connect dice de una carpeta y el emblema del tema de iconos con que se pinta. Lo que no
#: está aquí (en pausa, esperando a enchufarse, sin estrenar) va sin emblema: no hay nada que mirar.
EMBLEMAS = {
    "al_dia": "emblem-default",
    "sincronizando": "emblem-synchronizing",
    "parado": "emblem-important",
}


def ruta_del_estado(entorno, casa):
    """Donde Connect deja el estado: los datos de la cuenta, como manda XDG."""
    datos = entorno.get("XDG_DATA_HOME") or ""
    if not datos.startswith("/"):
        datos = casa.rstrip("/") + "/.local/share"
    return datos.rstrip("/") + "/lgm-drive/estado.json"


def ruta_del_icono(entorno, casa):
    """El logo de LGM Drive que Connect deja junto al estado, para la carpeta de cada raíz."""
    return ruta_del_estado(entorno, casa).rsplit("/", 1)[0] + "/lgm-drive.png"


def leer_estado(archivo):
    """Las carpetas del archivo de estado; vacío si falta, está roto o es de otra versión."""
    try:
        with open(archivo, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(datos, dict) or datos.get("v") != VERSION_DEL_ESTADO:
        return []
    carpetas = datos.get("carpetas")
    if not isinstance(carpetas, list):
        return []
    return [c for c in carpetas
            if isinstance(c, dict) and isinstance(c.get("local"), str) and c["local"]
            and isinstance(c.get("estado"), str)]


def carpeta_de(ruta, carpetas):
    """La carpeta sincronizada que contiene `ruta` (la más de dentro), o None."""
    mejor = None
    for carpeta in carpetas:
        raiz = carpeta["local"].rstrip("/")
        if not raiz or not (ruta == raiz or ruta.startswith(raiz + "/")):
            continue
        if mejor is None or len(raiz) > len(mejor["local"].rstrip("/")):
            mejor = carpeta
    return mejor


def icono_nuevo(ruta, es_carpeta, carpetas, nuestro, actual):
    """El `metadata::custom-icon` que toca poner a `ruta`: `nuestro` en la raíz de una carpeta
    sincronizada, "" para quitárselo a la que dejó de serlo, o None si se deja como está.
    Solo se quita el nuestro: un icono que puso el usuario a mano es suyo."""
    if not nuestro or not es_carpeta:
        return None
    raiz = any(ruta == c["local"].rstrip("/") for c in carpetas)
    if raiz:
        return None if actual == nuestro else nuestro
    return "" if actual == nuestro else None


def emblema_de(ruta, carpetas):
    """El emblema de `ruta`, o None si no es de una carpeta sincronizada o no hay nada que decir."""
    carpeta = carpeta_de(ruta, carpetas)
    return EMBLEMAS.get(carpeta["estado"]) if carpeta else None


def es_temporal(ruta):
    """Lo que la sincronización escribe a medias o para sí misma: no es un archivo del usuario."""
    nombre = ruta.rsplit("/", 1)[-1]
    interna = nombre == ".lgm-drive" or "/.lgm-drive/" in ruta
    return nombre.endswith(".partial") or ".rclone" in nombre or nombre.startswith(".lgm-bajando-") or interna


def falla(ruta, carpeta):
    """¿Es `ruta` una de las que Connect no pudo sincronizar en su última pasada, o una carpeta
    que lleva alguna dentro? Si no, el fallo no se vería hasta entrar en su carpeta."""
    fallos = carpeta.get("fallos")
    if not isinstance(fallos, list):
        return False
    relativa = ruta[len(carpeta["local"].rstrip("/")) + 1:]
    dentro = relativa + "/" if relativa else ""
    return any(isinstance(f, str) and f and (f == relativa or f.startswith(dentro)) for f in fallos)


def emblema_de_archivo(ruta, carpetas, cambiado, es_carpeta=False):
    """El emblema de un archivo; `cambiado` es `cuando_cambio(ruta)`, en segundos."""
    if es_temporal(ruta):
        return None
    carpeta = carpeta_de(ruta, carpetas)
    if carpeta is None:
        return None
    if falla(ruta, carpeta):
        return EMBLEMAS["parado"]
    emblema = EMBLEMAS.get(carpeta["estado"])
    if emblema != EMBLEMAS["al_dia"] or es_carpeta:
        return emblema
    # «desde» es cuándo EMPEZÓ la última pasada buena; lo tocado entonces o después, o lo que
    # no se sabe cuándo cambió, aún puede no estar en el NAS: en la duda, pendiente.
    desde = carpeta.get("desde")
    if not isinstance(desde, int) or isinstance(desde, bool) or cambiado is None or cambiado >= desde:
        return EMBLEMAS["sincronizando"]
    return emblema


def cuando_cambio(ruta):
    """El último cambio del archivo, en segundos: el contenido o su llegada a la carpeta. Un
    archivo copiado conserva su fecha vieja, pero su ctime es la de cuando llegó."""
    try:
        datos = os.stat(ruta)
    except OSError:
        return None
    return max(datos.st_mtime, datos.st_ctime)


def ruta_de_la_uri(uri):
    """La ruta de un archivo de este equipo; None si es de otro sitio (red, papelera)."""
    partes = urlparse(uri or "")
    if partes.scheme != "file" or partes.netloc not in ("", "localhost"):
        return None
    return unquote(partes.path) or None


class Estado:
    """El archivo de estado, leído una vez por cambio: Nautilus pregunta por cada archivo."""

    def __init__(self, archivo):
        self.archivo = archivo
        self._visto = None
        self._carpetas = []

    def carpetas(self):
        try:
            marca = os.stat(self.archivo).st_mtime_ns
        except OSError:
            marca = None
        if marca != self._visto:
            self._visto = marca
            self._carpetas = leer_estado(self.archivo) if marca is not None else []
        return self._carpetas


class Vigia:
    """Las direcciones de lo ya pintado, para pedir a Nautilus que lo repinte cuando cambia el
    estado. Direcciones y no los objetos de Nautilus: guardarlos los mantendría vivos."""

    def __init__(self, archivo, tope=5000):
        self.archivo = archivo
        self.tope = tope
        self._pintados = OrderedDict()
        self._visto = self._marca()

    def _marca(self):
        try:
            return os.stat(self.archivo).st_mtime_ns
        except OSError:
            return None

    def apuntar(self, uri):
        self._pintados.pop(uri, None)
        self._pintados[uri] = True
        while len(self._pintados) > self.tope:
            self._pintados.popitem(last=False)

    def que_refrescar(self):
        marca = self._marca()
        if marca == self._visto:
            return []
        self._visto = marca
        return list(self._pintados)


def repintar(vigia, invalidar):
    """Pide repintar lo que haga falta; un fallo con un archivo no para los demás ni el reloj."""
    try:
        uris = vigia.que_refrescar()
    except Exception:  # noqa: BLE001 - un error aquí no puede apagar el repintado para siempre
        return True
    for uri in uris:
        try:
            invalidar(uri)
        except Exception:  # noqa: BLE001 - ese archivo se queda como estaba; los demás siguen
            continue
    return True


ATRIBUTO_DEL_ICONO = "metadata::custom-icon"

try:
    from gi.repository import Gio, GLib, GObject, Nautilus
except (ImportError, ValueError):       # fuera de Nautilus (las pruebas): solo las funciones
    Nautilus = None

if Nautilus is not None:
    class LgmDrive(GObject.GObject, Nautilus.InfoProvider):
        def __init__(self):
            super().__init__()
            casa = os.path.expanduser("~")
            archivo = ruta_del_estado(os.environ, casa)
            self._estado = Estado(archivo)
            self._vigia = Vigia(archivo)
            self._icono = ruta_del_icono(os.environ, casa)
            GLib.timeout_add_seconds(3, self._repintar)

        def _repintar(self):
            return repintar(self._vigia, _invalidar)

        def _poner_icono(self, uri, ruta, carpetas):
            nuestro = Gio.File.new_for_path(self._icono).get_uri() if os.path.isfile(self._icono) else None
            sin_seguir = Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS
            try:
                carpeta = Gio.File.new_for_uri(uri)
                actual = carpeta.query_info(ATRIBUTO_DEL_ICONO, sin_seguir, None).get_attribute_string(
                    ATRIBUTO_DEL_ICONO)
                nuevo = icono_nuevo(ruta, True, carpetas, nuestro, actual)
                if nuevo:
                    carpeta.set_attribute_string(ATRIBUTO_DEL_ICONO, nuevo, sin_seguir, None)
                elif nuevo == "":
                    carpeta.set_attribute(ATRIBUTO_DEL_ICONO, Gio.FileAttributeType.INVALID, None, sin_seguir, None)
            except GLib.Error:  # sin metadatos (otro sistema de archivos): la carpeta se queda como estaba
                return

        def update_file_info(self, file):
            uri = file.get_uri()
            ruta = ruta_de_la_uri(uri)
            carpetas = self._estado.carpetas() if ruta else []
            if ruta and file.is_directory():
                self._poner_icono(uri, ruta, carpetas)
            if not ruta or carpeta_de(ruta, carpetas) is None:
                return Nautilus.OperationResult.COMPLETE
            emblema = emblema_de_archivo(ruta, carpetas, cuando_cambio(ruta), file.is_directory())
            if emblema:
                file.add_emblem(emblema)
            self._vigia.apuntar(uri)
            return Nautilus.OperationResult.COMPLETE

    def _invalidar(uri):
        Nautilus.FileInfo.create_for_uri(uri).invalidate_extension_info()
