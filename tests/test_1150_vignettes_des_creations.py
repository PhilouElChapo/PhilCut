"""1.4.33 (Philippe, 02/12 00h40 : « pourquoi je ne vois pas les images sur la timeline, alors que si j'importe on les voit ») :
un plan posé par une création (assistant, séquence IA, motion…) n'avait ni bande de vignettes ni copie légère ; seuls les
fichiers importés en recevaient."""
import os
import time
import unittest

import commun
from app import moteur, prolonger

app = commun.application()


class TestVignettesDesCreations(unittest.TestCase):
    def test_un_plan_pose_recoit_ses_vignettes(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = commun.dossier_temporaire() if hasattr(commun, "dossier_temporaire") else __import__("tempfile").mkdtemp()
        video = os.path.join(d, "plan_cree.mp4")
        moteur.lancer(["-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=1.5", "-pix_fmt", "yuv420p", video])
        ci = prolonger.poser(ed.projet, {"debut": 0.0, "piste": "video"}, video, "debut", "plan créé")
        m = ed.projet.media(ci["media"])
        self.assertFalse(m.get("vignettes"))
        ed.rafraichir()
        fin = time.time() + 30
        while time.time() < fin and not m.get("vignettes"):
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(m.get("vignettes") and os.path.exists(m["vignettes"]), "la bande de vignettes est faite en tâche de fond")
        ed.rafraichir()                                    # rien n'est relancé une seconde fois
        self.assertFalse(getattr(ed, "_medias_en_cours", set()))


if __name__ == "__main__":
    unittest.main()
