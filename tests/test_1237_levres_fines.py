"""1.4.142 : lèvres par le cloud au choix (LatentSync, lipsync-2, lipsync-2-pro, sync-3), extrait de voix de 30 s."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app import clip_groupe as CG, levres as LV, voix_clone as VC, catalogue_ia as CI


class Moteurs(unittest.TestCase):
    def test_liste_et_prix(self):
        self.assertEqual(LV.CLOUD_VIDEO, ("latentsync", "lipsync2", "lipsync2pro", "sync3"))
        self.assertEqual(LV.prix("lipsync2pro", 60), 5.0)
        self.assertEqual(LV.prix("sync3", 60), 8.0)
        self.assertEqual(LV.prix("lipsync2", 60), 3.0)
        self.assertEqual(LV.prix("latentsync", 10), 0.2)
        for k in LV.CLOUD_VIDEO:
            self.assertIn("levres_" + k, CI.SERVICES)
            self.assertTrue(LV.moteur_ia(k)["modele"].startswith("fal-ai/"))

    def test_moteur_du_clip(self):
        self.assertEqual(CG.moteur_levres({}), "latentsync")
        self.assertEqual(CG.moteur_levres({"levres_moteur": "sync3"}), "sync3")
        self.assertEqual(CG.moteur_levres({"levres_moteur": "inconnu"}), "latentsync")

    def test_mode_sync(self):
        envoye = {}
        from app import generateurs_video as GV, moteur
        anciens = (GV.clef, GV.televerser, GV.attendre_fal, moteur.sonder)
        try:
            GV.clef = lambda p, f: "x"
            GV.televerser = lambda c, f: "url:" + os.path.basename(f)
            GV.attendre_fal = lambda c, m, corps, s, **k: envoye.update(m=m, corps=corps) or s
            moteur.sonder = lambda f: {"duree": 5.0}
            LV.fabriquer({}, "sync3", "a.wav", "s.mp4", video="v.mp4")
        finally:
            GV.clef, GV.televerser, GV.attendre_fal, moteur.sonder = anciens
        self.assertEqual(envoye["m"], "fal-ai/sync-lipsync/v3")
        self.assertEqual(envoye["corps"]["sync_mode"], "cut_off")


class Voix30(unittest.TestCase):
    def test_trente_secondes(self):
        self.assertEqual(VC.REF_MAX, 30.0)


if __name__ == "__main__":
    unittest.main()
