"""1.4.144 (Philippe, 15/12 11h49) : Grok comme Gemini : si xAI sort un modèle plus récent, PhilCut le prend."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import generateurs_video as GV, ia, registre_ia as REG

LISTE = {"data": [{"id": "grok-4"}, {"id": "grok-imagine-image-2.0"}, {"id": "grok-imagine-image-3.0", "aliases": []},
                  {"id": "grok-imagine-video-1.5"}, {"id": "grok-imagine-video-2.0"}, {"id": "grok-imagine-video-2.5-preview"},
                  {"id": "grok-imagine-video-1.5-lite"}, {"id": "grok-imagine-video-2.0-lite"}]}


class GrokAuto(unittest.TestCase):
    def setUp(self):
        REG._trouves.clear()
        self.ancien = ia._http
        ia._http = lambda url, *a, **k: LISTE if url.endswith("/models") else {}

    def tearDown(self):
        ia._http = self.ancien
        REG._trouves.clear()

    def test_le_plus_recent(self):
        self.assertEqual(REG.modele("image_grok", {}, "k"), "grok-imagine-image-3.0")
        self.assertEqual(REG.modele("video_grok", {}, "k"), "grok-imagine-video-2.0")      # stable avant l'aperçu
        self.assertEqual(REG.modele("video_grok_lite", {}, "k"), "grok-imagine-video-2.0-lite")
        self.assertEqual(REG.modele("video_grok", {"modeles_ia": {"video_grok": "grok-imagine-video-1.5"}}, "k"),
                         "grok-imagine-video-1.5")                                      # le choix de l'utilisateur d'abord
        self.assertEqual(REG.modele("video_grok"), "grok-imagine-video-1.5")             # sans clef : la valeur livrée

    def test_hors_ligne(self):
        def panne(*a, **k):
            raise OSError("hors ligne")
        ia._http = panne
        self.assertEqual(REG.modele("video_grok", {}, "k2"), "grok-imagine-video-1.5")

    def test_video_envoyee_et_nom_montre(self):
        envoye = {}
        anc = GV._http_xai

        def faux(url, cle, corps=None, delai=120):
            if corps:
                envoye.update(corps)
                raise GV.ErreurGenerateur("arrêt du test")
            return {}
        GV._http_xai = faux
        try:
            m = GV.modele("grok-15", {})
            with self.assertRaises(GV.ErreurGenerateur):
                GV.generer_xai("k", m, "un avion", os.path.join(os.path.dirname(__file__), "_inexistant.mp4"), 5, params={})
        finally:
            GV._http_xai = anc
        self.assertEqual(envoye["model"], "grok-imagine-video-2.0")
        noms = {m["id"]: m["nom"] for m in GV.disponibles({"clef_xai": "k"})}
        self.assertIn("grok-imagine-video-2.0", noms.get("grok-15", ""))


if __name__ == "__main__":
    unittest.main()
