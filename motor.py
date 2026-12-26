"""Motor de descarga actualizable (yt-dlp + yt-dlp-ejs) para TubeSync Mobile.

Igual que el boton "Actualizar Motor" de la version de PC, pero adaptado
al celular: en vez de reemplazar un yt-dlp.exe, se bajan de PyPI los
paquetes de Python puro de yt-dlp (la ultima version, nightly incluida, que
es la que primero trae los arreglos cuando YouTube cambia algo) y de
yt-dlp-ejs (los scripts que resuelven las pruebas de JavaScript de YouTube,
en la version exacta que pide ese yt-dlp), y se descomprimen en una carpeta
PRIVADA de la app (getFilesDir()/motor).

Al arrancar, preparar() pone esa carpeta primera en sys.path ANTES de
"import yt_dlp", asi el motor nuevo tapa al que vino adentro del .apk.
Esto no choca con la politica W^X de Android: son archivos .py que lee el
interprete de Python, no binarios que se ejecuten.

Si el motor bajado no se puede importar (descarga corrupta, version rota),
preparar() lo aparta solo y la app sigue con el motor original del .apk.
"""
import hashlib
import io
import json
import os
import re
import shutil
import ssl
import sys
import traceback
import urllib.request
import zipfile

_PYPI = "https://pypi.org/pypi/{paquete}/json"
_PYPI_VERSION = "https://pypi.org/pypi/{paquete}/{version}/json"
_PAQUETES_PROPIOS = ("yt_dlp", "yt_dlp_ejs")


def carpeta_base():
    try:
        from jnius import autoclass

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        base = activity.getFilesDir().getAbsolutePath()
    except Exception:
        # Modo desarrollo en PC (sin Android)
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_trabajo_dev")
    os.makedirs(base, exist_ok=True)
    return base


def carpeta_motor(base=None):
    return os.path.join(base or carpeta_base(), "motor")


def _olvidar_modulos():
    for nombre in list(sys.modules):
        if nombre.split(".")[0] in _PAQUETES_PROPIOS:
            del sys.modules[nombre]


def preparar(base=None):
    """Llamar ANTES de "import yt_dlp". Devuelve "actualizado" si va a usar
    el motor bajado con el boton, u "original" si usa el del .apk."""
    motor = carpeta_motor(base)
    if not os.path.isfile(os.path.join(motor, "yt_dlp", "__init__.py")):
        return "original"
    sys.path.insert(0, motor)
    try:
        import yt_dlp  # noqa: F401
        from yt_dlp import YoutubeDL  # noqa: F401  (carga la parte pesada)
        return "actualizado"
    except Exception:
        traceback.print_exc()
        sys.path.remove(motor)
        _olvidar_modulos()
        apartar(base, sufijo="_roto")
        return "original"


def apartar(base=None, sufijo="_viejo"):
    """Saca el motor bajado (la app vuelve al original del .apk al reabrirla)."""
    motor = carpeta_motor(base)
    destino = motor + sufijo
    shutil.rmtree(destino, ignore_errors=True)
    if os.path.isdir(motor):
        try:
            os.replace(motor, destino)
        except OSError:
            shutil.rmtree(motor, ignore_errors=True)
    return destino


def version_instalada(base=None):
    try:
        with open(os.path.join(carpeta_motor(base), "VERSION.json"), encoding="utf-8") as f:
            return json.load(f).get("yt-dlp")
    except Exception:
        return None


def _contexto_ssl():
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _bajar(url, timeout=60):
    pedido = urllib.request.Request(url, headers={"User-Agent": "TubeSync-Mobile"})
    with urllib.request.urlopen(pedido, timeout=timeout, context=_contexto_ssl()) as r:
        return r.read()


def _leer_json(url):
    return json.loads(_bajar(url).decode("utf-8"))


def ultima_version(datos_pypi):
    """La version mas nueva de yt-dlp en PyPI (por fecha de subida,
    nightlies incluidas) que tenga un wheel de Python puro."""
    mejor = None
    for version, archivos in (datos_pypi.get("releases") or {}).items():
        for a in archivos:
            if a.get("yanked") or not a.get("filename", "").endswith("-py3-none-any.whl"):
                continue
            subido = a.get("upload_time_iso_8601") or a.get("upload_time") or ""
            if mejor is None or subido > mejor[0]:
                mejor = (subido, version)
    if not mejor:
        raise RuntimeError("PyPI no devolvio ninguna version de yt-dlp")
    return mejor[1]


def misma_version(a, b):
    """yt-dlp dice "2026.12.22.232701" y PyPI "2026.12.22.232701.dev0"."""
    def norma(v):
        return re.sub(r"\.dev\d*$", "", (v or "").strip())
    return bool(a) and norma(a) == norma(b)


def ejs_requerido(requires_dist):
    for r in requires_dist or []:
        m = re.match(r"\s*yt-dlp-ejs\s*==\s*([\w.]+)", r)
        if m:
            return m.group(1)
    return None


def _wheel(paquete, version):
    datos = _leer_json(_PYPI_VERSION.format(paquete=paquete, version=version))
    for a in datos.get("urls") or []:
        if a.get("filename", "").endswith("-py3-none-any.whl"):
            return a["url"], a["digests"]["sha256"], datos["info"].get("requires_dist") or []
    raise RuntimeError(f"PyPI no tiene un paquete instalable de {paquete} {version}")


def _descomprimir(datos, sha256, destino):
    if hashlib.sha256(datos).hexdigest() != sha256:
        raise RuntimeError("la descarga del motor llego danada (no coincide la huella)")
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        for nombre in z.namelist():
            raiz = nombre.split("/")[0]
            if raiz in _PAQUETES_PROPIOS or raiz.endswith(".dist-info"):
                z.extract(nombre, destino)


def actualizar(version_actual, avisar=lambda texto: None, base=None):
    """Baja e instala el motor mas nuevo. Devuelve (hubo_cambio, version).
    Si algo falla, el motor que se estaba usando queda intacto."""
    base = base or carpeta_base()
    avisar("buscando la ultima version...")
    version = ultima_version(_leer_json(_PYPI.format(paquete="yt-dlp")))
    if misma_version(version, version_actual):
        return False, version

    url, sha, requires = _wheel("yt-dlp", version)
    paquetes = [("yt-dlp " + version, url, sha)]
    ejs = ejs_requerido(requires)
    if ejs:
        url_ejs, sha_ejs, _ = _wheel("yt-dlp-ejs", ejs)
        paquetes.append(("yt-dlp-ejs " + ejs, url_ejs, sha_ejs))

    nueva = os.path.join(base, "motor_nuevo")
    shutil.rmtree(nueva, ignore_errors=True)
    os.makedirs(nueva)
    try:
        for nombre, url_p, sha_p in paquetes:
            avisar(f"bajando {nombre}...")
            _descomprimir(_bajar(url_p, timeout=180), sha_p, nueva)
        if not os.path.isfile(os.path.join(nueva, "yt_dlp", "__init__.py")):
            raise RuntimeError("el paquete bajado no trae el motor")
        with open(os.path.join(nueva, "VERSION.json"), "w", encoding="utf-8") as f:
            json.dump({"yt-dlp": version, "yt-dlp-ejs": ejs}, f)
    except Exception:
        shutil.rmtree(nueva, ignore_errors=True)
        raise

    viejo = apartar(base)
    os.replace(nueva, carpeta_motor(base))
    shutil.rmtree(viejo, ignore_errors=True)
    return True, version
