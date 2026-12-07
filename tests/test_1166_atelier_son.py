"""1.4.59 (Philippe, 07/12 : « le son devra être modifiable… brique commune pour PhilMusic… basé sur Audacity ») :
l'Atelier son, non destructif, ses retouches, son rendu, la fenêtre et son branchement dans PhilCut."""
import os
import tempfile
import unittest

import commun
commun.application()
from app import atelier_son as S, moteur


class TestBrique(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = commun.musique_test(self.d, "m.mp3", duree=6)

    def test_coupes_et_duree(self):
        r = S.ajouter([], "couper", a=1, b=2)
        r = S.ajouter(r, "couper", a=1.5, b=2.5)
        self.assertEqual(S.coupes(r), [(1.0, 2.5)])
        self.assertAlmostEqual(S.duree_apres(r, 6.0), 4.5)
        r = S.ajouter(r, "vitesse", facteur=1.5)
        r = S.ajouter(r, "vitesse", facteur=2.0)
        self.assertEqual(sum(1 for x in r if x["op"] == "vitesse"), 1, "une seule vitesse")
        self.assertAlmostEqual(S.duree_apres(r, 6.0), 2.25)

    def test_rendu_non_destructif(self):
        taille = os.path.getsize(self.f)
        r = S.ajouter([], "couper", a=1, b=2)
        r = S.ajouter(r, "muet", a=3, b=3.5)
        r = S.ajouter(r, "courbe", points=[[0, 0], [3, -12], [6, 0]])
        r = S.ajouter(r, "egaliseur", gains=[3, 0, -3, 2, 0])
        r = S.ajouter(r, "debruiter", force=10)
        r = S.ajouter(r, "compresseur", seuil=-20, ratio=3)
        r = S.ajouter(r, "pan", valeur=0.4)
        r = S.ajouter(r, "hauteur", demi_tons=-2)
        r = S.ajouter(r, "fondu_entree", duree=0.5)
        r = S.normaliser(r, self.f, -1.0)
        o = S.rendre(self.f, r, os.path.join(self.d, "o.wav"))
        self.assertEqual(os.path.getsize(self.f), taille, "l'original ne change pas")
        self.assertAlmostEqual(float(moteur.sonder(o)["duree"]), 5.0, delta=0.08)
        self.assertAlmostEqual(S.mesurer_crete(o), -1.0, delta=0.3)
        l = S.lire_liste(o)
        self.assertEqual(l["source"], os.path.abspath(self.f))
        self.assertEqual(len(l["retouches"]), len(r))
        self.assertEqual(S.lire_liste(self.f)["retouches"], [])

    def test_muet_est_silencieux(self):
        r = S.ajouter([], "muet", a=0, b=6)
        o = S.rendre(self.f, r, os.path.join(self.d, "m.wav"))
        self.assertLess(S.mesurer_crete(o), -80)

    def test_pics(self):
        p = S.pics(self.f, 50)
        self.assertEqual(len(p), 50)
        self.assertTrue(all(-1 <= a <= b <= 1 for a, b in p))

    def test_noms_permis(self):
        n = os.path.basename(S.nom_rendu("/x/mon son (retouché).wav"))
        self.assertEqual(n, "mon son (retouché).wav")


class TestFenetre(unittest.TestCase):
    def test_fenetre_et_reprise(self):
        from app.dialogues_atelier_son import DialogueAtelierSon, Hote
        d = tempfile.mkdtemp()
        f = commun.musique_test(d, "m.mp3", duree=4)
        h = Hote()
        gardes = []
        h.garder = gardes.append
        dl = DialogueAtelierSon(None, f, h, dossier_sortie=d)
        self.assertFalse(dl.b_couper.isEnabled(), "rien de choisi")
        dl.onde.sel = (1.0, 1.5)
        dl._maj_selection()
        self.assertTrue(dl.b_couper.isEnabled())
        dl._sur_passage("couper")
        dl.bruit.setValue(8)
        dl._reglages_changes()
        self.assertEqual([x["op"] for x in dl.retouches], ["couper", "debruiter"])
        dl.liste.setCurrentRow(0)
        dl.retirer()
        self.assertEqual([x["op"] for x in dl.retouches], ["debruiter"])
        dl.onde.sel = (0.5, 1.0)
        dl._sur_passage("muet")
        dl.garder()
        for t in dl.taches:
            t.wait(60000)
        commun.application().processEvents()
        self.assertEqual(len(gardes), 1)
        rendu = gardes[0]
        self.assertTrue(rendu.endswith("m (retouché).wav"))
        dl2 = DialogueAtelierSon(None, rendu, Hote())             # rouvrir le rendu : la source et les retouches reviennent
        self.assertEqual(dl2.source, os.path.abspath(f))
        self.assertEqual(dl2.bruit.value(), 8)
        self.assertEqual(len(dl2.retouches), 2)
        dl2.close()


if __name__ == "__main__":
    unittest.main()
