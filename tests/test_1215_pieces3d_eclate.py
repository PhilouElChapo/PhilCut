"""1.4.121 (Philippe, 13/12 20h55) : l'éclaté du brouillon 3D avec un objet 3D en vraies pièces fait d'après le dessin
(OmniPart sur fal.ai, 0,20 $ par sujet, prix annoncé, repris gratuitement ensuite)."""
import json, os, struct, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import pieces3d as P3, brouillon3d as B3, motion_pro as MP, registre_ia as REG


def faux_glb(chemin, n=3):
    js = json.dumps({"asset": {"version": "2.0"}, "meshes": [{"primitives": []}] * n,
                     "nodes": [{"mesh": i} for i in range(n)] + [{"children": list(range(n))}]}).encode()
    js += b" " * (-len(js) % 4)
    corps = struct.pack("<I4s", len(js), b"JSON") + js
    with open(chemin, "wb") as f:
        f.write(b"glTF" + struct.pack("<II", 2, 12 + len(corps)) + corps + b"\0" * 1200)
    return chemin


class Creation(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.img = os.path.join(self.d, "piper.png")
        import cv2, numpy as np
        cv2.imwrite(self.img, np.full((64, 96, 3), (30, 190, 250), np.uint8))

    def test_role_et_prix(self):
        self.assertEqual(REG.modele("pieces3d"), "fal-ai/omnipart")
        self.assertAlmostEqual(P3.PRIX, 0.20)

    def test_creer_puis_repris(self):
        from app import generateurs_video as V
        appels = []

        def fal(cle, point, corps, *a, **k):
            appels.append((point, corps["input_image_url"][:22]))
            return {"model_mesh": {"url": "https://x/exploded_parts.glb"}, "full_model_mesh": {"url": "https://x/m.glb"}}
        with mock.patch.object(P3, "dossier", lambda: self.d), mock.patch.object(V, "clef", lambda p, f: "k"), \
                mock.patch.object(V, "demande_fal", fal), mock.patch.object(V, "telecharger", lambda u, s: faux_glb(s, 5)):
            g = P3.creer({}, self.img)
            g2 = P3.creer({}, self.img)                         # même dessin : pas repayé
        self.assertEqual(g, g2)
        self.assertEqual(appels, [("fal-ai/omnipart", "data:image/png;base64,")])
        self.assertEqual(P3.compter(g), 5)

    def test_sans_clef(self):
        from app import generateurs_video as V
        with mock.patch.object(P3, "dossier", lambda: self.d), mock.patch.object(V, "clef", lambda p, f: ""):
            with self.assertRaises(RuntimeError):
                P3.creer({}, self.img)


class Scene(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.glb = faux_glb(os.path.join(self.d, "avion.glb"), 4)

    def _brut(self):
        return {"duree": 5, "objets": [{"id": "avion", "forme": "glb", "fichier": self.glb, "dims": [6, 6, 2],
                                        "cles": [{"t": 0, "pos": [0, 0, 1]}],
                                        "eclatement": [{"t": 1, "ecart": 0}, {"t": 2, "ecart": 9}, {"t": 4, "ecart": 0}]}],
                "camera": {"cles": [{"t": 0, "pos": [0, -10, 2], "vise": [0, 0, 1]}]}}

    def test_valider(self):
        s = B3.valider(self._brut(), [self.d])
        self.assertEqual(s["objets"][0]["forme"], "glb")
        self.assertEqual([k["ecart"] for k in s["objets"][0]["eclatement"]], [0, 3, 0])     # borné à 3
        s2 = B3.valider(self._brut(), [])                                                   # dossier non permis : jamais ouvert
        self.assertEqual(s2["objets"][0]["forme"], "cube")

    def test_consigne(self):
        t = B3._bibliotheque({"avion": {"fichier": self.glb, "nb": 4, "en": "yellow cartoon Piper"}})
        self.assertIn("ALREADY SPLIT INTO THEIR REAL PARTS", t)
        self.assertIn("eclatement", t)
        self.assertIn("(4 parts)", t)

    def test_scene_plan3d_et_correction(self):
        vu = {}

        def ecrire(params, desc, taille, duree, objets_glb=None, dossiers_glb=(), personnages=None, dessins=None, images=None):
            vu.update(objets_glb=objets_glb, dossiers=dossiers_glb, dessins=dessins)
            return B3.valider(self._brut(), dossiers_glb)
        plan = {"id": "avion_eclate", "en": "the plane lands then explodes into its parts", "duree": 5, "refs": ["avion"]}
        images = {"avion": {"chemin": self.glb, "en": "yellow cartoon Piper"}}
        with mock.patch.object(B3, "ecrire", ecrire):
            sc = MP.scene_plan3d({}, plan, (1280, 720), self.d, images, habiller=True, pieces={"avion": self.glb})
        self.assertEqual(vu["objets_glb"]["avion"]["nb"], 4)
        self.assertIn(self.d, vu["dossiers"])
        self.assertEqual(vu["dessins"], [])                     # rien à projeter : le GLB a déjà l'aspect du dessin
        self.assertTrue(sc["objets"][0].get("textures"))       # « plaquer les dessins » coché : textures du GLB gardées
        from app import ia
        with mock.patch.object(ia, "demander", lambda *a, **k: self._brut()):
            neuve = B3.corriger({}, sc, "plus lent")
        self.assertEqual(neuve["objets"][0]["forme"], "glb")    # la correction garde l'objet en pièces
        self.assertTrue(neuve["objets"][0].get("textures"))


class PrixEtReglage(unittest.TestCase):
    def test_prix(self):
        from app import generateurs_video as V
        prep = {"images": [{"id": "avion", "en": "plane"}, {"id": "pilote", "en": "p", "fiche": {}, "genre_biblio": "personnage"}],
                "plans3d": [{"id": "x", "en": "the plane explodes", "duree": 5, "refs": ["avion", "pilote"]}]}
        with mock.patch.object(V, "clef", lambda p, f: "k"), mock.patch.object(MP, "modele_guide", lambda p: {"nom": "k"}), \
                mock.patch.object(V, "prix_guide", lambda g, d: 1.0):
            avec = MP.prix(prep, "claude-sonnet-5-5", {"motion_pro_eclate": "avant"})["plans3d"]
            sans = MP.prix(prep, "claude-sonnet-5-5", {"motion_pro_eclate": "avant", "motion_pro_pieces": False})["plans3d"]
        self.assertAlmostEqual(avec - sans, 0.20)              # l'avion seulement, pas le pilote

    def test_refs_objets(self):
        d = tempfile.mkdtemp()
        f = faux_glb(os.path.join(d, "a.glb"))
        imgs = {"avion": {"chemin": f}, "pilote": {"chemin": f, "fiche": {}, "genre_biblio": "personnage"},
                "logo": {"chemin": f, "telle": True}}
        self.assertEqual(MP.refs_objets({"refs": ["avion", "pilote", "logo"]}, imgs), ["avion"])

    def test_case(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = DialogueMotionLibre(ed)
        self.assertTrue(dl.pro_pieces.isChecked())
        self.assertIn("OmniPart", dl.pro_pieces.text())
        dl.pro_pieces.setChecked(False)
        self.assertFalse(ed.params["motion_pro_pieces"])
        dl.close()


if __name__ == "__main__":
    unittest.main()
