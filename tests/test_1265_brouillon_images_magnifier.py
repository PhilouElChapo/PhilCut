"""1.4.187 (Philippe, 23/12) : l'IA vidéo recopiait les formes de Blender. Brouillon gris, image montrée à l'IA, rôles dits d'abord,
« garder comme l'original » jamais avec un brouillon, Seedance 2.5, décor peint au style de mon image, « Magnifier »."""
import json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import brouillon3d as B3, generateurs_video as GV, magnifier as M, motion_pro as MP, moteur

SCENE = {"duree": 4, "taille": [640, 360], "objets": [
    {"id": "aile", "forme": "aile", "dims": [1, 8, 0.2], "couleur": "#ffcc00", "cles": [{"t": 0, "pos": [0, 0, 1], "rot": [0, 0, 0]}]},
    {"id": "pilote", "forme": "oeuf", "couleur": "#2255ff", "taille": 1.8, "cles": [{"t": 0, "pos": [2, 0, 0]}]}],
    "camera": {"cles": [{"t": 0, "pos": [0, -8, 3], "vise": [0, 0, 1], "focale": 35}]}}


def film(d, nom="f.mp4", s=3):
    ch = os.path.join(d, nom)
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=640x360:d={s}:r=24", "-pix_fmt", "yuv420p", ch])
    return ch


class Brouillon(unittest.TestCase):
    def test_gris_sauf_les_personnes(self):
        s = B3.valider(SCENE)
        g = B3.en_gris(s)
        aile = next(o for o in g["objets"] if o["id"] == "aile")["couleur"]
        self.assertEqual((aile[1:3], aile[3:5]), (aile[3:5], aile[5:7]))
        self.assertIn("#2255ff", [o["couleur"] for o in g["objets"]])                 # l'œuf dit qui il est
        self.assertEqual(next(o for o in s["objets"] if o["id"] == "aile")["couleur"], "#ffcc00")    # la scène gardée ne change pas
        self.assertIs(B3.en_gris(dict(s, couleurs_exactes=True))["objets"], s["objets"])

    def test_la_consigne_ne_lit_ni_formes_ni_couleurs(self):
        vus = []
        with mock.patch("app.ia.demander", lambda p, c, t, **k: vus.append((c, t)) or "ok"):
            B3.consigne_video({}, B3.valider(SCENE), "The Piper turns", ["piper: yellow airplane"])
        lu = vus[0][1].split("DRAFT SCENE")[1]
        self.assertNotIn("#ffcc00", lu)
        self.assertNotIn('"forme": "aile"', lu)
        self.assertIn('"aile"', lu)
        self.assertIn("the image always wins", vus[0][0])

    def test_l_ia_voit_mon_image_en_ecrivant_la_scene(self):
        d = tempfile.mkdtemp(prefix="philcut-t1265-")
        ch = os.path.join(d, "piper.png")
        cv2.imwrite(ch, np.full((60, 90, 3), 120, np.uint8))
        vus = []
        with mock.patch("app.ia.demander", lambda p, c, t, images=None, **k: vus.append((t, images)) or SCENE):
            B3.ecrire({}, "Le Piper s'éclate", images=[("piper", ch), ("absent", "/rien.png")])
        self.assertEqual(vus[0][1], [ch])
        self.assertIn("place of the wings (high or low)", vus[0][0])


class Envoi(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1265-")

    def test_grok_ne_garde_plus_le_brouillon(self):
        vus = []
        def faux(url, cle, corps=None, delai=120):
            vus.append(corps)
            raise GV.ErreurGenerateur("stop")
        f = film(self.d)
        for appel in (lambda: GV.generer_guide({"clef_xai": "k"}, "grok-guide", f, [], "The plane.", os.path.join(self.d, "a.mp4"), 3),
                      lambda: GV.retoucher_xai({"clef_xai": "k"}, f, "The plane.", os.path.join(self.d, "b.mp4"))):
            with mock.patch.object(GV, "_http_xai", faux), self.assertRaises(GV.ErreurGenerateur):
                appel()
        self.assertNotIn("original video", vus[0]["prompt"])
        self.assertIn("original video", vus[1]["prompt"])                    # une vraie retouche garde le reste

    def test_seedance_recoit_brouillon_et_images(self):
        img = os.path.join(self.d, "piper.png")
        cv2.imwrite(img, np.dstack([np.full((400, 600, 3), 90, np.uint8), np.zeros((400, 600), np.uint8)]))
        vus, envois = [], []
        with mock.patch.object(GV, "televerser", lambda c, ch: envois.append(ch) or "u" + str(len(envois))), \
                mock.patch.object(GV, "demande_fal", lambda c, m, corps, *a, **k: vus.append((m, corps)) or {"video": {"url": "x"}}), \
                mock.patch.object(GV, "telecharger", lambda u, s: s):
            GV.generer_guide({"clef_fal": "f"}, "seedance-guide", "b.mp4", [img], "P", "s.mp4", 3, "16:9")
        m, c = vus[0]
        self.assertIn("seedance-2.5", m)
        self.assertEqual((c["video_urls"], c["image_urls"], c["duration"], c["generate_audio"]), (["u1"], ["u2"], "4", False))
        self.assertEqual(int(cv2.imread(envois[1], cv2.IMREAD_UNCHANGED)[5, 5, 0]), 0xdd)      # jamais de fond noir
        self.assertEqual(GV.prix_guide(GV.guide("seedance-guide"), 5), 1.9)

    def _filmer(self, ident, en):
        d, vus = self.d, []
        img = os.path.join(d, "p.png")
        cv2.imwrite(img, np.full((60, 90, 3), 120, np.uint8))
        with mock.patch.object(B3, "consigne_video", lambda *a: "0-2 s: it turns."), \
                mock.patch.object(MP, "modele_guide", lambda p: GV.guide(ident)), \
                mock.patch.object(GV, "generer_guide", lambda *a, **k: vus.append((a, k))):
            MP.filmer_plan3d({}, {"id": "x", "en": en, "refs": ["piper"], "duree": 5},
                             {"scene": {}, "video": "b.mp4", "positions": {}}, {"piper": {"chemin": img, "en": "yellow airplane"}}, d)
        return vus[0][0][4], vus[0][1]["dessine"]

    def test_les_roles_d_abord(self):
        c, dessine = self._filmer("kling-o3-guide", "cartoon airplane explodes")
        self.assertTrue(c.startswith("@Video1 is the camera and layout guide only"))
        self.assertIn("@Image1 is piper: yellow airplane", c)
        self.assertIn("the exact drawing style of the images", c)
        self.assertTrue(dessine and c.endswith("it turns."))
        self.assertEqual(GV.negations(c), [])
        self.assertIn("photorealistic", self._filmer("seedance-guide", "a real airplane explodes")[0])

    def test_la_consigne_a_relire_cite_mes_images(self):
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        m, vus = GV.guide("kling-o3-guide"), []
        dl = DialogueBrouillon3D(None, {}, {"video": film(self.d), "scene": B3.valider(SCENE), "positions": {}}, "cartoon plane turns", m, 4, self.d)
        dl.plan = {"en": "x", "refs": ["piper"]}
        dl.images = {"piper": {"chemin": film(self.d, "p.mp4", 1), "en": "yellow airplane"}}
        with mock.patch.object(MP, "modele_guide", lambda p: m), mock.patch.object(B3, "consigne_video", lambda *a: "0-2 s: it turns."), \
                mock.patch.object(dl, "_lancer", lambda f, fin: vus.append(f(None))):
            dl.consigne()
        self.assertIn("@Image1 is piper: yellow airplane", vus[0])
        self.assertTrue(vus[0].endswith("it turns."))

    def test_muse_garde_un_cartoon_en_cartoon(self):
        vus = []
        with mock.patch.object(GV, "video_pour_muse", lambda v, s, *a: (v, 4)), mock.patch.object(GV, "televerser", lambda c, ch: "u"), \
                mock.patch.object(GV, "attendre_fal", lambda c, m, corps, *a, **k: vus.append(corps["prompt"])):
            GV.restyler_muse({"clef_fal": "f"}, "b.mp4", "P", "s.mp4", dessine=True)
            GV.restyler_muse({"clef_fal": "f"}, "b.mp4", "P", "s.mp4")
        self.assertIn("drawing style of the reference images", vus[0])
        self.assertIn("into a live-action shot", vus[1])


class Decor(unittest.TestCase):
    def test_un_decor_peint_au_style_de_mon_image(self):
        d = tempfile.mkdtemp(prefix="philcut-t1265-")
        piper = os.path.join(d, "p.png")
        cv2.imwrite(piper, np.full((60, 90, 3), 120, np.uint8))
        mes = MP.mes_images_valides([{"id": "piper", "chemin": piper, "role": "telle"}])
        rep = {"images": [{"id": "decor", "decor": True, "forme": "large", "en": "an empty runway"}, {"id": "arbre", "en": "a tree"}]}
        prep = MP.lier_mes_images(MP.lire_preparation(rep, set(), mes=mes), mes)
        img = next(i for i in prep["images"] if i["id"] == "decor")
        self.assertTrue(img["decor"])
        self.assertEqual(MP.image_de_style(prep), piper)
        octets = cv2.imencode(".png", np.full((90, 160, 3), (0, 255, 0), np.uint8))[1].tobytes()
        vus = []
        with mock.patch("app.ia.generer_image_refs", lambda p, c, i, **k: vus.append((c, i, k)) or octets):
            r = MP.dessiner({}, img, d, comme=piper)
        self.assertEqual((r["largeur"], r["hauteur"], vus[0][1], vus[0][2]["format_"]), (160, 90, [piper], "16:9"))    # vert gardé
        t = MP.consigne_ressources({"ressources": {"images": {"decor": dict(r, en="runway", decor=True)}}})
        self.assertIn("THE SET", t)
        self.assertIn("never turns edge-on", t)

    def test_mon_decor_passe_avant(self):
        mes = [{"id": "piste", "role": "telle", "chemin": "x", "decor": True}]
        prep = MP.lire_preparation({"images": [{"id": "decor", "decor": True, "en": "a runway"}]}, set(), mes=mes)
        self.assertNotIn("decor", prep["images"][0])


class Magnifier(unittest.TestCase):
    def test_consigne_et_prix(self):
        c = M.consigne("peint", "dust under the wheels")
        self.assertIn("keeps exactly its shape", c)
        self.assertIn("dust under the wheels.", c)
        self.assertEqual(M.prix("grok", 5), GV.prix_retouche(5))
        self.assertEqual(M.moteurs({"clef_xai": "k"}), ["grok"])

    def test_fenetre_et_pose(self):
        from app.fenetre import Fenetre
        from app.projet import fin_clip
        d = tempfile.mkdtemp(prefix="philcut-t1265-")
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ch = film(d)
        m = ed.projet.ajouter_media(ch, moteur.sonder(ch))
        c = ed.projet.ajouter_clip(m["id"], "video", 0.0, 0.5, 2.5)
        ed.params["clef_xai"] = "k"
        dl = ed.magnifier(c["id"])
        self.assertFalse(dl.b_fabriquer.isEnabled())                          # l'accord d'abord
        dl.accord.setChecked(True)
        self.assertTrue(dl.b_fabriquer.isEnabled())
        self.assertIn("$", dl.b_fabriquer.text())
        sortie, vus = os.path.join(d, "r.mp4"), []
        with mock.patch.object(GV, "retoucher_xai", lambda p, part, c, s, *a: vus.append(part) or film(d, "r.mp4", 2)):
            M.fabriquer({}, "grok", ch, 0.5, 2.0, "peint", "", sortie)
        self.assertAlmostEqual(moteur.sonder(vus[0])["duree"], 2.0, 1)
        dl._fini(sortie, None)
        dl.poser()
        neuf = next(x for x in ed.projet.clips_piste(ed.projet.pistes_video()[1]))
        self.assertEqual((neuf["debut"], neuf["muet"]), (0.0, True))
        self.assertAlmostEqual(fin_clip(neuf), 2.0, 1)
        dl.apercu.arreter()


if __name__ == "__main__":
    unittest.main()
