"""1.4.52 (Philippe, 05/12 23h10, après le tarmac) : composer les images de départ avec 8 images de référence (Gemini récent)
ou avec Grok Imagine Image (5 images), au choix ; Omni passe en 1.2."""
import base64
import os
import tempfile
import unittest

import commun  # noqa: F401
from app import generateurs_video as GV, ia
from app import fabrique as F


def _png(chemin, l=64, h=36):
    from PySide6.QtGui import QImage, QColor
    img = QImage(l, h, QImage.Format_RGB32)
    img.fill(QColor(120, 90, 60))
    img.save(chemin)
    return chemin


class TestGeminiHuitImages(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.images = [_png(os.path.join(self.d, f"r{k}.png")) for k in range(9)]
        self.anc = (ia._http, ia.modeles_image_gemini, ia._verifier_format)
        self.envois = []
        ia._verifier_format = lambda params, octets, f, m, d: octets

        def http(url, corps=None, delai=0):
            self.envois.append((url, corps))
            return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"PNG").decode()}}]}}]}
        ia._http = http

    def tearDown(self):
        ia._http, ia.modeles_image_gemini, ia._verifier_format = self.anc

    def _nb(self, corps):
        return sum(1 for p in corps["contents"][0]["parts"] if "inline_data" in p)

    def test_modele_recent_huit_images(self):
        ia.modeles_image_gemini = lambda clef: ["gemini-3.1-flash-image", "gemini-2.5-flash-image"]
        self.assertEqual(ia.max_refs_image({"clef_gemini": "k"}), 8)
        ia.generer_image_refs({"clef_gemini": "k"}, "compose", self.images)
        self.assertEqual(self._nb(self.envois[-1][1]), 8)

    def test_ancien_modele_quatre(self):
        ia.modeles_image_gemini = lambda clef: ["gemini-2.5-flash-image"]
        self.assertEqual(ia.max_refs_image({"clef_gemini": "k"}), 4)
        ia.generer_image_refs({"clef_gemini": "k"}, "compose", self.images)
        self.assertEqual(self._nb(self.envois[-1][1]), 4)


class TestGrokCompose(unittest.TestCase):
    def test_corps_grok(self):
        d = tempfile.mkdtemp()
        images = [_png(os.path.join(d, f"r{k}.png")) for k in range(7)]
        envois = []
        anc = GV._http_xai

        def http(url, cle, corps=None, delai=120):
            envois.append((url, corps))
            return {"data": [{"b64_json": base64.b64encode(b"JPEGDATA").decode()}]}
        GV._http_xai = http
        try:
            r = ia.generer_image_refs({"clef_xai": "xai-k"}, "Nobody else appears. Two women smile.", images,
                                      legendes=["the last frame", "model sheet of Character C"], moteur="grok")
        finally:
            GV._http_xai = anc
        url, corps = envois[-1]
        self.assertTrue(url.endswith("/v1/images/edits"))
        self.assertEqual(corps["model"], "grok-imagine-image-2.0")
        self.assertEqual(len(corps["images"]), 5, "5 images au plus pour Grok Imagine Image")
        self.assertIn("<IMAGE_0> is the last frame", corps["prompt"])
        self.assertNotIn("Nobody else appears", corps["prompt"], "dit par l'affirmative")
        self.assertEqual(r, b"JPEGDATA")
        self.assertEqual(ia.max_refs_image({}, "grok"), 5)

    def test_sans_clef_xai_gemini(self):
        from app import assistant_creation as A
        self.assertEqual(A.compositeur({"compositeur": "grok"}, {}), "gemini")
        self.assertEqual(A.compositeur({"compositeur": "grok"}, {"clef_xai": "x"}), "grok")
        self.assertEqual(A.compositeur({}, {"clef_xai": "x", "assistant_compositeur": "grok"}), "grok")


class TestOmni12(unittest.TestCase):
    def test_modeles_et_prix(self):
        for i in ("omni-360p", "omni-720p", "omni-1080p"):
            self.assertEqual(GV.modele(i)["modele"], "gemini-omni-1.2-flash")
            self.assertEqual(GV.modele(i)["repli"], "gemini-omni-1.1-flash")
        self.assertEqual(GV.modele("omni-720p")["prix_s"], 0.07)
        self.assertEqual(GV.modele("omni12-720p")["id"], "omni-720p", "ancien identifiant repris")
        self.assertEqual(F.MODELE_VIDEO, "gemini-omni-1.2-flash")
        self.assertEqual(F.prix_veo("gemini-omni-1.1-flash@720p", 8), F.prix_veo("gemini-omni-1.2-flash@720p", 8))


if __name__ == "__main__":
    unittest.main()
