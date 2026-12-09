"""1.4.82 : effets IA façon CapCut — une image refaite par Gemini ou Grok dans un style, une partie de vidéo refaite par
Grok. Les IA sont remplacées ici par de fausses fonctions ; rien ne part sur le réseau."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import creatif as CR, effets_ia as EI


class EffetsCapCut(unittest.TestCase):
    def setUp(self):
        self.dos = tempfile.mkdtemp()
        self.src = os.path.join(self.dos, "src.png")
        cv2.imwrite(self.src, np.full((120, 200, 3), 90, np.uint8))

    def _png(self, l, h):
        return cv2.imencode(".png", np.full((h, l, 3), 200, np.uint8))[1].tobytes()

    def test_image_gemini_remise_a_la_taille(self):
        from app import ia
        vu = {}
        def faux(params, octets, consigne, zones_png=None):
            vu["c"] = consigne
            return self._png(400, 240)
        sortie = os.path.join(self.dos, "g.png")
        with mock.patch.object(ia, "retoucher_image", faux):
            CR.image_cloud("a watercolour", sortie, {}, self.src, "gemini", force=0.9)
        self.assertIn("watercolour", vu["c"])
        self.assertIn("strongly", vu["c"])
        self.assertEqual(cv2.imread(sortie).shape[:2], (120, 200))

    def test_image_grok_et_reponse_vide(self):
        from app import ia
        vu = {}
        def faux(params, consigne, images, legendes=None):
            vu["c"], vu["i"] = consigne, images
            return self._png(200, 120)
        sortie = os.path.join(self.dos, "k.png")
        with mock.patch.object(ia, "generer_image_refs_grok", faux):
            CR.image_cloud("anime", sortie, {}, self.src, "grok", force=0.2)
        self.assertTrue(vu["c"].startswith("<IMAGE_0>"))
        self.assertIn("subtly", vu["c"])
        self.assertEqual(vu["i"], [self.src])
        with mock.patch.object(ia, "generer_image_refs_grok", lambda *a, **k: b"rien"):
            with self.assertRaises(CR.ErreurCreatif):
                CR.image_cloud("anime", sortie, {}, self.src, "grok")
        with self.assertRaises(CR.ErreurCreatif):
            CR.image_cloud("anime", sortie, {}, "", "grok")

    def test_video_grok_coupe_puis_envoie(self):
        from app import generateurs_video as V, moteur
        v = os.path.join(self.dos, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=160x120:d=3:r=10", "-pix_fmt", "yuv420p", v])
        vu = {}
        def faux(params, video, consigne, sortie, progression=None, arret=None):
            vu["d"] = moteur.sonder(video)["duree"]
            vu["c"] = consigne
            return sortie
        with mock.patch.object(V, "retoucher_xai", faux):
            r = CR.video_grok(v, 1.0, 1.5, "claymation", os.path.join(self.dos, "o.mp4"), {})
        self.assertTrue(r.endswith("o.mp4"))
        self.assertAlmostEqual(vu["d"], 1.5, delta=0.2)
        self.assertEqual(vu["c"], "claymation")

    def test_catalogue_grok_video(self):
        ids = [e["id"] for e in EI.EFFETS if e["moteur"] == "grok_video"] if hasattr(EI, "EFFETS") else []
        for i in ("g_anime", "g_3d", "g_libre"):
            self.assertIn(i, ids)
        e = next(e for e in EI.EFFETS if e["id"] == "g_anime")
        ok, _m = EI.disponible(e, {})
        self.assertFalse(ok)                                   # sans clef xAI : pas disponible, message clair

    def test_combo_fait_par(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        ed = f.nouveau_projet("16:9")
        from app.dialogues_creatif import DialogueAtelierIA
        dl = DialogueAtelierIA(ed, "image")
        dl.show()
        app.processEvents()
        vus = []
        for r in range(dl.liste.count()):
            dl.liste.setCurrentRow(r)
            e = dl.effet()
            if e["moteur"] == "image" and not e.get("sans_source"):
                vus.append(e)
                self.assertTrue(dl.ou.isVisible())
                break
        self.assertTrue(vus)
        e = vus[0]
        dl.ou.setCurrentIndex(dl.ou.findData("gemini"))
        ed.params["clef_gemini"] = ""
        self.assertFalse(dl._disponible(e)[0])
        ed.params["clef_gemini"] = "x"
        self.assertTrue(dl._disponible(e)[0])
        ed.params["clef_gemini"] = ""
        dl.ou.setCurrentIndex(0)
        self.assertEqual(dl._ou(e), "local")
        from app.widgets import debordements
        self.assertEqual(debordements(dl), [])
        dl.close()
        f.close()


if __name__ == "__main__":
    unittest.main()
