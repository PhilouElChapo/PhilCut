"""1.4.135 (Philippe, 14/12 22h39) : garder un résultat de l'Atelier image (l'objet choisi ou toute l'image) dans Ma
bibliothèque ou sur le disque ; détourer automatiquement puis corriger à la main et coller au contour."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_image as AI, bibliotheque_creations as B


def image():
    img = np.full((200, 300, 4), 255, np.uint8)
    img[:, :, :3] = (240, 240, 240)                             # fond clair uni
    img[50:150, 100:200, :3] = (30, 60, 200)                    # le sujet
    return img


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        self.d = tempfile.mkdtemp(prefix="philcut-t1232-")
        self.params = {"lieu_synchro": self.d}
        self.dlg = DialogueAtelierImage(None, AI.ecrire(image(), os.path.join(self.d, "a.png")), params=self.params)

    def _attendre(self, cond, s=30):
        t0 = time.time()
        while not cond() and time.time() - t0 < s:
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(cond())

    def test_objet_vers_bibliotheque_et_disque(self):
        dlg = self.dlg
        self.assertIsNone(dlg.vers_bibliotheque("objet", "logo", "x"))       # aucun objet
        tete = np.zeros((40, 30, 4), np.uint8)
        tete[5:35, 5:25] = (0, 200, 255, 255)
        dlg._nouveau_calque(tete, "")
        e = dlg.vers_bibliotheque("objet", "logo", "Pilote 1, profil")
        self.assertEqual(e["nom"], "Pilote 1, profil")
        lu = AI.lire(e["fichiers"]["image"])
        self.assertEqual(lu.shape[:2], (40, 30))
        self.assertEqual(int(lu[0, 0, 3]), 0)                     # fond transparent gardé
        self.assertTrue(any(x["nom"] == "Pilote 1, profil" for x in B.lister(self.params, "logo")))
        f = dlg.vers_disque("objet", os.path.join(self.d, "tete"))
        self.assertTrue(f.endswith(".png") and AI.lire(f).shape[:2] == (40, 30))
        e2 = dlg.vers_bibliotheque("image", "image", "Photo entière")
        self.assertEqual(AI.lire(e2["fichiers"]["image"]).shape[:2], (200, 300))
        self.assertIn("Ma bibliothèque", dlg.etat.text())

    def test_detourer_puis_corriger(self):
        dlg = self.dlg
        dlg.sujet_automatique()
        self._attendre(lambda: (dlg.toile.masque_np() > 127).any())
        m = dlg.toile.masque_np()
        self.assertEqual((int(m[100, 150]), int(m[10, 10])), (255, 0))
        corr = m.copy()
        corr[60:80, 110:130] = 0                                    # un trou corrigé « à la gomme »
        dlg.toile.poser_masque(corr)
        dlg.x_recadrer_sujet.setChecked(False)
        dlg.garder_zone_seule()
        self.assertEqual(int(dlg.img[10, 10, 3]), 0)
        self.assertEqual(int(dlg.img[100, 150, 3]), 255)
        self.assertEqual(int(dlg.img[70, 120, 3]), 0)
        dlg.revenir()
        dlg.toile.poser_masque(m)
        dlg.x_recadrer_sujet.setChecked(True)
        dlg.garder_zone_seule()
        self.assertLess(dlg.img.shape[1], 150)                     # recadré au sujet


class Fond(unittest.TestCase):
    def test_corriger_a_la_main(self):
        from app.dialogues_fond import DialogueFond
        d = tempfile.mkdtemp(prefix="philcut-t1232-")
        src = AI.ecrire(image(), os.path.join(d, "p.png"))
        dl = DialogueFond(None, src)
        t0 = time.time()
        while not dl.b_main.isEnabled() and time.time() - t0 < 30:
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(dl.b_main.isEnabled())
        vu = {}

        def ouvrir(at):
            m = at.toile.masque_np()
            vu["masque"] = (int(m[100, 150]), int(m[10, 10]))
            vu["onglet"] = at.onglets.tabText(at.onglets.currentIndex())
            at.x_recadrer_sujet.setChecked(False)
            at.garder_zone_seule()
            with mock.patch("app.creations.dossier", lambda: d):
                at.garder()
        dl.corriger_a_la_main(ouvrir)
        self.assertEqual(vu, {"masque": (255, 0), "onglet": "Sélection"})
        self.assertTrue(dl.resultat and os.path.exists(dl.resultat))
        self.assertEqual(int(AI.lire(dl.resultat)[10, 10, 3]), 0)


if __name__ == "__main__":
    unittest.main()
