"""1.4.57 (Philippe, 06/12 22h09, tarmac : « si on ne discutait pas, comment j'aurais trouvé les bonnes actions ») : le
conseiller du pas à pas, le geste en cours à la fin d'un plan, la correction d'une personne, la bibliothèque suivie."""
import os
import tempfile
import unittest

import commun  # noqa: F401
commun.application()
from app import assistant_creation as A, pas_a_pas as P


def _png(chemin, gris=100):
    from PySide6.QtGui import QImage, QColor
    img = QImage(64, 36, QImage.Format_RGB32)
    img.fill(QColor(gris, gris, gris))
    img.save(chemin)
    return chemin


def _seq(d):
    v = _png(os.path.join(d, "v.png"))
    return {"id": "t1164", "moteur": "grok-15-ref", "pas_a_pas": True, "format": "16:9", "dossier": d,
            "personnages": [{"nom": "Amie", "genre": "personne"}, {"nom": "Maxime", "genre": "personne"}],
            "plans": [{"action": "a", "personnages": ["Amie", "Maxime"], "duree": 6, "garde": True, "fichier": v},
                      {"action": "b", "personnages": ["Amie", "Maxime"], "duree": 8}]}


class TestConseiller(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.params = {"clef_xai": "x"}

    def test_question_puis_reponses(self):
        seq = _seq(self.d)
        P.etape = (lambda s: {"plan": 1, "quoi": "fabriquer"})
        self.addCleanup(lambda: __import__("importlib").reload(P))
        self.assertEqual(P.conseil(seq, self.params)["bouton"], "question")
        seq["plans"][1]["suite"] = "continue"
        self.assertEqual(P.conseil(seq, self.params)["bouton"], "prolonger")
        seq["plans"][1]["suite"] = "change"
        self.assertEqual(P.conseil(seq, self.params)["bouton"], "cadrage")
        seq["plans"][1]["cadrage_depart"] = "x"
        self.assertEqual(P.conseil(seq, self.params)["bouton"], "fabriquer")

    def test_quelqu_un_entre(self):
        seq = _seq(self.d)
        seq["plans"][0]["personnages"] = ["Amie"]
        P.etape = (lambda s: {"plan": 1, "quoi": "fabriquer"})
        self.addCleanup(lambda: __import__("importlib").reload(P))
        c = P.conseil(seq, self.params)
        self.assertEqual(c["bouton"], "cadrage")
        self.assertIn("Maxime", c["raison"])

    def test_regarder_garder(self):
        seq = _seq(self.d)
        P.etape = (lambda s: {"plan": 1, "quoi": "regarder"})
        self.addCleanup(lambda: __import__("importlib").reload(P))
        self.assertEqual(P.conseil(seq, self.params)["bouton"], "garder")


class TestGesteEnCours(unittest.TestCase):
    def test_ecart_et_image_conseillee(self):
        d = tempfile.mkdtemp()
        a, b = _png(os.path.join(d, "a.png"), 40), _png(os.path.join(d, "b.png"), 200)
        self.assertGreater(P.ecart_images(a, b), P.SEUIL_BOUGE)
        self.assertEqual(P.ecart_images(a, a), 0)
        c = [{"nettete": 1.0, "bouge": 0.01}, {"nettete": 1.0, "bouge": 0.2, "derniere": True}]
        self.assertEqual(P.conseillee(c), 0, "la dernière bouge : la calme est conseillée")


class TestCorrigerEtBibliotheque(unittest.TestCase):
    def test_reprendre_de_la_bibliotheque(self):
        from app import bibliotheque_creations as B
        d = tempfile.mkdtemp()
        params = {"dossier_bibliotheque": d}
        anc = B.dossier
        B.dossier = lambda p: d
        self.addCleanup(lambda: setattr(B, "dossier", anc))
        x = B.garder(params, "personnage", "Pilote Maxime", "barbe courte, lunettes, casquette")
        p = {"nom": "Pilote Maxime", "genre": "personne", "biblio": x["id"], "biblio_genre": "personnage",
             "description": "cheveux poivre et sel"}
        self.assertIn("description", A.change_dans_bibliotheque(params, p))
        self.assertTrue(A.reprendre_de_bibliotheque(params, p))
        self.assertEqual(p["description"], "barbe courte, lunettes, casquette")
        self.assertEqual(A.change_dans_bibliotheque(params, p), [])

    def test_corriger_remplace_sans_doubler(self):
        import sys
        sys.path.insert(0, os.path.dirname(__file__))
        from test_banc_assistant import TestGrokDansLAssistant
        dl = TestGrokDansLAssistant._dl(self, "grok-15-ref")
        p = dl.seq["personnages"][0]
        p["description"] = "ancienne"
        dl._test_corriger = ("texte", "nouvelle description entière")
        dl.corriger_fiche(0)
        self.assertEqual(p["description"], "nouvelle description entière")
        dl.close()


if __name__ == "__main__":
    unittest.main()
