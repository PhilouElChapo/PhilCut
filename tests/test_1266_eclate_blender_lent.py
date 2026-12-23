"""1.4.188 (Philippe, 23/12 11h29) : l'éclaté dans le motion design se fait par Blender, lentement, avec les vraies pièces de mon image."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import brouillon3d as B3, generateurs_video as GV, motion_pro as MP, moteur
from test_1215_pieces3d_eclate import faux_glb


def film(ch, s=2):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=640x360:d={s}:r=24", "-pix_fmt", "yuv420p", ch])
    return ch


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1266-")
        self.glb = faux_glb(os.path.join(self.d, "a.glb"), 4)
        self.scene = B3.valider({"duree": 5, "objets": [
            {"id": "piper", "forme": "glb", "fichier": self.glb, "dims": [6, 6, 2], "textures": True, "cles": [{"t": 0, "pos": [0, 0, 1], "rot": [0, 0, 10]}],
             "eclatement": [{"t": t, "ecart": e} for t, e in ((0, 0), (1, 0), (2, 1), (3, 1), (4, 0), (5, 0))]},
            {"id": "hangar", "forme": "cube", "dims": [5, 5, 5], "couleur": "#cc4400", "cles": [{"t": 0, "pos": [20, 20, 2]}]}],
            "camera": {"cles": [{"t": 0, "pos": [0, -9, 3], "vise": [0, 0, 1]}, {"t": 5, "pos": [1, -9, 3], "vise": [0, 0, 1]}]}}, (self.d,))


class Rythme(Base):
    def test_ralenti_sans_allonger_les_pauses(self):
        s = B3.rythmer(self.scene)
        self.assertEqual([c["t"] for c in s["objets"][0]["eclatement"]], [0, 1, 3.2, 4.2, 6.4, 7.4])
        self.assertEqual((s["duree"], s["camera"]["cles"][-1]["t"]), (7.4, 7.4))
        self.assertIs(B3.rythmer(s), s)                                       # déjà lent : rien ne change

    def test_eclate_en_formes_simples(self):
        s = dict(self.scene, objets=[self.scene["objets"][1]])
        self.assertEqual(B3.rythmer(s, "the plane explodes into parts")["duree"], 7.0)
        self.assertEqual(B3.rythmer(s, "the camera turns")["duree"], 5.0)

    def test_duree_et_prix_prevus(self):
        r = MP.lire_preparation({"plans3d": [{"id": "e", "en": "exploded view of the Piper", "duree": 4}]}, set(), avec_3d=True)
        self.assertEqual(r["plans3d"][0]["duree"], 7)

    def test_etirer_et_tourner(self):
        self.assertEqual(B3.etirer(self.scene, 10)["objets"][0]["eclatement"][2]["t"], 4.0)
        self.assertEqual(B3.tourner(self.scene)["objets"][0]["cles"][0]["rot"][2], 100)
        g = B3.en_gris(self.scene)
        self.assertNotEqual(g["objets"][1]["couleur"], "#cc4400")             # le reste est gris, les pièces gardent leurs couleurs


class Finition(Base):
    def test_rendu_pose_sur_le_decor(self):
        dec, suj = os.path.join(self.d, "decor.png"), os.path.join(self.d, "piper.png")
        cv2.imwrite(dec, np.full((90, 160, 3), (200, 120, 60), np.uint8))
        cv2.imwrite(suj, np.full((90, 160, 3), 200, np.uint8))
        vus = []

        def rendre(scene, dossier, *a):
            import json
            sc = json.load(open(scene, encoding="utf-8"))
            vus.append(sc)
            L, H = sc["taille"]
            for k in (1, 2):
                im = np.zeros((H, L, 4), np.uint8)
                im[H // 3:H // 2, L // 3:L // 2] = (100, 100, 100, 255)
                cv2.imwrite(os.path.join(dossier, f"img_{k:04d}.png"), im)
            json.dump({"images": [{}, {}]}, open(os.path.join(dossier, "positions.json"), "w"))
        images = {"decor": {"chemin": dec, "decor": True}, "piper": {"chemin": suj, "telle": True}}
        br = {"scene": self.scene, "video": "b.mp4", "finition": "blender"}
        with mock.patch("app.blender.rendre", rendre):
            r = MP.filmer_plan3d({}, {"id": "e", "en": "x", "refs": ["piper"], "duree": 9}, br, images, self.d)
        self.assertEqual([o["id"] for o in vus[0]["objets"]], ["piper"])      # le hangar en volumes s'en va
        self.assertTrue(vus[0]["fond_transparent"] and vus[0]["rendu_final"] and max(vus[0]["taille"]) == 1920)
        img = cv2.VideoCapture(r["chemin"]).read()[1]
        H, L = img.shape[:2]
        self.assertGreater(int(img[int(H * .4), int(L * .4), 2]), 165)        # aussi clair que mon image (190 au plus)
        self.assertLess(abs(int(img[10, 10, 0]) - 200), 14)                   # le décor derrière
        self.assertEqual((r["role"], r["modele"]), ("plan", "blender"))

    def test_embellir_garde_les_formes(self):
        vus = []
        v = film(os.path.join(self.d, "v.mp4"))
        with mock.patch.object(MP, "rendu_blender", lambda *a, **k: {"video": v, "scene": self.scene, "positions": {}}), \
                mock.patch.object(GV, "retoucher_xai", lambda p, ch, c, s, *a, **k: vus.append((ch, c, k)) or s):
            r = MP.filmer_plan3d({"clef_xai": "k"}, {"id": "e", "en": "cartoon Piper", "refs": []}, {"scene": self.scene, "video": "b", "finition": "embellir"}, {}, self.d)
        self.assertEqual(vus[0][0], v)
        self.assertIn("keeps exactly its shape", vus[0][1])
        self.assertTrue(r["chemin"].endswith("_embelli.mp4"))

    def test_fenetre(self):
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        br = {"video": film(os.path.join(self.d, "b.mp4")), "scene": self.scene, "positions": {}}
        d = DialogueBrouillon3D(None, {"clef_xai": "k"}, br, "Piper", GV.guide("grok-guide"), 5, self.d)
        d.regler({"en": "x", "refs": ["piper"]}, {})
        self.assertFalse(d.b_blender.isHidden() or d.b_embellir.isHidden() or d.b_tourner.isHidden())
        self.assertTrue(d.b_ok.isHidden())                                    # Grok ne reçoit pas mon image : pas proposé pour refilmer
        d.modele = GV.guide("seedance-guide")
        d._finitions()
        self.assertIn("1,90", d.b_ok.text())
        d.duree.setValue(9.0)
        self.assertFalse(d.b_ok.isHidden())
        with mock.patch.object(d, "changer_scene") as c:
            d.appliquer_duree()
        self.assertEqual(c.call_args[0][0]["duree"], 9.0)
        d.b_blender.click()
        self.assertEqual(d.brouillon["finition"], "blender")
        self.assertLess(d.minimumSizeHint().width(), 980)


if __name__ == "__main__":
    unittest.main()
