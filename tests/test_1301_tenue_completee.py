"""1.4.232 (Philippe, 30/12) : compléter une tenue toute faite (bracelet, bottes), des accessoires en plus, et la tenue avant le texte."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun

APP = commun.application()
from PySide6.QtWidgets import QWidget
from app import assistant_creation as A, bibliotheque_creations as B, ia, sequence_ia as Q, tenue_composee as TC, tenues as T
from test_1292_images_refusees import png


class Tenue(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-test1301-")
        m = mock.patch.object(B, "dossier", lambda p: os.path.join(self.d, "biblio"))
        m.start()
        self.addCleanup(m.stop)
        self.chino = T.trouver({}, "pret:chemise_chino")

    def image(self, c):
        p = os.path.join(self.d, f"i{c}.png")
        with open(p, "wb") as f:
            f.write(png(c))
        return p

    def test_les_bottes_prennent_la_place_des_mocassins(self):
        c = TC.depuis(self.chino)
        self.assertTrue(TC.anglais(c).startswith("The complete base outfit: light blue shirt"))
        c = TC.nettoyer(dict(c, pieces=[{"piece": "bottes", "matiere": "cuir"}, {"piece": "bracelet", "matiere": "or"}]))
        en = TC.anglais(c)
        self.assertIn("they take the place of its own shoes, bracelet", en)
        self.assertIn("knee-high boots", en)
        self.assertIn("beige chino", en)
        self.assertEqual(TC.nettoyer(c), c, "elle se rouvre telle quelle")
        self.assertIn("à la place des siennes", TC.description(c))
        self.assertTrue(TC.complete(c))
        self.assertFalse(TC.valide(TC.en_tenue(c, self.image(5))), "WearAct ne prend que les listes")

    def test_le_dessin_part_de_son_image(self):
        base, vus = self.image(9), []
        c = TC.nettoyer(dict(TC.depuis(dict(self.chino, image=base)), pieces=[{"piece": "bague", "matiere": "or"}]))
        with mock.patch.object(ia, "generer_image_refs", lambda p, t, r, **k: (vus.append((r, k["legendes"])), png(1))[1]):
            TC.dessiner({}, c)
        self.assertEqual(vus[0][0], [base])
        self.assertIn("BASE OUTFIT", vus[0][1][0])

    def fenetre(self, compo):
        from app.dialogues_tenue_composee import DialogueComposer
        w = QWidget()
        w.params = {"clef_gemini": "x"}
        d = DialogueComposer(w, compo, True)
        self.garde = w, d
        return d

    def test_la_fenetre(self):
        d = self.fenetre(TC.depuis(self.chino))
        self.assertTrue(d.b_valider.isEnabled(), "la tenue de départ suffit")
        self.assertIn(self.chino["nom"], d.l_base.text())
        for p in ("bracelet", "bague", "bague", "ceinture", "montre"):
            d.ajouter(p)
        self.assertEqual([TC.rang(d.compo["pieces"][i]) for i in d._en_plus()], ["bague", "accessoire"], "deuxième bague, deuxième accessoire")
        self.assertEqual(len(d.lignes_plus), 2)
        d.regler_piece(d._en_plus()[1])
        self.assertEqual(d.piece()["piece"], "montre")
        d.retirer_plus(d._en_plus()[0])
        APP.processEvents()
        self.assertEqual(len(d.lignes_plus), 1)
        d.valider()
        self.assertEqual(d.resultat["composition"]["base"]["id"], "pret:chemise_chino")

    def test_le_bouton_composer_sur_une_tenue_toute_faite(self):
        from app.dialogues_tenues import ChoixTenue
        c = ChoixTenue({"clef_gemini": "x"}, "pret:chemise_chino", "—")
        self.assertFalse(c.b_retoucher.isHidden())
        self.assertEqual(c.b_retoucher.text(), "Composer…")

        def ajouter(d):
            d.ajouter("bottes")
            d.valider()
            return True
        c._test_composer = ajouter
        c.retoucher()
        t = T.trouver({}, c.currentData())
        self.assertTrue(t["id"].startswith("moment:"))
        self.assertIn("boots", t["en"])
        self.assertEqual(c.b_retoucher.text(), "Retoucher…")
        self.garde = c

    def test_la_tenue_passe_avant_les_vetements_du_texte(self):
        with mock.patch.object(Q, "_anglais", lambda t, *a: t):
            f = Q.fiche_personnage({"nom": "M", "description": "black jacket", "tenue": {"en": "beige shirt", "description": "chemise beige"}})
        self.assertIn("takes the place of any clothes", f)
        vus = []
        with mock.patch.object(ia, "demander", lambda p, c, t, **k: (vus.append(t), {"contradictions": []})[1]):
            A.verifier_fiche({}, {"nom": "M", "planche": self.image(3), "description": "veste noire", "tenue": {"description": "chemise beige"}})
        self.assertIn("TENUE CHOISIE", vus[0])


if __name__ == "__main__":
    unittest.main()
