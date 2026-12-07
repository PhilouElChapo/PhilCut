"""1.4.58 (Philippe, 07/12, comparaison avec Vegas Pro et DaVinci Resolve) : la page qui se tourne, la transition avant,
centrée ou après la coupe, le bruitage qui va avec chaque transition, le raccord au clic droit, plus de pistes vidéo."""
import os
import tempfile
import unittest

import commun
commun.application()
from app import moteur, effets as E, bruitages as B
from app.projet import Projet, MAX_PISTES


def _duree(f):
    return float(moteur.sonder(f).get("duree") or 0)


class TestRaccords(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = Projet()
        v = commun.video_test(self.d, "t.mp4", duree=3)
        m = self.p.ajouter_media(v, moteur.sonder(v))
        self.c1 = self.p.ajouter_clip(m["id"], "video", 0, 0.5, 2.5)       # 2 s, des images avant et après
        self.c2 = self.p.ajouter_clip(m["id"], "video", 2, 0.5, 2.5)

    def _exporter(self, nom):
        from app.export import Exportateur
        f = os.path.join(self.d, nom)
        Exportateur(self.p, f, "whatsapp", qualite="allegee", encodeur="libx264", params={}).lancer()
        return f

    def test_placement(self):
        tr = {"id": "t_fondu_enchaine", "params": {"duree": 1.0}}
        self.assertEqual(E.avant_coupe(tr), 0.0)
        for k, a in (("avant", 1.0), ("centre", 0.5), ("apres", 0.0)):
            tr["position"] = k
            self.assertAlmostEqual(E.avant_coupe(tr), a)

    def test_export_garde_la_duree(self):
        for k in ("avant", "centre", "apres"):
            self.c2["transition"] = {"id": "t_fondu_enchaine", "params": {"duree": 0.8}, "position": k}
            f = self._exporter(f"fondu_{k}.mp4")
            self.assertAlmostEqual(_duree(f), 4.0, delta=0.12, msg=k)
        self.c1["src_debut"] = 0.0          # premier plan sans images avant : la première image est tenue
        self.c2["src_debut"], self.c2["src_fin"] = 0.0, 2.0
        self.c2["transition"] = {"id": "t_glisse", "params": {"duree": 0.8}, "position": "avant"}
        self.assertAlmostEqual(_duree(self._exporter("glisse_avant.mp4")), 4.0, delta=0.12)

    def test_page_qui_se_tourne(self):
        self.assertIn("t_page", E.CATALOGUE)
        self.c2["transition"] = {"id": "t_page", "params": {"duree": 0.8}, "position": "centre"}
        self.assertGreater(os.path.getsize(self._exporter("page.mp4")), 1000)
        import numpy as np
        from app import generateurs as G
        img = np.full((90, 160, 3), 120, np.uint8)
        motif, n = G.page_tournee(tempfile.mkdtemp(), 160, 90, 10, 1.0, img)
        import cv2
        milieu = cv2.imread(motif % (n // 2), cv2.IMREAD_UNCHANGED)
        self.assertEqual(milieu.shape[2], 4)
        self.assertTrue((milieu[..., 3] == 0).any(), "le plan suivant apparaît dessous")
        self.assertTrue((milieu[..., 3] == 255).any())
        fin = cv2.imread(motif % (n - 1), cv2.IMREAD_UNCHANGED)
        self.assertLess(int((fin[..., 3] == 255).sum()), 20, "à la fin, la page est tournée")

    def test_bruitage_suit_la_transition(self):
        self.c2["transition"] = {"id": "t_page", "params": {"duree": 1.0}, "position": "centre"}
        c = B.poser_son_transition(self.p, self.c2)
        self.assertIsNotNone(c)
        self.assertAlmostEqual(c["debut"], 1.5, delta=0.01)
        self.assertTrue(os.path.exists(B.chemin("page")))
        B.poser_son_transition(self.p, self.c2)
        self.assertEqual(sum(1 for x in self.p.clips if x.get("son_de_transition") == self.c2["id"]), 1, "pas en double")
        self.c2["transition"] = {"id": "t_fondu_enchaine", "params": {"duree": 1.0}}
        self.assertIsNone(B.poser_son_transition(self.p, self.c2), "un fondu doux reste silencieux")
        self.assertFalse(any(x.get("son_de_transition") for x in self.p.clips))

    def test_goodie_sur_le_raccord(self):
        from app.editeur import placer_sur_raccord
        for k, a in (("avant", 7.0), ("centre", 8.5), ("apres", 10.0)):
            g = placer_sur_raccord({"debut": 0, "fin": 8}, 10.0, k, 3.0)
            self.assertEqual((g["debut"], g["fin"]), (a, a + 3.0))

    def test_pistes_video(self):
        self.assertEqual(MAX_PISTES["video"], 8)
        for _i in range(10):
            self.p.ajouter_piste("video")
        self.assertEqual(len(self.p.pistes_video()), 8)
        self.assertEqual(len(self.p.pistes_audio()), 1)


class TestMenuRaccord(unittest.TestCase):
    def test_voisin_et_menu(self):
        from app.timeline import Timeline
        d = tempfile.mkdtemp()
        p = Projet()
        v = commun.video_test(d, "t.mp4", duree=2)
        m = p.ajouter_media(v, moteur.sonder(v))
        c1 = p.ajouter_clip(m["id"], "video", 0, 0, 2)
        c2 = p.ajouter_clip(m["id"], "video", 2, 0, 2)
        tl = Timeline(p)
        tl.params = {"son_transitions": True, "placement_transition": "centre"}
        self.assertIs(tl.voisin_colle(c2, "gauche"), c1)
        self.assertIs(tl.voisin_colle(c1, "droite"), c2)
        self.assertIsNone(tl.voisin_colle(c1, "gauche"))
        tl._transition_raccord(c2, "t_glisse")
        self.assertEqual(c2["transition"]["position"], "centre")
        self.assertTrue(any(x.get("son_de_transition") == c2["id"] for x in p.clips))
        tl._placer_transition(c2, "avant")
        son = next(x for x in p.clips if x.get("son_de_transition") == c2["id"])
        self.assertLess(son["debut"], 2.0)
        tl._supprimer_transition(c2)
        self.assertFalse(any(x.get("son_de_transition") for x in p.clips))


if __name__ == "__main__":
    unittest.main()
