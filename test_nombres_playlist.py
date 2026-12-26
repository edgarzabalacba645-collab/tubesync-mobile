"""Pruebas del armado de nombres para PLAYLIST (sin Kivy ni Android).

Correr en la PC con:  python3 -m unittest test_nombres_playlist
"""

import unittest

from nombres_playlist import armar_nombre, leer_nombre_archivo, nombre_propio, proponer_desde_youtube
import nombres_playlist as n


def nombre(info, **kw):
    return armar_nombre(proponer_desde_youtube(info, **kw))[0]


class TestNombresPlaylist(unittest.TestCase):
    def test_original_con_basura(self):
        self.assertEqual(
            nombre({"title": "Los Palmeras - Bombón Asesino (Video Oficial)", "channel": "Los Palmeras"}),
            "Los Palmeras - Bombón Asesino",
        )

    def test_remix_entre_parentesis(self):
        self.assertEqual(
            nombre({"title": "Rodrigo - Soy Cordobés (DJ Santy Cachengue)", "channel": "DJ Santy"}),
            "Dj Santy - Rodrigo - Soy Cordobés (Cachengue)",
        )

    def test_remix_con_guion(self):
        self.assertEqual(
            nombre({"title": "La Mona Jiménez - Beso a Beso - Dj Pirata Remix", "channel": "Dj Pirata"}),
            "Dj Pirata - La Mona Jiménez - Beso A Beso (Remix)",
        )

    def test_formato_dj(self):
        self.assertEqual(
            nombre({"title": "Dj Tao - Bizarrap - Quevedo (Turreo Edit)", "channel": "DJ TAO"}),
            "Dj Tao - Bizarrap - Quevedo (Turreo Edit)",
        )

    def test_feat_y_pipes(self):
        self.assertEqual(
            nombre({"title": "Ke Personajes - Tu Peor Error ft. Onda Sabanera | Video Oficial 4K", "channel": "Ke Personajes"}),
            "Ke Personajes, Onda Sabanera - Tu Peor Error",
        )

    def test_en_vivo(self):
        self.assertEqual(
            nombre({"title": "Damas Gratis - Se Te Ve La Tanga (En Vivo) [HD]", "channel": "Damas Gratis"}),
            "Damas Gratis - Se Te Ve La Tanga (En Vivo)",
        )

    def test_sin_artista_usa_canal(self):
        p = proponer_desde_youtube({"title": "Bésame Despacio 🔥 #cumbia", "channel": "Ráfaga - Topic"})
        self.assertEqual(armar_nombre(p)[0], "Ráfaga - Bésame Despacio")
        self.assertTrue(p["avisos"])

    def test_tema_artista_dado_vuelta(self):
        self.assertEqual(
            nombre({"title": "Dale Q' Va - Gilda", "channel": "Gilda Oficial"}),
            "Gilda - Dale Q' Va",
        )

    def test_youtube_music(self):
        self.assertEqual(
            nombre({"title": "x", "artist": "Bizarrap, Quevedo", "track": "Quevedo: Bzrp Music Sessions, Vol. 52"}),
            "Bizarrap, Quevedo - Quevedo Bzrp Music Sessions, Vol. 52",
        )

    def test_spotify(self):
        self.assertEqual(
            nombre({"title": "lo que sea"}, artista_spotify="Ulises Bueno", titulo_spotify="Ya No Vuelvas - Remix"),
            "Ulises Bueno - Ya No Vuelvas (Remix)",
        )

    def test_original_mix_se_saca(self):
        self.assertEqual(
            nombre({"title": "CYRIL - Stumblin' In (Original Mix)", "channel": "CYRIL"}),
            "Cyril - Stumblin' In",
        )

    def test_tema_remix_sin_artista(self):
        self.assertEqual(
            nombre({"title": "Mi Bebito Fiu Fiu - Remix", "channel": "Dj Lucas Official"}),
            "Dj Lucas - Mi Bebito Fiu Fiu (Remix)",
        )

    def test_servidor_lo_lee(self):
        for n in ("Dj Santy - Rodrigo - Soy Cordobés (Cachengue)", "Gilda - Dale Q' Va"):
            self.assertIsNotNone(leer_nombre_archivo(n + ".mp3"))
        l = leer_nombre_archivo("Dj Santy - Rodrigo - Soy Cordobés (Cachengue).mp3")
        self.assertEqual(l["remixer"], "Dj Santy")
        self.assertEqual(l["titulo"], "Soy Cordobés (Cachengue)")

    def test_nombre_propio(self):
        self.assertEqual(nombre_propio("DJ SANTY"), "Dj Santy")
        self.assertEqual(nombre_propio("dale q'va"), "Dale Q'va")

    def test_remixer_sin_artista_original(self):
        nom, titulo, errores = armar_nombre({"remixer": "dj santy", "artista": "", "tema": "Enganchado Cuartetero", "version": "Cachengue"})
        self.assertEqual(errores, [])
        self.assertEqual(nom, "Dj Santy - Enganchado Cuartetero (Cachengue)")
        self.assertEqual(titulo, "Enganchado Cuartetero (Cachengue)")
        self.assertEqual(leer_nombre_archivo(nom + ".mp3")["artista"], "Dj Santy")

    def test_remixer_y_artista_sin_version(self):
        nom, _t, errores = armar_nombre({"remixer": "Dj Tao", "artista": "Rodrigo", "tema": "Lo Mejor Del Amor", "version": ""})
        self.assertEqual(errores, [])
        self.assertEqual(nom, "Dj Tao - Rodrigo - Lo Mejor Del Amor (Remix)")

    def test_sin_artista_ni_remixer_es_error(self):
        self.assertTrue(armar_nombre({"tema": "Algo"})[2])

    def test_titulo_raro_no_rompe(self):
        nom, titulo_id3, errores = armar_nombre(proponer_desde_youtube({"title": "🔥🔥🔥", "channel": ""}))
        self.assertTrue(errores)


if __name__ == "__main__":
    unittest.main()


def test_barra_doble_separa_artista_y_tema():
    info = {"title": "DesaKTa2 x Hernan y La Champions Liga // Dime Si Eres Feliz - No Lo Engañes Más (En Vivo)",
            "channel": "DesaKTa2 🤟🏼 "}
    p = n.proponer_desde_youtube(info)
    nombre, _, errores = n.armar_nombre(p)
    assert not errores
    assert nombre == "Desakta2 X Hernan Y La Champions Liga - Dime Si Eres Feliz - No Lo Engañes Más (En Vivo)"


def test_barra_doble_al_final_sigue_siendo_basura():
    p = n.proponer_desde_youtube({"title": "Artista - Tema // Video Oficial", "channel": "Canal"})
    assert n.armar_nombre(p)[0] == "Artista - Tema"


def test_canal_sin_emojis():
    assert n.artista_desde_canal("DesaKTa2 🤟🏼 ") == "DesaKTa2"
