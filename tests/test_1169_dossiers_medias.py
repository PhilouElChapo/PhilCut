"""1.4.63 (Philippe, 07-08/12) : le volet des médias rangé en dossiers automatiques, comme dans Vegas."""
import os
import tempfile
import unittest

import commun
commun.application()
from app import dossiers_medias as DM, moteur
from app.projet import Projet


class TestDossiers(unittest.TestCase):
    def test_classement(self):
        cas = [({"genre": "video", "chemin": "/x/rush.mp4"}, "videos"), ({"genre": "image", "chemin": "/x/a.jpg"}, "images"),
               ({"genre": "audio", "chemin": "/x/a.mp3"}, "sons"), ({"genre": "audio", "chemin": "/d/voix/voix_1.wav"}, "voix"),
               ({"genre": "audio", "chemin": "/d/bruitages/whoosh.wav"}, "sons"),
               ({"genre": "video", "chemin": "/d/tampons/t.mp4"}, "tampons"),
               ({"genre": "video", "chemin": "/d/ia_creations/c.mp4"}, "ia"),
               ({"genre": "image", "chemin": "/d/reglage.png", "reglage": True}, "effets"),
               ({"genre": "video", "chemin": "/x/a.mp4", "dossier": "voix"}, "voix")]
        for m, k in cas:
            self.assertEqual(DM.dossier(m), k, m)

    def test_ordre_alphabetique_et_vides_caches(self):
        import unicodedata
        noms = [unicodedata.normalize("NFD", n).encode("ascii", "ignore").decode().lower() for _k, n in DM.DOSSIERS]
        self.assertEqual(noms, sorted(noms))
        r = DM.ranger([{"genre": "image", "chemin": "a.png"}, {"genre": "video", "chemin": "b.mp4"}])
        self.assertEqual([k for k, _n, _m in r], ["images", "videos"])

    def test_volet(self):
        from app.editeur import Bibliotheque
        d = tempfile.mkdtemp()
        p = Projet()
        v = commun.video_test(d, "a.mp4", duree=1)
        s = commun.musique_test(d, "m.mp3", duree=2)
        p.ajouter_media(v, moteur.sonder(v))
        p.ajouter_media(s, moteur.sonder(s))
        b = Bibliotheque()
        b.resize(400, 400)
        b.remplir(p)
        entetes = [b.item(i) for i in range(b.count()) if b.item(i).data(0x0101)]
        self.assertEqual(len(entetes), 2)
        self.assertEqual(b.count(), 4)
        from PySide6.QtCore import Qt
        self.assertFalse(entetes[0].flags() & Qt.ItemIsSelectable, "un en-tête ne se sélectionne pas")
        b._replies = {"videos"}
        b.remplir(p)
        self.assertEqual(b.count(), 3, "dossier replié : ses médias sont cachés")


if __name__ == "__main__":
    unittest.main()
