"""1.4.223 (Philippe, 28/12) : « on a oublié bijou, type collier, bagues, pendentif, bracelets, boucles d'oreille » ; « si je veux de
l'éphémère, on a prévu ? »."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B, catalogue_prompts as CP, ia, tenue_composee as TC, tenues as T
from app.dialogues_tenues import ChoixTenue, DialogueNouvelleTenue
from test_1286_tenue_composee import PANTALON, png

COLLIER = {"piece": "pendentif", "matiere": "or", "couleur": "bleu_roi", "motif": "pois", "details": ["forme_coeur", "lacets"]}


class Bijoux(unittest.TestCase):
    def test_dans_les_listes(self):
        c = TC.nettoyer({"pour": "f", "pieces": [PANTALON, COLLIER, {"piece": "creoles", "matiere": "argent_metal"}, {"piece": "bague", "matiere": "coton"}]})
        self.assertEqual((c["pieces"][1]["motif"], c["pieces"][1]["details"], c["pieces"][3]["matiere"]), ("uni", ["forme_coeur"], ""))
        en = TC.anglais(c)
        self.assertIn("gold pendant on a thin chain with royal blue stones, heart shape; silver hoop earrings; ring", en)
        self.assertEqual({k for k, _n in TC.pieces("h", "bijou")}, {k for k, v in TC.PIECES.items() if v[2] == "bijou"})
        self.assertIn("jewellery", TC.consigne_wearact({"composition": {"pour": "f", "pieces": [COLLIER]}, "piece": True}))
        self.assertFalse(TC.complete({"pour": "f", "pieces": [COLLIER]}))

    def test_visibles_au_dessin(self):
        vu = []
        with mock.patch.object(ia, "generer_image", lambda p, c: vu.append(c) or open(png(), "rb").read()):
            TC.dessiner({}, {"pour": "f", "pieces": [PANTALON, COLLIER]})
            TC.dessiner({}, {"pour": "f", "pieces": [PANTALON]})
        self.assertIn(TC.BIJOUX_VISIBLES, vu[0])
        self.assertNotIn(TC.BIJOUX_VISIBLES, vu[1])

    def test_dans_le_catalogue(self):
        from app.dialogues_catalogue_prompts import ComposerTenue
        d = ComposerTenue(None)
        for r in ("collier", "pendentif", "boucles", "bracelet", "bague"):
            self.assertGreaterEqual(d.combos[r].count(), 5, r)
        d.combos["collier"].setCurrentIndex(d.combos["collier"].findData("collier_perles"))
        d.combos["bague"].setCurrentIndex(d.combos["bague"].findData("bague_alliance"))
        self.assertEqual(d.resultat[1], "pearl necklace, plain gold wedding ring")
        self.assertLess(d.sizeHint().height(), 700)
        self.assertTrue(CP.image(CP.entree("collier_perles")))


class CetteFois(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1293-")
        for cible, v in (("app.bibliotheque_creations.dossier", lambda p: os.path.join(self.d, "b")), ("app.config.dossier_donnees", lambda: self.d)):
            p = mock.patch(cible, v)
            p.start()
            self.addCleanup(p.stop)

    def creer(self, ranger):
        d = DialogueNouvelleTenue(None, {})
        d.desc.setPlainText("robe rouge, collier de perles")
        d._image = png()
        d.ranger.setChecked(ranger)
        d.garder()
        return d.tenue

    def test_hors_de_la_bibliotheque(self):
        i = self.creer(False)
        self.assertEqual(B.lister({}, ["tenue"]), [])
        self.assertNotIn(i, [t["id"] for t in T.toutes({})])
        t = T.trouver({}, i)
        self.assertEqual(t["description"], "robe rouge, collier de perles")
        self.assertTrue(t["image"].startswith(self.d))                       # à l'abri du ménage des fichiers temporaires
        porte = {k: t[k] for k in ("id", "nom", "description", "en", "image")}
        T._DU_MOMENT.clear()                                                  # PhilCut fermé puis rouvert : le personnage la porte encore
        c = ChoixTenue({}, T.connaitre(porte), "—")
        self.assertEqual(c.currentData(), i)
        self.assertEqual(T.trouver({}, c.currentData())["image"], t["image"])
        self.assertEqual(T.connaitre(None), "")
        self.assertEqual(T.connaitre({"id": "pret:smoking"}), "pret:smoking")

    def test_rangee_comme_avant(self):
        self.assertTrue(self.creer(True).startswith("biblio:"))
        self.assertEqual(len(B.lister({}, ["tenue"])), 1)


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
