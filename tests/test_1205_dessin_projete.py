"""1.4.106 (Philippe, 11/12 : « Blender doit être utilisé et on colle le dessin du Piper sur le pantin de l'avion qui éclate ») :
le dessin d'un sujet est recadré, transmis au brouillon 3D, et l'IA marque les pièces qui le reçoivent. Le vrai rendu Blender
(dessin projeté depuis la caméra) est essayé par outils_dev/essai_blender.py (GitHub Actions)."""
import json, os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import brouillon3d as B3, motion_pro as MP
from test_1192_brouillon3d import faux_blender


def dessin(d):
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtCore import Qt, QRectF
    ch = os.path.join(d, "img_piper_plane.png")
    q = QImage(400, 300, QImage.Format_ARGB32)
    q.fill(Qt.transparent)
    p = QPainter(q)
    p.setBrush(QColor("#ffc21a"))
    p.setPen(Qt.NoPen)
    p.drawRect(QRectF(100, 100, 200, 60))
    p.end()
    q.save(ch)
    return ch


AVION = {"duree": 3, "cadence": 12, "taille": [320, 180], "principal": "fuselage",
         "objets": [{"id": "fuselage", "forme": "cylindre", "dims": [1, 1, 5], "dessin": "piper_plane", "cles": [{"t": 0, "pos": [0, 0, 1]}]},
                    {"id": "aile", "forme": "cube", "dims": [1, 7, 0.2], "cles": [{"t": 0, "pos": [0, 0, 1.3]}]},
                    {"id": "piste", "forme": "cube", "dims": [200, 20, 0.1], "cles": [{"t": 0, "pos": [0, 0, 0]}]}]}


class Dessin(unittest.TestCase):
    def test_recadre_et_aplati(self):
        from PySide6.QtGui import QImage
        d = tempfile.mkdtemp()
        s = B3.preparer_dessin(dessin(d), os.path.join(d, "o.png"))
        q = QImage(s)
        self.assertLess(abs(q.width() - 200), 12)                 # recadré sur le sujet
        self.assertLess(abs(q.height() - 60), 12)
        c = q.pixelColor(2, 2)
        self.assertEqual(c.alpha(), 255)                            # plus de transparence : pas de trou noir projeté
        self.assertGreater(c.red(), 200)
        self.assertIsNone(B3.preparer_dessin(os.path.join(d, "absent.png"), os.path.join(d, "x.png")))

    def test_marquage_de_repli(self):
        sc = B3.valider({"duree": 3, "objets": [{"id": "fuselage"}, {"id": "aile"}, {"id": "piste", "dims": [200, 20, 0.1]},
                                                  {"id": "pilote", "forme": "mannequin"}]})
        B3.marquer_dessin(sc, "piper_plane")
        marques = {o["id"] for o in sc["objets"] if o.get("dessin")}
        self.assertEqual(marques, {"fuselage", "aile"})            # ni la piste ni la personne
        sc2 = B3.valider(AVION)
        B3.marquer_dessin(sc2, "autre")                             # l'IA a déjà marqué : rien n'est ajouté
        self.assertEqual([o.get("dessin") for o in sc2["objets"]], ["piper_plane", None, None])

    def test_transmis_a_blender_et_garde(self):
        d = tempfile.mkdtemp()
        ch = dessin(d)
        vu = {}
        vrai = shutil.copy

        def capture(scene_json, sortie, params=None, progression=None, arret=None):
            vu["scene"] = json.load(open(scene_json, encoding="utf-8"))
            vu["existe"] = {k: os.path.exists(v) for k, v in vu["scene"].get("textures", {}).items()}
            return real(scene_json, sortie, params, progression, arret)
        from app import blender as BL
        real = BL.rendre
        params = {"blender_chemin": faux_blender(d)}
        with mock.patch.object(BL, "rendre", capture):
            r = B3.fabriquer(dict(AVION), os.path.join(d, "b.mp4"), params, dessins={"piper_plane": ch})
        self.assertEqual(vu["existe"], {"piper_plane": True})
        self.assertEqual(r["scene"]["fichiers_dessins"], {"piper_plane": ch})
        self.assertNotIn("textures", r["scene"])
        # corrigé : les dessins restent (l'IA réécrit la scène sans eux)
        with mock.patch("app.ia.demander", lambda *a, **k: {"duree": 3, "objets": [{"id": "fuselage", "dessin": "piper_plane"}],
                                                              "camera": {"cles": [{"t": 0, "pos": [6, -8, 3]}]}}):
            neuve = B3.corriger({}, r["scene"], "plus lent")
        self.assertEqual(neuve["fichiers_dessins"], {"piper_plane": ch})
        with mock.patch.object(BL, "rendre", capture):
            B3.fabriquer(neuve, os.path.join(d, "c.mp4"), params)
        self.assertEqual(vu["existe"], {"piper_plane": True})

    def test_plan_motion(self):
        d = tempfile.mkdtemp()
        ch = dessin(d)
        vu = {}

        def ecrire(params, desc, t, duree, objets_glb=None, dossiers_glb=(), personnages=None, dessins=None, images=None):
            vu.update(dessins=dessins, persos=personnages, desc=desc)
            return B3.valider(AVION)
        images = {"piper_plane": {"chemin": ch, "en": "yellow cartoon Piper"},
                  "maxime": {"chemin": ch, "en": "pilot", "fiche": "f", "genre_biblio": "personnage", "nom_biblio": "Maxime"}}
        plan = {"id": "plane_exploded", "en": "explodes", "duree": 7, "refs": ["piper_plane", "maxime"]}
        with mock.patch.object(B3, "ecrire", ecrire):
            gris = MP.scene_plan3d({"motion_pro_eclate": "avant"}, plan, (1280, 720), d, images)            # 1.4.109 : gris par défaut
            self.assertEqual(vu["dessins"], [])
            self.assertNotIn("fichiers_dessins", gris)
            self.assertIn("never one single box", vu.get("desc", ""))
            sc = MP.scene_plan3d({"motion_pro_habiller": True, "motion_pro_eclate": "avant"}, plan, (1280, 720), d, images)
        self.assertEqual(vu["dessins"], [("piper_plane", "yellow cartoon Piper")])      # pas la personne
        self.assertEqual(sc["fichiers_dessins"], {"piper_plane": ch})
        self.assertIn("DRAWINGS", B3._dessins(vu["dessins"]))


    def test_formes_profilees(self):
        """1.4.110 (Philippe, 13/12 : « le truc fabriqué en Blender faut l'améliorer ») : fuseau, aile, hélice, roue, capot."""
        from app import blender_scene as BS
        sc = B3.valider({"duree": 3, "objets": [{"id": f, "forme": f} for f in ("fuseau", "aile", "helice", "roue", "capot")]})
        self.assertEqual([o["forme"] for o in sc["objets"]], ["fuseau", "aile", "helice", "roue", "capot"])
        self.assertEqual(set(BS.FORMES_PROFILEES), {"fuseau", "aile", "helice", "roue", "capot"})
        self.assertIn('"fuseau" fuselage', B3.CONSIGNE_SCENE)


if __name__ == "__main__":
    unittest.main()
