"""1.4.62 (Philippe, 07-08/12) : transformer tout plan (position, taille, rotation, recadrage, miroir), fond rendu
transparent sur une piste du dessus, modes de fusion, plan « Réglage », fondu automatique au chevauchement."""
import os
import tempfile
import unittest

import commun
commun.application()
from app import moteur, transfo as TF
from app.projet import Projet, fin_clip


def _image(f, t):
    import cv2
    o = f + f"_{t}.png"
    moteur.lancer(["-y", "-ss", str(t), "-i", f, "-frames:v", "1", o])
    return cv2.imread(o)


class TestTransformer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = Projet()
        v = commun.video_test(self.d, "a.mp4", duree=3)
        self.m = self.p.ajouter_media(v, moteur.sonder(v))
        self.c = self.p.ajouter_clip(self.m["id"], "video", 0, 0, 3)

    def _export(self, nom="o.mp4"):
        from app.export import Exportateur
        f = os.path.join(self.d, nom)
        e = Exportateur(self.p, f, "whatsapp", qualite="allegee", encodeur="libx264", params={})
        e.lancer()
        return f, e

    def test_valeurs_et_actif(self):
        self.assertFalse(TF.actif(self.c))
        self.c["incrust"] = {"rotation": 10}
        self.assertTrue(TF.actif(self.c))
        self.c["incrust"] = {"recadre": {"g": 0.9}}
        self.assertEqual(TF.valeurs(self.c)["recadre"]["g"], 0.45, "borné")

    def test_plan_de_base_reduit_sur_fond_noir(self):
        self.c["incrust"] = {"echelle": 0.5, "x": 0.0, "y": 0.0, "rotation": 0}
        f, _e = self._export()
        img = _image(f, 1.0)
        h, w = img.shape[:2]
        self.assertLess(img[int(h * 0.8), int(w * 0.8)].mean(), 20, "le coin bas droit est noir")
        self.assertGreater(img[int(h * 0.1):int(h * 0.4), int(w * 0.05):int(w * 0.45)].mean(), 40)
        self.assertAlmostEqual(float(moteur.sonder(f)["duree"]), 3.0, delta=0.1)

    def test_rotation_miroir_recadrage(self):
        self.c["incrust"] = {"echelle": 0.8, "rotation": 30, "miroir_h": True, "recadre": {"g": 0.1, "b": 0.2}}
        f, e = self._export()
        self.assertTrue(os.path.getsize(f) > 1000, e.journal)

    def test_dessus_fond_transparent_et_fusion(self):
        self.p.ajouter_piste("video")
        c2 = self.p.ajouter_clip(self.m["id"], "video2", 0.5, 0, 2)
        c2["incrust"] = {"echelle": 0.5, "x": 1.0, "y": 1.0, "rotation": -15, "fusion": "ecran",
                         "transparence": {"mode": "couleur", "couleur": "#00ff00", "tolerance": 0.3}}
        f, e = self._export()
        self.assertAlmostEqual(float(moteur.sonder(f)["duree"]), 3.0, delta=0.1)
        for mode in ("produit", "incrustation", "normal"):
            c2["incrust"]["fusion"] = mode
            f, e = self._export(f"{mode}.mp4")
            self.assertTrue(os.path.getsize(f) > 1000, (mode, e.journal))

    def test_plan_reglage(self):
        from app.timeline import Timeline
        tl = Timeline(self.p)
        r = tl.poser_reglage(0.5, "video")
        self.assertEqual(r["piste"], "video2", "jamais sur la piste 1")
        self.assertTrue(TF.est_reglage(self.p.media(r["media"])))
        r["effets"] = [{"id": "noir_blanc", "params": {}}]
        f, _e = self._export()
        a, b = _image(f, 0.2), _image(f, 1.5)
        sat = lambda img: float((img.max(axis=2).astype(int) - img.min(axis=2).astype(int)).mean())
        self.assertGreater(sat(a), 20, "en couleur avant")
        self.assertLess(sat(b), 6, "noir et blanc sous le plan Réglage")
        self.assertIs(self.p.plan_visible(1.5), self.c, "un plan Réglage ne cache pas le dessous")

    def test_fondu_au_chevauchement(self):
        c2 = self.p.ajouter_clip(self.m["id"], "video", 3.0, 0.0, 2.0)
        self.c["src_fin"] = 2.5
        ov = TF.fondu_chevauchement(self.p, c2, 2.0)
        self.assertAlmostEqual(ov, 0.5, places=3)
        self.assertAlmostEqual(fin_clip(self.c), 2.0, places=3)
        self.assertAlmostEqual(c2["debut"], 2.0, places=3)
        self.assertEqual(c2["transition"]["id"], "t_fondu_enchaine")
        self.assertEqual(TF.fondu_chevauchement(self.p, c2, 0.05), 0.0, "trop long : rien")



class TestDansLEditeur(unittest.TestCase):
    def test_poignee_inspecteur_et_titre(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        from app import taches
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=4)
        f = Fenetre()
        f.resize(1400, 860)
        f.show()
        ed = f.nouveau_projet("16:9")

        class T:
            arret = False

            @staticmethod
            def avancer(fr, t=""):
                pass
        r = taches.importer_media(T, v, f.params, avec_proxy=False)
        m = ed.projet.ajouter_media(v, r["fiche"])
        c = ed.projet.ajouter_clip(m["id"], "video", 0, 0, 4)
        ed.rafraichir()
        ed.aller_a(1.0)
        ed._selection([c["id"]])
        from app.apercu import PoigneePlan
        self.assertTrue(any(isinstance(x, PoigneePlan) for x in ed.apercu.poignees))
        ed._calque_taille(c["id"], 0.5)
        self.assertAlmostEqual(c["incrust"]["echelle"], 0.5)
        ed._calque_deplace(c["id"], 0.25, 0.25)
        self.assertAlmostEqual(c["incrust"]["x"], 0.0, delta=0.01)
        ed._calque_rotation(c["id"], 20.0)
        self.assertEqual(c["incrust"]["rotation"], 20.0)
        ed.inspecteur.montrer_selection([c["id"]])
        commun.application().processEvents()
        from PySide6.QtWidgets import QGroupBox
        self.assertIn("Transformer", [g.title() for g in ed.inspecteur.findChildren(QGroupBox)])
        ed.projet.modifie = False
        f.close()


if __name__ == "__main__":
    unittest.main()
