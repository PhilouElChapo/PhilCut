"""1.4.61 (Philippe, 07-08/12) : modèles de titres prêts, boîte fixe (largeur, alignement), texte trop long : à la ligne ou
réduit, au choix ; aperçu animé avant de poser."""
import os
import re
import tempfile
import unittest

import commun
commun.application()
from app import modeles_titres as MT, titres as T


def _titre(k, **v):
    t = MT.nouveau(k)
    t.update(debut=0.0, fin=3.0, id="x")
    t.update(v)
    return t


class TestBoite(unittest.TestCase):
    LONG = "Une phrase assez longue pour ne jamais tenir sur une seule ligne dans un quart d'écran"

    def test_a_la_ligne_garde_la_taille(self):
        ls, fs = MT.mettre_en_boite(self.LONG, "Nunito", 40, 300, "ligne", 1)
        self.assertGreater(len(ls), 1)
        self.assertEqual(fs, 40)
        for l in ls:
            self.assertLessEqual(MT.largeur_texte(l, "Nunito", fs), 300.5)

    def test_reduire_tient_en_lignes(self):
        ls, fs = MT.mettre_en_boite(self.LONG, "Nunito", 40, 600, "reduire", 1)
        self.assertEqual(len(ls), 1)
        self.assertLess(fs, 40)

    def test_retours_tapes_gardes(self):
        ls, _fs = MT.mettre_en_boite("Ligne une\nLigne deux", "Nunito", 30, 2000, "ligne", 1)
        self.assertEqual(ls, ["Ligne une", "Ligne deux"])

    def test_boite_selon_largeur_et_alignement(self):
        L = 1000
        for larg, al, attendu in ((1.0, "centre", (50, 950)), (0.5, "gauche", (50, 500)), (0.25, "droite", (725, 950))):
            x0, x1, _a = MT.boite_px({"boite": {"largeur": larg, "aligne": al}}, L, 500)
            self.assertAlmostEqual(x0, attendu[0], delta=0.5)
            self.assertAlmostEqual(x1, attendu[1], delta=0.5)


class TestRendu(unittest.TestCase):
    def test_tous_les_modeles(self):
        for k in MT.MODELES:
            ev = T._evenements(_titre(k), 1280, 720, 30)
            self.assertTrue(ev, k)
            self.assertTrue(all(e.startswith("Dialogue:") for e in ev), k)

    def test_style_garde_quand_le_texte_change(self):
        a = T._evenements(_titre("nom_fonction", texte="Court"), 1280, 720, 30)
        b = T._evenements(_titre("nom_fonction", texte="Un nom nettement plus long que le premier"), 1280, 720, 30)
        self.assertIn("\\fnPoppins", a[-1])
        self.assertIn("\\fnPoppins", b[-1])
        self.assertIn("\\p1", a[0], "le bandeau")

    def test_long_texte_passe_a_la_ligne(self):
        ev = T._evenements(_titre("nom_fonction", texte=TestBoite.LONG, debord="ligne"), 1280, 720, 30)
        self.assertGreaterEqual(ev[-1].count("\\N"), 2)
        ev2 = T._evenements(_titre("nom_fonction", texte=TestBoite.LONG, debord="reduire"), 1280, 720, 30)
        fs = [int(x) for x in re.findall(r"\\fs(\d+)", ev2[-1])]
        fs1 = [int(x) for x in re.findall(r"\\fs(\d+)", ev[-1])]
        self.assertLess(fs[0], fs1[0])

    def test_rebours(self):
        ev = T._evenements(_titre("rebours", texte="5", fin=5.0), 1280, 720, 30)
        self.assertEqual(len(ev), 5)
        self.assertTrue(ev[0].endswith("5") and ev[-1].endswith("1"))

    def test_apercu_anime(self):
        imgs = MT.rendre_apercu(_titre("chapitre"), tempfile.mkdtemp(), 192, 108, 2.0, 6)
        self.assertGreaterEqual(len(imgs), 10)
        import cv2
        a, b = cv2.imread(imgs[0]), cv2.imread(imgs[len(imgs) // 2])
        self.assertGreater(float(abs(a.astype(int) - b.astype(int)).mean()), 0.3, "ça bouge")

    def test_ordre_alphabetique(self):
        import unicodedata
        noms = [unicodedata.normalize("NFD", MT.MODELES[k]["nom"]).encode("ascii", "ignore").decode().lower() for k in MT.tries()]
        self.assertEqual(noms, sorted(noms))


class TestFenetre(unittest.TestCase):
    def test_poser_et_modifier(self):
        from app.dialogues_modeles_titres import DialogueModelesTitres
        d = DialogueModelesTitres(None, None, 2.0)
        for i in range(d.liste.count()):
            if d.liste.item(i).data(0x0100) == "citation":
                d.liste.setCurrentRow(i)
        self.assertTrue(d.texte2.isVisibleTo(d))
        d.texte.setPlainText("Ma phrase")
        d.aligne.setCurrentIndex(d.aligne.findData("droite"))
        d.debord.setCurrentIndex(d.debord.findData("reduire"))
        t = d.resultat()
        self.assertEqual((t["modele"], t["texte"], t["boite"]["aligne"], t["debord"], t["debut"]), ("citation", "Ma phrase", "droite", "reduire", 2.0))
        d.done(0)
        t["id"] = "x"
        d2 = DialogueModelesTitres(None, t)
        self.assertEqual(d2.modele(), "citation")
        self.assertEqual(d2.texte.toPlainText(), "Ma phrase")
        self.assertEqual(d2.aligne.currentData(), "droite")
        d2.done(0)


if __name__ == "__main__":
    unittest.main()
