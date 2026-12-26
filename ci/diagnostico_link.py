"""Diagnostico puntual: prueba un link de YouTube con las MISMAS opciones
que usa la app (TubeSync Mobile) y muestra el error exacto de yt-dlp."""
import sys, traceback, yt_dlp

url = sys.argv[1]
bajar = len(sys.argv) > 2 and sys.argv[2] == "bajar"
print("yt-dlp", yt_dlp.version.__version__, "| url:", url, "| bajar:", bajar, flush=True)
opciones = {
    "format": "bestaudio/best",
    "outtmpl": "/tmp/diag/%(title)s.%(ext)s",
    "noplaylist": True,
    "verbose": True,
}
try:
    with yt_dlp.YoutubeDL(opciones) as ydl:
        info = ydl.extract_info(url, download=bajar)
        print("OK:", info.get("title"), "| uploader:", info.get("uploader"),
              "| duracion:", info.get("duration"), "| edad:", info.get("age_limit"),
              "| disponibilidad:", info.get("availability"),
              "| formato elegido:", info.get("format"), flush=True)
except Exception as e:
    print("ERROR:", e, flush=True)
    traceback.print_exc()
