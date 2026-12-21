"""1.4.132 (Philippe, 14/12 15h25 : « c'est l'histoire du Blender ») : l'éclaté d'une photo par la vraie 3D — pièces par
OmniPart, Blender qui les écarte (en pile ou en explosion) et rend l'image ou la vidéo, puis l'IA qui repeint d'après la photo.
Blender et les IA sont remplacés par des doublures ici ; Blender est essayé pour de vrai par essai_blender.py (CI)."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_image as AI, brouillon3d as B3, eclate_3d as E3, pieces3d as P3


def photo():
    img = np.full((300, 400, 4), 255, np.uint8)
    img[:, :, :3] = (30, 30, 30)
    img[60:250, 120:280, :3] = (60, 150, 220)
    return img


class Brique(unittest.TestCase):
    def test_scene(self):
        d = tempfile.mkdtemp(prefix="philcut-t1229-")
        glb = os.path.join(d, "o.glb")
        open(glb, "wb").close()
        sc = E3.scene(glb, (400, 300), "#1e1e1e", 1.0, "pile", 90, 0.38)
        v = B3.valider(sc, [d])
        o = v["objets"][0]
        self.assertEqual((o["forme"], o["eclatement_axe"], o["textures"]), ("glb", "z", True))
        self.assertFalse(v["sol"])
        self.assertEqual(v["taille"], [426, 320])                 # format de la photo, au moins 320
        self.assertAlmostEqual(v["camera"]["cles"][0]["pos"][0], 3.2, places=3)     # vue de droite
        self.assertEqual([c["ecart"] for c in o["eclatement"]], [1.0, 1.0])
        sv = B3.valider(E3.scene(glb, (1920, 1080), "#000000", 1.2, "explosion", video=True), [d])
        self.assertNotIn("eclatement_axe", sv["objets"][0])
        self.assertEqual(sv["taille"], [1280, 720])
        self.assertEqual([c["ecart"] for c in sv["objets"][0]["eclatement"]], [0, 0, 1.2, 1.2])
        self.assertEqual(E3.couleur_fond(photo()), "#1e1e1e")
        self.assertTrue(v["fond_transparent"] and v["couleurs_exactes"])
        rgba = np.zeros((10, 10, 4), np.uint8)
        rgba[2:5, 2:5] = (0, 0, 255, 255)
        ch = AI.ecrire(rgba, os.path.join(d, "r.png"))
        lu = E3._lire(ch, "#102030")
        self.assertEqual(tuple(int(x) for x in lu[0, 0]), (48, 32, 16, 255))        # le fond de la photo (BGR)
        self.assertEqual(tuple(int(x) for x in lu[3, 3, :3]), (0, 0, 255))

    def test_sujet_et_realiser(self):
        d = tempfile.mkdtemp(prefix="philcut-t1229-")
        m = np.zeros((300, 400), np.uint8)
        m[60:250, 120:280] = 255
        s = AI.lire(E3.sujet_pour_pieces(photo(), m, d))
        self.assertEqual(s.shape[:2], (190, 160))
        vu = {}

        def faux(params, png, consigne, png2=None, modeles=None):
            vu.update(consigne=consigne, deux=png2 is not None)
            return AI.png(np.full((100, 100, 4), 200, np.uint8))
        with mock.patch("app.ia.retoucher_image", faux):
            r = E3.realiser({}, np.zeros((320, 426, 4), np.uint8), photo(), "gemini", d)
        self.assertEqual(r.shape[:2], (320, 426))
        self.assertTrue(vu["deux"] and "EXACTLY the position" in vu["consigne"])


class Fenetre(unittest.TestCase):
    def _attendre(self, cond, s=20):
        t0 = time.time()
        while not cond() and time.time() - t0 < s:
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(cond())

    def test_parcours(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1229-")
        dlg = DialogueAtelierImage(None, AI.ecrire(photo(), os.path.join(d, "b.png")), params={})
        self.assertFalse(dlg.b_e3d_refaire.isEnabled())
        m = np.zeros((300, 400), np.uint8)
        m[60:250, 120:280] = 255
        dlg.toile.poser_masque(m)
        dlg._confirmer = lambda *a, **k: True
        dlg._test_sans_question = True
        dlg._choisir_vue = lambda faces: 2                        # « de dos »
        rendus = []

        def faux_image(params, glb, taille, fond, ecart, mvt, az, H, progression=None, arret=None):
            rendus.append((glb, taille, fond, round(ecart, 2), mvt, az, H))
            return np.full((320, 426, 4), 120, np.uint8)
        with mock.patch.object(P3, "creer", lambda *a, **k: "/x/objet.glb"), \
                mock.patch("app.blender.trouver", lambda p=None: "/bin/blender"), \
                mock.patch.object(E3, "vues", lambda *a, **k: [np.zeros((48, 48, 4), np.uint8)] * 4), \
                mock.patch.object(E3, "image", faux_image):
            dlg.eclater_3d()
            self._attendre(lambda: bool(rendus) and dlg.img.shape[:2] == (320, 426))
            self.assertEqual(rendus[0][:3], ("/x/objet.glb", (400, 300), "#1e1e1e"))
            self.assertEqual((rendus[0][4], rendus[0][5]), ("pile", 180))
            self.assertTrue(dlg.b_e3d_reel.isEnabled())
            dlg.s_ecart.setValue(100)
            dlg.c_mouvement.setCurrentIndex(dlg.c_mouvement.findData("explosion"))
            n0 = len(dlg.historique)
            dlg.rendre_3d()
            self._attendre(lambda: len(rendus) == 2 and len(dlg.historique) == n0 + 1)
            self.assertEqual((rendus[1][3], rendus[1][4]), (1.5, "explosion"))
        vus = {}

        def faux_realiser(params, rendu, photo_, mot, resolution="1K"):
            vus["reso"] = resolution
            return np.full(rendu.shape, 210, np.uint8)
        dlg.c_texture.setCurrentIndex(dlg.c_texture.findData("2K"))         # 1.4.171 : textures fines au clic
        with mock.patch.object(E3, "realiser", faux_realiser), \
                mock.patch.object(E3, "controler_realiste", lambda *a, **k: (False, ["Le pain du haut est déformé."], 6)):
            dlg.realiser_3d()
            self._attendre(lambda: int(dlg.img[5, 5, 0]) == 210)
            self._attendre(lambda: "déformé" in dlg.etat.text())
        self.assertEqual(vus["reso"], "2K")
        self.assertEqual(int(dlg.img[5, 5, 0]), 210)
        self.assertEqual(dlg.c_ref.currentData(), "etape")       # avant / après avec le rendu 3D
        dlg.revenir()
        self.assertEqual(int(dlg.img[5, 5, 0]), 120)
        vus = []
        dlg.hote.garder_video = vus.append
        with mock.patch.object(E3, "video", lambda params, glb, taille, fond, sortie, *a, **k: sortie):
            dlg.video_3d(os.path.join(d, "v.mp4"))
            self._attendre(lambda: bool(vus))


if __name__ == "__main__":
    unittest.main()
