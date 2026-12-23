"""1.4.88 : brouillon 3D (Blender) qui guide le modèle vidéo, et son mélange à l'animation libre (plan plein cadre sous
l'animation, positions du sujet données à l'IA). Blender est remplacé par un faux programme ; le vrai est essayé par
outils_dev/essai_blender.py (GitHub Actions). Si le module bpy est là (poste de développement), la vraie scène est rendue."""
import copy, json, os, stat, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from app import brouillon3d as B3, blender as BL

FAUX = r'''#!/usr/bin/env python3
import json, os, sys, zlib, struct
a = sys.argv[sys.argv.index("--") + 1:]
scene = json.load(open(a[0]))
n = max(2, round(scene["duree"] * scene["cadence"]))
L, H = scene["taille"]
def png(ch, v):
    raw = b"".join(b"\x00" + bytes([v, 90, 160]) * L for _ in range(H))
    def bloc(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(ch, "wb").write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", L, H, 8, 2, 0, 0, 0))
                         + bloc(b"IDAT", zlib.compress(raw)) + bloc(b"IEND", b""))
pos = {"cadence": scene["cadence"], "images": []}
for k in range(1, n + 1):
    png(os.path.join(a[1], "img_%04d.png" % k), int(255 * k / n))
    x = 0.3 + 0.4 * k / n
    pos["images"].append({scene["principal"]: [x, 0.5, x - 0.1, 0.4, x + 0.1, 0.6]})
    print("PHILCUT_IMAGE %d/%d" % (k, n), flush=True)
json.dump(pos, open(os.path.join(a[1], "positions.json"), "w"))
'''


def faux_blender(d):
    ch = os.path.join(d, "blender")
    with open(ch, "w") as f:
        f.write(FAUX.replace("#!/usr/bin/env python3", "#!" + sys.executable))
    os.chmod(ch, os.stat(ch).st_mode | stat.S_IEXEC)
    return ch


class Scene(unittest.TestCase):
    def test_valider(self):
        d = tempfile.mkdtemp()
        glb_ok = os.path.join(d, "avion.glb")
        open(glb_ok, "wb").write(b"glTF")
        s = B3.valider({"duree": 99, "taille": [5000, 100], "objets": [
            {"id": "Aile G!", "forme": "cube", "dims": [1, 2, "x"], "couleur": "rouge", "parent": "aile_g",
             "cles": [{"t": 50, "pos": [1, 2, 3]}, {"t": -1, "rot": [0, 0, 1e9]}]},
            {"id": "aile_g", "forme": "glb", "fichier": "/etc/passwd"},
            {"id": "avion", "forme": "glb", "fichier": glb_ok},
            {"id": "a", "parent": "b"}, {"id": "b", "parent": "a"}],
            "camera": {"cles": [{"t": 1, "pos": [1, 1, 1], "focale": 9999}]}}, [d])
        self.assertEqual(s["duree"], 15.0)
        self.assertEqual(s["taille"], [1920, 320])
        ids = [o["id"] for o in s["objets"]]
        self.assertEqual(ids[:2], ["aile_g", "aile_g_2"])
        self.assertEqual(s["objets"][0]["couleur"], "#9a9a9a")
        self.assertIsNone(s["objets"][0]["parent"])                         # son propre nom : pas de parent
        self.assertEqual(s["objets"][1]["forme"], "cube")                   # fichier hors de la bibliothèque : jamais ouvert
        self.assertEqual(s["objets"][2]["fichier"], os.path.realpath(glb_ok))
        self.assertTrue(s["objets"][3]["parent"] is None or s["objets"][4]["parent"] is None)   # pas de boucle
        self.assertEqual(s["objets"][0]["cles"][0]["t"], 0.0)
        self.assertLessEqual(abs(s["objets"][0]["cles"][0]["rot"][2]), 3600)
        self.assertEqual(s["camera"]["cles"][0]["focale"], 200)
        with self.assertRaises(B3.ErreurScene):
            B3.valider({"objets": []})
        m = B3.exemple_montre()
        self.assertEqual(m["principal"], "boitier")
        self.assertEqual(len(m["objets"]), 9)

    def test_rendu_par_blender(self):
        d = tempfile.mkdtemp()
        params = {"blender_chemin": faux_blender(d)}
        sc = B3.exemple_montre()
        sc["taille"], sc["cadence"], sc["duree"] = [320, 180], 12, 3
        vu = []
        r = B3.fabriquer(sc, os.path.join(d, "b.mp4"), params, lambda f, t="": vu.append(f))
        from app import moteur
        self.assertAlmostEqual(moteur.sonder(r["video"])["duree"], 3.0, delta=0.2)
        self.assertTrue(os.path.exists(r["premiere"]) and os.path.exists(r["derniere"]))
        self.assertAlmostEqual(vu[-1], 1.0)
        self.assertAlmostEqual(B3.position(r["positions"], 3.0, "boitier")[0], 0.7, delta=0.01)
        self.assertIsNone(B3.position(r["positions"], 1.0, "inconnu"))
        with self.assertRaises(RuntimeError):
            BL.rendre(os.path.join(d, "absent.json"), d, params)            # l'erreur de Blender remonte, lisible

    def test_adresses(self):
        self.assertEqual(BL.adresse("5.3.1", "windows"),
                         "https://download.blender.org/release/Blender5.3/blender-5.3.1-windows-x64.zip")
        self.assertTrue(BL.adresse("5.3.1", "linux").endswith("blender-5.3.1-linux-x64.tar.xz"))
        with mock.patch.object(BL, "dossier", lambda: tempfile.mkdtemp()), mock.patch.object(BL, "_installes_poste", lambda: []):
            self.assertEqual(BL.trouver({}), "")

    @unittest.skipUnless(__import__("importlib").util.find_spec("bpy"), "module bpy absent (Blender : essai réel séparé)")
    def test_vraie_scene(self):
        import bpy
        from app import blender_scene as S
        d = tempfile.mkdtemp()
        sc = B3.exemple_montre()
        sc["taille"], sc["cadence"], sc["duree"] = [320, 180], 6, 2
        S.rendre(bpy, sc, d)
        p = json.load(open(os.path.join(d, "positions.json")))
        self.assertEqual(len(p["images"]), 12)
        cx, cy = p["images"][0]["boitier"][:2]
        self.assertTrue(0.2 < cx < 0.8 and 0.2 < cy < 0.8)


class Melange(unittest.TestCase):
    def test_preparation_et_prix(self):
        from app import motion_pro as MP
        r = MP.lire_preparation({"images": [{"id": "avion", "en": "cartoon plane"}],
                                 "plans3d": [{"id": "eclate", "en": "the plane explodes into parts", "duree": 40,
                                              "refs": ["avion", "inconnu"]}, {"id": "deux", "en": "x"}]},
                                set(), avec_3d=True)
        self.assertEqual(len(r["plans3d"]), 1)
        self.assertEqual(r["plans3d"][0]["duree"], 12)
        self.assertEqual(r["plans3d"][0]["refs"], ["avion"])
        self.assertEqual(MP.lire_preparation({"plans3d": [{"id": "x", "en": "y"}]}, set())["plans3d"], [])
        params = {"clef_fal": "k"}
        self.assertEqual(MP.modele_guide(params)["id"], "seedance-guide")      # 1.4.187 : le modèle de la méthode Blender
        p = MP.prix(r, "claude-sonnet-5-5", params)
        self.assertGreater(p["plans3d"], 2.0)
        self.assertIsNone(MP.modele_guide({}))

    def test_composition_plan_dessous(self):
        from app import motion_libre as ML, motion_html as MH, moteur, motion_remotion as MR
        d = tempfile.mkdtemp()
        vid = os.path.join(d, "vid_eclate.mp4")
        moteur.lancer(["-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=3", "-pix_fmt", "yuv420p", vid])
        pos = {"cadence": 24, "images": [{"avion": [0.5, 0.6, 0.4, 0.5, 0.6, 0.7]}] * 80}
        a = ML.fiche("essai", (1920, 1080))
        a["libre"] = {"ressources": {"videos": {"eclate": {"chemin": vid, "duree": 3.0, "en": "exploded plane", "role": "plan",
                                                           "positions": pos, "principal": "avion"}}}}
        c = MP_consigne = ML.consigne(a)
        self.assertIn("FULL-FRAME GUIDED 3D SHOTS", c)
        self.assertIn("centre (960, 648) px", c)
        self.assertNotIn("REALISTIC VIDEO EFFECTS", MP_consigne)
        s = {"titre": "t", "duree": "8", "videos": "eclate 2.5 3 100 100 900", "html": "", "css": "", "js": ""}
        b = ML.appliquer(a, s)
        self.assertEqual(b["libre"]["videos_poses"], [{"id": "eclate", "debut": 2.5, "duree": 3.0, "role": "plan"}])
        self.assertIn("eclate 2.5 3\n", ML._code(b) + "\n")
        p = os.path.join(d, "projet")
        MH.preparer_projet(b, p)
        page = open(os.path.join(p, "index.html"), encoding="utf-8").read()
        self.assertLess(page.index('id="plan0"'), page.index('id="scenes"'))     # sous l'animation
        self.assertIn("object-fit:cover", page)
        self.assertNotIn("mix-blend-mode", page.split('id="scenes"')[0])
        b2 = copy.deepcopy(b)
        b2["libre"]["tsx"], b2["libre"]["moteur"] = "export const Animation = () => null;", "remotion"
        fiche = MR.preparer_libre(b2, os.path.join(d, "r"))["A"]
        self.assertTrue(fiche["VID"][0]["plan"])
        self.assertEqual(fiche["VID"][0]["largeur"], 1920)

    def test_plan_guide_kling(self):
        from app import generateurs_video as GV, motion_pro as MP
        d = tempfile.mkdtemp()
        brouillon = os.path.join(d, "b.mp4")
        img = os.path.join(d, "avion.png")
        open(brouillon, "wb").write(b"x")
        open(img, "wb").write(b"x")
        vu = {}

        def demande(cle, point, corps, progression=None, arret=None, attente=0):
            vu["point"], vu["corps"] = point, corps
            return {"video": {"url": "https://exemple/v.mp4"}}
        with mock.patch.object(GV, "televerser", lambda cle, ch: "https://fal/" + os.path.basename(ch)), \
                mock.patch.object(GV, "demande_fal", demande), \
                mock.patch.object(GV, "telecharger", lambda url, s: s), \
                mock.patch("app.brouillon3d.consigne_video", lambda *a, **k: "@Video1 controls the camera"):
            r = MP.filmer_plan3d({"clef_fal": "k", "motion_pro_guide": "kling-o3-guide"}, {"id": "eclate", "en": "x", "duree": 5, "refs": ["avion"]},
                                 {"video": brouillon, "scene": {"principal": "avion"}, "positions": {}},
                                 {"avion": {"chemin": img, "en": "cartoon plane"}}, d, "16:9")
        self.assertEqual(vu["point"], "fal-ai/kling-video/o3/pro/video-to-video/reference")
        self.assertEqual(vu["corps"]["video_url"], "https://fal/b.mp4")
        self.assertEqual(vu["corps"]["image_urls"], ["https://fal/avion.png"])
        self.assertEqual(vu["corps"]["duration"], "5")
        self.assertEqual(r["role"], "plan")
        with mock.patch.object(GV, "retoucher_xai", lambda params, v, c, s, p=None, a=None, conserver=True: s):
            self.assertEqual(GV.generer_guide({"clef_xai": "k"}, "grok-guide", brouillon, [img], "c", os.path.join(d, "g.mp4"), 5),
                             os.path.join(d, "g.mp4"))

    def test_fenetre_brouillon(self):
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        from app.widgets import debordements
        from app import moteur
        d = tempfile.mkdtemp()
        v = os.path.join(d, "b.mp4")
        moteur.lancer(["-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=2", "-pix_fmt", "yuv420p", v])
        dl = DialogueBrouillon3D(None, {}, {"video": v, "scene": B3.exemple_montre(), "positions": {}},
                                 "the watch comes apart", {"nom": "Kling O3"}, 8, d)
        dl.show()
        app.processEvents()
        self.assertEqual(debordements(dl), [])
        self.assertEqual(dl.description(), "the watch comes apart")
        dl.reject()


if __name__ == "__main__":
    unittest.main()
