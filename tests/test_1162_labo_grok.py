"""1.4.53 (Philippe, 06/12 10h51) : le Labo Grok — essai de vidéo à la main, numérotation des images, instants clés."""
import base64
import os
import tempfile
import unittest

import commun  # noqa: F401
commun.application()
from app import generateurs_video as GV, labo_grok as L


def _png(chemin):
    from PySide6.QtGui import QImage, QColor
    img = QImage(64, 36, QImage.Format_RGB32)
    img.fill(QColor(90, 120, 150))
    img.save(chemin)
    return chemin


class TestNumerotation(unittest.TestCase):
    def test_depart_prend_image_0(self):
        refs = [{"image": "a", "role": "personne", "nom": "Philippe"}, {"image": "b", "role": "personne", "nom": "Philippe"},
                {"image": "c", "role": "personne", "nom": "la femme"}]
        txt = L.consigne("depart.png", refs, "The woman walks to Philippe.")
        self.assertIn("<IMAGE_0> is the exact first frame", txt)
        self.assertIn("<IMAGE_1> and <IMAGE_2> show Philippe", txt, "le prompt de Grok disait <IMAGE_0> pour l'homme : faux")
        self.assertIn("<IMAGE_3> shows la femme", txt)
        sans = L.consigne("", refs, "x")
        self.assertIn("<IMAGE_0> and <IMAGE_1> show Philippe", sans, "sans image de départ, on commence à 0")

    def test_verifier(self):
        self.assertTrue(L.verifier(8, "", [], [], ""))
        self.assertEqual(L.verifier(8, "d", [], [("k", 4.0)], ""), "")
        self.assertTrue(L.verifier(8, "d", [], [("k", 8.0)], ""), "un instant clé touche la fin")
        self.assertTrue(L.verifier(8, "d", [], [("k", 2.0), ("k", 2.2)], ""), "à 1/3 s au moins")
        self.assertTrue(L.verifier(8, "d", [], [("k", t) for t in (1, 2, 3, 4, 5)], ""), "4 au plus")


class TestEnvoi(unittest.TestCase):
    def test_corps_envoye(self):
        d = tempfile.mkdtemp()
        dep, cle, r1 = (_png(os.path.join(d, n)) for n in ("dep.png", "cle.png", "r1.png"))
        envois = []
        anc = (GV._http_xai, GV._attendre_xai)

        def http(url, k, corps=None, delai=120):
            envois.append((url, corps))
            return {"request_id": "req1"}
        GV._http_xai = http
        GV._attendre_xai = lambda cle_, ident, sortie, emp, av, arret, attente: sortie
        try:
            r = L.generer({"clef_xai": "x"}, "grok-15-ref", "PROMPT", os.path.join(d, "v.mp4"), 8, "9:16", dep,
                          [{"image": r1, "role": "personne", "nom": "P"}], [(cle, 5.0)])
        finally:
            GV._http_xai, GV._attendre_xai = anc
        url, c = envois[-1]
        self.assertTrue(url.endswith("/v1/videos/generations"))
        self.assertEqual(c["prompt"], "PROMPT", "la consigne part telle quelle")
        self.assertEqual(c["aspect_ratio"], "9:16")
        self.assertIn("image", c)
        self.assertEqual(len(c["reference_images"]), 1)
        self.assertEqual(c["keyframes"][0]["timestamp_s"], 5.0)
        self.assertTrue(c["keyframes"][0]["image"]["url"].startswith("data:image"))
        self.assertTrue(r.endswith("v.mp4"))


class TestFenetre(unittest.TestCase):
    def test_ouvre_et_garde_un_essai(self):
        from app.fenetre import Fenetre
        from app.dialogues_labo_grok import DialogueLaboGrok
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        d = DialogueLaboGrok(f, f.params)
        self.assertTrue(d.b_generer.text().startswith("Générer"))
        L.garder_essai({"quand": "20261206_105100", "action": "essai", "refs": [], "cles": [], "video": "x.mp4"})
        d._remplir_essais()
        self.assertGreaterEqual(d.liste_essais.count(), 1)
        d._reprendre()
        self.assertEqual(d.action.toPlainText(), "essai")
        d.close()


if __name__ == "__main__":
    unittest.main()
