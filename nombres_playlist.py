"""Nombres de archivo con el formato que lee la subida automatica de PLAYLIST.

    Remixer - Artista - Tema (Version)     (remix)
    Artista - Tema (Version)               (sin remixer, ej. "En Vivo")
    Artista - Tema                         (original: sin parentesis ni "Original Mix")

Es una copia en Python de la logica del HTML "Renombrar temas para PLAYLIST"
(funciones proponer / armarNombre / leerNombreArchivo de su bloque "Nucleo"),
para que la app y el HTML propongan el MISMO nombre para el mismo tema. Lo
unico que se agrega aca es la parte propia de YouTube: limpiar el titulo del
video (emojis, hashtags, "| Video Oficial", etc.) y usar el canal como
artista cuando el titulo no lo trae.

Este modulo NO importa Kivy ni nada de Android: se puede probar en la PC con
`python3 -m unittest test_nombres_playlist`.
"""

import re
import unicodedata

# ---------------------------------------------------------------- servidor --
# Igual que el servidor de PLAYLIST (app/claves.py) y que el HTML.
SEP_RE = re.compile(r"\s+[-\u2013\u2014]\s+")
VERSION_FINAL = re.compile(r"^(.*\S)\s*\(([^()]+)\)\s*$")
EXT_RE = re.compile(r"\.[A-Za-z0-9]{2,5}$")


def sin_tildes(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c))


def limpiar(t):
    if not t:
        return ""
    s = sin_tildes(t).lower()
    s = re.sub(r"\b(featuring|feat|ft)\b\.?", " feat ", s)
    s = re.sub(r"[^0-9a-z]+", " ", s)
    return " ".join(s.split())


def unir_espacios(t):
    return " ".join((t or "").split())


def armar_titulo(tema, version):
    tema = unir_espacios(tema)
    v = unir_espacios(version).strip()
    if v.startswith("(") and v.endswith(")"):
        v = v[1:-1].strip()
    return f"{tema} ({v})" if v else tema


def leer_nombre_archivo(nombre):
    """Lo que la subida automatica va a entender de este nombre (None = fuera de formato)."""
    base = EXT_RE.sub("", nombre or "").strip()
    partes = [p.strip() for p in SEP_RE.split(base)]
    if any(not p for p in partes):
        return None
    remixer, version = None, None
    if len(partes) == 4:
        remixer, artista, tema, version = partes
    elif len(partes) == 3:
        if VERSION_FINAL.match(partes[2]):
            remixer, artista, tema = partes
        else:
            artista, tema, version = partes
    elif len(partes) == 2:
        artista, tema = partes
    else:
        return None
    if not limpiar(artista) or not limpiar(tema):
        return None
    return {
        "remixer": unir_espacios(remixer) if remixer else None,
        "artista": unir_espacios(artista),
        "titulo": armar_titulo(tema, version),
    }


# ------------------------------------------------------------- propuesta --
BASURA = re.compile(
    r"^(?:official\s*(?:music\s*)?(?:video|audio|visualizer|lyric\s*video)|video\s*(?:oficial|clip|lyric)"
    r"|videoclip(?:\s*oficial)?|clip\s*oficial|audio(?:\s*oficial)?|lyrics?(?:\s*video)?|letra|con\s*letra"
    r"|visualizer|visualizador|hd|hq|4k|full\s*hd|720p|1080p|oficial|official|explicit|clean|audio\s*official"
    r"|prod\.?\s.*|videoclip\s*official)$",
    re.IGNORECASE,
)
PALABRAS_VERSION = set((
    "remix rmx edit mix extended ext cachengue cuarteto cumbia rkt guaracha aleteo mashup megamix bootleg "
    "rework version vers radio club intro outro acapella instrumental dub vip live vivo directo acustico acoustic unplugged "
    "remaster remastered remasterizado remasterizada remasterized perreo funk tech house reggaeton trap flip short sped up slowed "
    "session sessions enganchado enganchados medley cover tribute homenaje original zamba chacarera vals recitado demo "
    "tecnocumbia turreo aleteo dembow dance electro electronic techno deep afro tribal moombahton"
).split())
CIERRA_REMIX = set("remix rmx edit bootleg rework mashup flip cachengue vip dub mix".split())
EMPIEZA_VERSION = set(
    "en live remix rmx extended radio club cuarteto cumbia remaster remastered remasterizado album original acustico acoustic short".split()
)

_LETRA = r"[^\W\d_]"


def nombre_propio(t):
    """Cada palabra con la primera letra en mayuscula y el resto en minuscula
    (igual que el HTML: "DJ" queda "Dj", "Q'va" queda "Q'va")."""
    s = (t or "").lower()
    s = re.sub(r"(^|[\s(\[{\u29f8\-,&\"'.])(" + _LETRA + ")", lambda m: m.group(1) + m.group(2).upper(), s)
    s = re.sub(r"(" + _LETRA + r")'([^\W\d_])", lambda m: m.group(1) + "'" + m.group(2).lower(), s)
    return s


def _norm(w):
    return re.sub(r"[^0-9a-z]", "", sin_tildes(w or "").lower())


def partir_version(contenido):
    """Separa "DJ Santy Cachengue" en remixer "DJ Santy" y version "Cachengue"."""
    c = unir_espacios(contenido)
    m = re.match(r"^(.*?(?:remix|rmx|edit|mix|version|versión|bootleg|rework|cachengue))\s+(?:by|de|por)\s+(.+)$", c, re.I)
    if m:
        return m.group(2), m.group(1)
    m = re.match(r"^(?:prod\.?|producido por|remixed by|remix by)\s+(.+)$", c, re.I)
    if m:
        return m.group(1), "Remix"
    palabras = c.split(" ")
    ultima = _norm(palabras[-1])
    if len(palabras) >= 2 and ultima in CIERRA_REMIX and _norm(palabras[0]) not in EMPIEZA_VERSION:
        i = len(palabras) - 1
        while i > 0 and _norm(palabras[i - 1]) in PALABRAS_VERSION:
            i -= 1
        if i > 0:
            return " ".join(palabras[:i]), " ".join(palabras[i:])
    return None, c


def sacar_grupos_finales(titulo):
    """Saca los parentesis/corchetes del final: "Tema (En Vivo) [DJ X Remix]"."""
    grupos = []
    t = titulo.strip()
    while True:
        m = re.search(r"\s*[\(\[\{]([^\(\)\[\]\{\}]*)[\)\]\}]\s*$", t)
        if not m or m.start() == 0:
            break
        grupos.insert(0, m.group(1).strip())
        t = t[: m.start()].strip()
    return t, grupos


def limpiar_parte(t):
    s = unicodedata.normalize("NFC", t or "")
    s = re.sub(r"[\x00-\x1f]", " ", s)
    s = SEP_RE.sub(" ", s)  # el separador esta reservado
    s = re.sub(r"^[-\u2013\u2014]\s*|\s*[-\u2013\u2014]$", "", s)
    s = s.replace("/", "\u29f8").replace("\\", "\u29f9")
    s = s.replace(":", " ")
    s = re.sub(r"[*?¿<>|]", "", s).replace('"', "'")
    s = unir_espacios(s)
    s = re.sub(r"[.\s]+$", "", s)  # Windows no acepta punto final
    return s


def separar_feat(texto):
    feat = []

    def _guardar(m):
        feat.append(m.group(1).strip())
        return ""

    t = re.sub(r"\s*[\(\[]\s*(?:feat|ft|featuring|con|with)\.?\s+([^\)\]]+)[\)\]]", _guardar, texto or "", flags=re.I)
    t = re.sub(r"\s+(?:feat|ft|featuring)\.?\s+(.+)$", _guardar, t, flags=re.I)
    return t.strip(), feat


def unir_artistas(lista):
    vistos, out = set(), []
    for a in lista:
        for p in re.split(r"\s*[;/]\s*|\s*,\s*", a or ""):
            k = limpiar(p)
            if k and k not in vistos:
                vistos.add(k)
                out.append(p.strip())
    return ", ".join(out)


def _es_version_suelta(parte):
    # "Quevedo (Turreo Edit)" no es una version suelta: es un tema con su version
    palabras = sacar_grupos_finales(parte or "")[0].split()
    return bool(palabras) and _norm(palabras[-1]) in PALABRAS_VERSION


def proponer(titulo, artista="", remixer=""):
    """Partes propuestas (remixer, artista, tema, version) + avisos, a partir
    de un titulo y (si se conoce) el artista. Mismo algoritmo que el HTML."""
    avisos = []
    titulo = unir_espacios(titulo)
    artista = unir_espacios(artista)
    remixer = unir_espacios(remixer)

    # "Tema - DJ X Remix" / "Tema - Extended Mix": la ultima parte va como version
    partes = SEP_RE.split(titulo) if titulo else []
    version_suelta = ""
    if len(partes) >= 3 or (len(partes) == 2 and artista):
        if _es_version_suelta(partes[-1]):
            version_suelta = partes.pop()
    # "Artista - Tema" dentro del titulo
    if len(partes) >= 2:
        if not artista:
            artista = partes.pop(0)
        elif limpiar(partes[0]) == limpiar(artista):
            partes.pop(0)
    titulo = " ".join(partes) + (f" ({version_suelta})" if version_suelta else "")

    # feat. va al artista
    titulo, feat_t = separar_feat(titulo)
    artista_solo, feat_a = separar_feat(artista)
    artista = unir_artistas([artista_solo, *feat_a, *feat_t])

    # Grupos del final: basura, version y remixer
    titulo, grupos = sacar_grupos_finales(titulo)
    versiones = []
    for grupo in grupos:
        if not grupo or BASURA.match(grupo):
            continue
        if re.match(r"^original(\s+(mix|version|versi[oó]n))?$", grupo, re.I):
            continue
        rmx, ver = partir_version(grupo)
        if rmx and not remixer:
            remixer = rmx
        if ver:
            versiones.append(ver)
    version = " ".join(versiones)

    if remixer and limpiar(remixer) == limpiar(artista):
        avisos.append("El remixer y el artista quedaron iguales: revisá.")
    if remixer and not version:
        version = "Remix"
        avisos.append('Había remixer sin versión: se puso "Remix".')

    return {
        "remixer": nombre_propio(limpiar_parte(remixer)),
        "artista": nombre_propio(limpiar_parte(artista)),
        "tema": nombre_propio(limpiar_parte(titulo)),
        "version": nombre_propio(limpiar_parte(version)),
        "avisos": avisos,
    }


def armar_nombre(p):
    """(nombre_sin_extension, titulo_id3, errores) a partir de las partes.

    El artista original es opcional cuando hay remixer (pedido de Edgar,
    21/12/2026): el nombre queda "Remixer - Tema (Version)", que la subida
    de PLAYLIST lee como artista = el remixer. Con remixer y artista pero
    sin version, se usa "Remix" (sin version, "Remixer - Artista - Tema"
    se leeria como "Artista - Tema - Version")."""
    remixer = nombre_propio(limpiar_parte(p.get("remixer")))
    artista = nombre_propio(limpiar_parte(p.get("artista")))
    tema = nombre_propio(limpiar_parte(p.get("tema")))
    version = nombre_propio(" ".join(re.sub(r"[()\[\]]", " ", limpiar_parte(p.get("version"))).split()))
    errores = []
    if not artista and not remixer:
        errores.append("Falta el artista (o el remixer).")
    if not tema:
        errores.append("Falta el tema.")
    if remixer and artista and not version:
        version = "Remix"
    tema_v = f"{tema} ({version})" if version else tema
    if remixer and artista:
        partes = [remixer, artista, tema_v]
    else:
        partes = [artista or remixer, tema_v]
    nombre = " - ".join(partes)
    if not errores and leer_nombre_archivo(nombre) is None:
        errores.append("PLAYLIST no lo va a poder leer.")
    if len(nombre) > 200:
        errores.append("Nombre demasiado largo.")
    return nombre, tema_v, errores


def avisos_nombre(p):
    """Avisos (no errores) para mostrar en la ventana de revision."""
    remixer = limpiar_parte(p.get("remixer"))
    artista = limpiar_parte(p.get("artista"))
    version = limpiar_parte(p.get("version"))
    avisos = []
    if remixer and not artista:
        avisos.append("Sin artista original: PLAYLIST va a tomar al remixer como artista.")
    elif remixer and not version:
        avisos.append('Sin versión: se usa "Remix".')
    return avisos


# ------------------------------------------------------- parte de YouTube --
_SEPARADORES_YT = re.compile(r"\s+(?:\||\u2016|\u2502|\u2503|\u2551|//|\\\\)\s+")
_BASURA_SUELTA_FINAL = re.compile(
    r"\s+(?:official\s*(?:music\s*)?(?:video|audio|visualizer)|video\s*oficial|videoclip(?:\s*oficial)?"
    r"|audio\s*oficial|clip\s*oficial|lyric\s*video|con\s*letra)\s*$",
    re.I,
)
_CANAL_SUFIJOS = re.compile(
    r"(?:\s*-\s*topic|vevo|\s+(?:official|oficial)(?:\s+(?:channel|canal))?|\s+(?:music|musica|música|tv|records))$",
    re.I,
)


def sin_emojis(texto):
    """El texto sin emojis ni simbolos que la fuente de la app no sabe dibujar."""
    t = "".join(" " if unicodedata.category(c) in ("So", "Sk", "Co", "Cs", "Cn") else c for c in texto or "")
    return unir_espacios(re.sub(r"[\u200b-\u200f\ufe00-\ufe0f]", "", t))


def limpiar_titulo_youtube(titulo):
    """Saca lo que YouTube le agrega al nombre del tema: emojis, hashtags,
    "| Video Oficial", corchetes japoneses, "(Video Oficial)" en el medio."""
    t = unicodedata.normalize("NFC", titulo or "")
    t = t.replace("\u3010", "[").replace("\u3011", "]").replace("\uff5c", "|")
    # emojis y simbolos sueltos (categoria "So"/"Sk"/"Co"/"Cs") y selectores de variacion
    t = "".join(" " if unicodedata.category(c) in ("So", "Sk", "Co", "Cs", "Cn") else c for c in t)
    t = re.sub(r"[\u200b-\u200f\ufe00-\ufe0f]", "", t)
    t = re.sub(r"(?:^|\s)#\S+", " ", t)  # hashtags
    # "Artista - Tema | Video Oficial | Canal" -> se queda la primera parte
    t_completo = t.strip()
    trozos = [x.strip() for x in _SEPARADORES_YT.split(t) if x.strip()]
    if trozos:
        t = trozos[0]
        # "Artista // Tema - Otro Tema (En Vivo)": ahi el primer "//"
        # separa el artista del tema (no es basura del final). Solo
        # cuando la primera parte no trae su propio " - " y la que sigue
        # no es basura tipo "Video Oficial".
        primer_sep = _SEPARADORES_YT.search(t_completo)
        if (len(trozos) >= 2 and primer_sep and primer_sep.group(0).strip() == "//"
                and not SEP_RE.search(trozos[0]) and not BASURA.match(trozos[1])):
            t = f"{trozos[0]} - {trozos[1]}"
    t = re.sub(r"\s*\|\s*$", "", t)
    # grupos basura en cualquier lugar: "Tema (Video Oficial) ft. X"
    t = re.sub(r"\s*[\(\[]([^()\[\]]*)[\)\]]", lambda m: "" if BASURA.match(m.group(1).strip()) else m.group(0), t)
    # partes "- Video Oficial" separadas con guion
    partes = [p for p in SEP_RE.split(t) if not BASURA.match(p.strip())]
    t = " - ".join(partes)
    t = _BASURA_SUELTA_FINAL.sub("", t)
    return unir_espacios(t)


def artista_desde_canal(canal):
    """Nombre del canal sin "- Topic", "VEVO", "Oficial", "Music", etc."""
    c = sin_emojis(canal)
    anterior = None
    while c and c != anterior:
        anterior = c
        c = _CANAL_SUFIJOS.sub("", c).strip()
    return c


def _primer_artista(valor):
    if isinstance(valor, (list, tuple)):
        valor = ", ".join(str(a) for a in valor if a)
    return unir_espacios(valor) if isinstance(valor, str) else ""


def proponer_desde_youtube(info, artista_spotify=None, titulo_spotify=None):
    """Partes propuestas para un tema bajado con yt-dlp.

    Prioridad: (1) artista/titulo de Spotify si el link vino de ahi,
    (2) artista/tema que yt-dlp reconoce en YouTube Music,
    (3) el titulo del video ("Artista - Tema (Remix)"), y si no trae
    artista, el nombre del canal."""
    if artista_spotify and titulo_spotify:
        p = proponer(titulo_spotify, artista_spotify)
        p["origen"] = "spotify"
        return p

    artista_meta = _primer_artista(info.get("artist") or info.get("artists") or info.get("creator"))
    track = unir_espacios(info.get("track"))
    if artista_meta and track:
        p = proponer(limpiar_titulo_youtube(track), artista_meta)
        p["origen"] = "youtube_music"
        return p

    titulo = limpiar_titulo_youtube(info.get("title") or "")
    canal = artista_desde_canal(info.get("channel") or info.get("uploader") or "")
    partes = SEP_RE.split(titulo) if titulo else []
    avisos_extra = []

    # "Dj X - Artista - Tema" (lo que suben los DJs): ya viene en formato PLAYLIST
    if len(partes) == 3 and not _es_version_suelta(partes[2]):
        tema, grupos = sacar_grupos_finales(partes[2])
        p = proponer(" ".join([tema] + [f"({g})" for g in grupos]), partes[1], remixer=partes[0])
        p["origen"] = "titulo"
        return p

    if len(partes) == 2:
        # "Tema - Artista" subido por el canal del artista: se da vuelta
        if canal and limpiar(partes[1]) == limpiar(canal) and limpiar(partes[0]) != limpiar(canal):
            titulo = f"{partes[1]} - {partes[0]}"
        # "Tema - Remix" sin artista: la segunda parte es version, el artista es el canal
        elif _es_version_suelta(partes[1]) and all(_norm(w) in PALABRAS_VERSION for w in partes[1].split()):
            titulo = f"{partes[0]} ({partes[1]})"
            partes = [titulo]

    if len(partes) >= 2:
        p = proponer(titulo)
    else:
        p = proponer(titulo, canal)
        if canal:
            avisos_extra.append("El título no traía artista: se usó el nombre del canal.")
    p["avisos"] = avisos_extra + p["avisos"]
    p["origen"] = "titulo"
    return p
