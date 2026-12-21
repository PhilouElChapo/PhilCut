"""1.4.172 : look « Cinéma réaliste (film) » avec comparaison avant / après moitié-moitié."""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import effets as E, export, moteur
from app.projet import Projet


class CinemaFilm(unittest.TestCase):
    def test_look_et_comparaison(self):
        self.assertIn("cinema_film", E.CATALOGUE)
        self.assertIn("cinema", E.CATALOGUE)                       # l'ancien look reste
        d = tempfile.mkdtemp(prefix="philcut-t1258-")
        try:
            v = os.path.join(d, "v.mp4")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=2:r=25", "-pix_fmt", "yuv420p", v])
            sorties = {}
            for comp in (False, True):
                p = Projet("16:9")
                m = p.ajouter_media(v, moteur.sonder(v))
                p.ajouter_clip(m["id"], "video", 0.0)
                p.clips[0]["effets"] = [{"id": "cinema_film", "params": {"comparer": comp}}]
                s = os.path.join(d, f"o{comp}.mp4")
                ex = export.Exportateur(p, s, "whatsapp", qualite="allegee", encodeur="libx264", params={})
                try:
                    ex.lancer()
                    sorties[comp] = [f for f in ex.filtres if "vignette" in f or "hstack" in f]
                finally:
                    ex.nettoyer()
                self.assertAlmostEqual(moteur.sonder(s)["duree"], 2.0, delta=0.3)
            self.assertTrue(any("vignette" in f for f in sorties[False]))
            self.assertFalse(any("hstack" in f for f in sorties[False]))
            self.assertTrue(any("hstack" in f for f in sorties[True]))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
