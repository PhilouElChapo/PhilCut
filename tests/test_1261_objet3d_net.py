"""1.4.181 — objet 3D dessiné avec ses vraies textures (plus de points), finition par l'IA d'après l'image d'origine, Opus 5.6."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from test_1187_objet3d import cube, ecrire_glb
from app import atelier_image as AI, objet3d as O

D = tempfile.mkdtemp(prefix="philcut-t1261-")


def panneau(nom, tex, z=0.0):
    ch = os.path.join(D, nom)
    ecrire_glb(ch, np.array([[-1, -1, z], [1, -1, z], [1, 1, z], [-1, 1, z]], float), np.array([0, 1, 2, 0, 2, 3]),
               uv=np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float), tex=tex)
    return ch


class Rendu(unittest.TestCase):
    def test_la_texture_est_nette(self):
        tex = np.full((1024, 1024, 3), 255, np.uint8)
        cv2.putText(tex, "F-GPHI", (60, 560), cv2.FONT_HERSHEY_DUPLEX, 7, (0, 0, 0), 14)
        r = O.rendre(O.Objet3D.depuis_glb(panneau("t.glb", tex)), 0, 0, 0, 800, lumiere=0, perspective=0)
        self.assertEqual(int((r[250:550, 250:550, 3] < 255).sum()), 0)             # aucun trou
        c = O.recadrer_bgra(r)
        att = cv2.resize(tex, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_AREA)
        ecart = np.abs(c[8:-8, 8:-8, 0].astype(int) - att[8:-8, 8:-8, 0]).mean()
        self.assertLess(ecart, 6)                                                  # le même dessin que la texture

    def test_perspective_sans_cassure(self):
        """Un damier vu de biais : la texture suit la perspective (la ligne du milieu tombe où il faut)."""
        tex = np.zeros((512, 512, 3), np.uint8)
        tex[:, 256:] = 255
        r = O.rendre(O.Objet3D.depuis_glb(panneau("p.glb", tex)), 50, 0, 0, 600, lumiere=0)
        for y in (200, 300, 400):                                                 # x = 0 au milieu du panneau : milieu de l'écran
            ligne = r[y, :, 0].astype(int)
            bord = int(np.argmax(np.abs(np.diff(ligne[150:450])))) + 150
            self.assertLess(abs(bord - 300), 4)

    def test_le_devant_cache_le_derriere(self):
        P, I, C = cube()
        ch = os.path.join(D, "c.glb")
        ecrire_glb(ch, P, I, vc=C)
        o = O.Objet3D.depuis_glb(ch)
        self.assertTrue(o.mailles)
        self.assertEqual(tuple(O.rendre(o, 0, 0, 0, 256, lumiere=0)[128, 128, :3]), (0, 0, 255))
        # les arêtes d'un cube restent vives : la face avant a une lumière uniforme
        f = O.rendre(o, 0, 0, 0, 256, lumiere=0.6)[100:156, 100:156, 2]
        self.assertLess(int(f.max()) - int(f.min()), 3)

    def test_texture_webp(self):
        js = {"textures": [{"extensions": {"EXT_texture_webp": {"source": 0}}}], "images": [{"bufferView": 0}],
              "bufferViews": [{"byteLength": 0}]}
        ok, w = cv2.imencode(".webp", np.full((16, 16, 3), (10, 20, 240), np.uint8))
        js["bufferViews"][0]["byteLength"] = len(w)
        t, _f = O._texture(js, w.tobytes(), {"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}})
        self.assertIsNotNone(t)
        self.assertGreater(int(t[8, 8, 2]), 200)

    def test_modeles(self):
        self.assertEqual(O.MODELES["trellis"]["extra"]["texture_size"], 2048)
        self.assertEqual(O.MODELES["trellis2"]["extra"]["texture_size"], 4096)
        self.assertGreater(O.prix("trellis2"), O.prix("hunyuan"))


def sujet(couleur, h=200, l=100):
    img = np.zeros((h + 40, l + 40, 4), np.uint8)
    img[20:20 + h, 20:20 + l] = (*couleur, 255)
    return img


class Finition(unittest.TestCase):
    def reponse(self):
        r = np.full((800, 800, 4), 200, np.uint8)
        r[:, :, 3] = 255
        r[100:700, 250:550, :3] = (0, 200, 0)
        return AI.png(r)

    def test_ordre_des_images_et_fond_retire(self):
        vu = {}

        def refs(params, consigne, images, **k):
            vu.update(consigne=consigne, images=images, **k)
            return self.reponse()
        photo = AI.ecrire(sujet((9, 9, 9)), os.path.join(D, "photo.png"))
        with mock.patch("app.ia.generer_image_refs", refs):
            out = AI.finir_angle({"clef_gemini": "x"}, sujet((255, 0, 0)), sujet((0, 0, 255)), [photo, "/absent.png"], "gemini")
        self.assertEqual(len(vu["images"]), 3)
        self.assertGreater(int(AI.lire(vu["images"][0])[640, 640, 2]), 200)       # 1 : la pose (le rendu 3D, rouge)
        self.assertGreater(int(AI.lire(vu["images"][1])[640, 640, 0]), 200)       # 2 : l'original (bleu)
        self.assertEqual(vu["images"][2], photo)
        self.assertIn("images 2 to 3", vu["consigne"])
        self.assertLess(abs(out.shape[0] - 600), 12)                              # recadrée sur le sujet
        self.assertGreater(int(out[out.shape[0] // 2, out.shape[1] // 2, 3]), 250)

    def test_sans_original(self):
        with mock.patch("app.ia.generer_image_refs", return_value=self.reponse()) as m:
            AI.finir_angle({"clef_gemini": "x"}, None, sujet((0, 0, 255)), (), "grok")
        self.assertEqual(len(m.call_args[0][2]), 1)
        self.assertEqual(m.call_args[1]["moteur"], "grok")

    def atelier(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        src = os.path.join(D, "i.png")
        cv2.imwrite(src, np.full((300, 400, 3), 120, np.uint8))
        P, I, C = cube()
        glb = os.path.join(D, "c2.glb")
        ecrire_glb(glb, P, I, vc=C)
        a = DialogueAtelierImage(None, src, None, {})
        a._tache = lambda travail, titre, fin: fin(travail(mock.Mock()))
        return a, src, glb

    def test_tourner_puis_finir(self):
        from app import dialogues_objet3d as DO, objet3d
        a, src, glb = self.atelier()
        origine = sujet((255, 0, 0))
        a._nouveau_calque(origine, src)
        vu = {}

        def finir(params, original, rendu, refs, moteur):
            vu.update(original=original, rendu=rendu, refs=refs)
            return sujet((0, 200, 0))

        def clic(d):
            d._angle(40, 0)
            d._finir()
            return 1
        with mock.patch.object(objet3d, "fabriquer_cloud", return_value=glb), mock.patch.object(a, "_confirmer", return_value=True) as conf, \
                mock.patch.object(DO.DialogueTournerObjet, "exec", clic), mock.patch.object(AI, "finir_angle", finir):
            a.c_3d.setCurrentIndex(a.c_3d.findData("trellis"))
            a.tourner_3d()
        self.assertEqual(conf.call_count, 2)                                      # l'objet 3D, puis la finition : prix demandés
        self.assertIs(vu["original"], origine)                                   # l'aspect vient de l'image d'avant la 3D
        n = a._calque()
        self.assertEqual(int(n.img[100, 60, 1]), 200)
        self.assertEqual((n.glb, n.angles3d[0]), (glb, 40.0))                    # toujours tournable, sans repayer la 3D
        self.assertIs(n.origine3d, origine)
        a.revenir()
        self.assertNotEqual(a.calques[-1].img.shape, n.img.shape)                # « Revenir » rend l'aperçu 3D
        self.assertIs(a.calques[-1].origine3d, origine)

    def test_refus_garde_l_apercu(self):
        from app import dialogues_objet3d as DO
        a, src, glb = self.atelier()
        c = a._nouveau_calque(sujet((255, 0, 0)), src)
        c.glb = glb
        with mock.patch.object(a, "_confirmer", return_value=False), mock.patch.object(AI, "finir_angle") as f, \
                mock.patch.object(DO.DialogueTournerObjet, "exec", lambda d: (d._finir(), 1)[1]):
            a.tourner_3d()
        self.assertFalse(f.called)
        self.assertEqual(len(a.calques), 1)

    def test_photos_seulement_avec_accord(self):
        from app.dialogues_objet3d import DialogueTournerObjet
        _a, _s, glb = self.atelier()
        d = DialogueTournerObjet(None, O.Objet3D.depuis_glb(glb), finition=0.04, choisir_photos=lambda: ["a.png", "b.png"])
        self.assertTrue(d.b_finir.isEnabled())
        d.choisir_refs()
        self.assertFalse(d.b_finir.isEnabled())
        d.accord.setChecked(True)
        self.assertTrue(d.b_finir.isEnabled())
        self.assertEqual(d.refs, ["a.png", "b.png"])


class Opus(unittest.TestCase):
    def test_marge_de_reflexion(self):
        from app import ia
        self.assertTrue(ia._reflechit("claude-opus-5-6") and ia._reflechit("claude-sonnet-5-6") and ia._reflechit("claude-opus-6"))
        self.assertFalse(ia._reflechit("claude-opus-5-5") or ia._reflechit("claude-opus-4-20250514") or ia._reflechit(""))
        vu = []

        def http(url, corps=None, *a, **k):
            vu.append(corps)
            return {"content": [{"type": "thinking", "thinking": "…"}, {"type": "text", "text": "ok"}]}
        with mock.patch.object(ia, "_http", http):
            self.assertEqual(ia._claude("k", {"ia_modele_claude": "claude-opus-5-6"}, "c", "t", [], 1000), "ok")
            ia._claude("k", {"ia_modele_claude": "claude-sonnet-5-5"}, "c", "t", [], 1000)
        self.assertEqual([c["max_tokens"] for c in vu], [9000, 1000])

    def test_blender_par_opus(self):
        from app import brouillon3d as B3
        self.assertEqual(B3.params_3d({"clef_claude": "k"})["ia_modele_claude"], "claude-opus-5-6")
        for p in ({"clef_claude": "k", "motion_pro_modele": "rapide"}, {"clef_gemini": "g"},
                  {"clef_claude": "k", "clef_gemini": "g", "ia_moteur": "gemini"}):
            self.assertNotIn("ia_modele_claude", B3.params_3d(p))
            self.assertNotIn("ia_modele_claude", B3.params_3d(p, True))

    def test_opus_ecrit_sonnet_corrige(self):
        from app import brouillon3d as B3, ia, motion_pro as MP
        vus = []

        def demander(params, *a, **k):
            vus.append(params.get("ia_modele_claude"))
            return {"duree": 3, "objets": [{"id": "a", "forme": "cube", "dims": [1, 1, 1], "cles": [{"t": 0, "pos": [0, 0, 0]}]}],
                    "camera": {"cles": [{"t": 0, "pos": [0, -5, 1], "vise": [0, 0, 0]}]}}
        p = {"clef_claude": "k"}
        with mock.patch.object(ia, "demander", demander):
            scene = B3.ecrire(p, "un cube")
            B3.corriger(p, scene, "plus grand")
        self.assertEqual(vus, ["claude-opus-5-6", "claude-sonnet-5-6"])
        self.assertGreater(MP.prix_scene(p), MP.prix_scene(dict(p, motion_pro_modele="rapide")))


if __name__ == "__main__":
    unittest.main()
