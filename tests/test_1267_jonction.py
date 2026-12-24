"""1.4.190 (Philippe, 23/12 23h46) : l'éclaté part de l'image du film et y revient ; musique, images de la bibliothèque, barre verte."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import brouillon3d as B3, jonction as J, motion_pro as MP, generateurs_video as GV, moteur
from test_1266_eclate_blender_lent import Base, film


class Jonction(Base):
    def setUp(self):
        super().setUp()
        dec, suj = os.path.join(self.d, "decor.png"), os.path.join(self.d, "piper.png")
        im = np.full((720, 1280, 3), (200, 120, 60), np.uint8)
        im[500:] = (90, 90, 90)
        cv2.imwrite(dec, im)
        p = np.zeros((200, 400, 4), np.uint8)
        p[50:150, 40:360] = (30, 140, 240, 255)
        cv2.imwrite(suj, p)
        self.images = {"decor": {"chemin": dec, "decor": True, "en": "runway"}, "piper": {"chemin": suj, "telle": True, "en": "plane"}}
        self.plan = {"id": "e", "en": "exploded view of the plane", "refs": ["piper"], "duree": 7}
        with mock.patch("app.ia.demander", return_value={"cx": 0.5, "sol": 0.8, "largeur": 0.4}):
            self.j = J.creer({}, self.plan, self.images, (1280, 720), self.d)

    def rendre(self, scene, dossier, *a):
        import json
        self.sc = json.load(open(scene, encoding="utf-8"))
        L, H = self.sc["taille"]
        for k in range(1, 49):
            im = np.zeros((H, L, 4), np.uint8)
            im[H // 4:H // 2, L // 8:L // 2] = (120, 120, 120, 255)
            cv2.imwrite(os.path.join(dossier, f"img_{k:04d}.png"), im)
        json.dump({"images": [{"piper": [.3125, .375, .125, .25, .5, .5]}]}, open(os.path.join(dossier, "positions.json"), "w"))

    def test_quand(self):
        self.assertTrue(J.possible({}, self.plan, self.images))
        self.assertFalse(J.possible({"motion_pro_raccord": False}, self.plan, self.images))
        self.assertFalse(J.possible({}, dict(self.plan, en="a camera flies around"), self.images))
        self.assertFalse(J.possible({}, self.plan, {"piper": self.images["piper"]}))

    def test_meme_place_que_le_dessin(self):
        x, y, w, h = self.j["boite"]
        self.assertAlmostEqual(w, 0.4, places=2)
        self.assertAlmostEqual(y + h, 0.8, places=2)
        g, ht, l, hh = J.place_dessin(self.j, (1280, 720))              # le dessin entier, marges comprises
        self.assertAlmostEqual(g + 40 * l / 400, x * 1280, delta=1)
        self.assertAlmostEqual(ht + 150 * hh / 200, (y + h) * 720, delta=1.5)

    def test_brouillon_dans_le_decor_camera_fixe(self):
        s = dict(self.scene, jonction=self.j, taille=[1280, 720])
        with mock.patch("app.blender.rendre", self.rendre):
            r = B3.fabriquer(s, os.path.join(self.d, "b.mp4"), {})
        self.assertEqual([o["id"] for o in self.sc["objets"]], ["piper"])                        # le hangar en volumes s'en va
        self.assertEqual(self.sc["camera"]["cles"][0]["pos"], self.sc["camera"]["cles"][-1]["pos"])
        self.assertTrue(self.sc["camera_fixe"] and self.sc["fond_transparent"])
        self.assertEqual(r["scene"]["jonction"]["id_sujet"], "piper")                            # gardée pour les corrections
        b, (x, y, w, h) = r["positions"]["images"][0]["piper"], self.j["boite"]
        for a, c in zip((b[2], b[4], b[5]), (x, x + w, y + h)):
            self.assertAlmostEqual(a, c, delta=0.01)
        self.assertEqual(B3.etirer(r["scene"], 9)["jonction"], self.j)
        v = J.coudre(r["video"], self.j, os.path.join(self.d, "joint.mp4"))
        self.assertAlmostEqual(moteur.sonder(v)["duree"], moteur.sonder(r["video"])["duree"], delta=0.05)
        cap, ref = cv2.VideoCapture(v), cv2.imread(self.j["image"])
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for k, borne in ((0, 3), (n - 1, 6)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, k)
            self.assertLess(float(cv2.absdiff(cap.read()[1], ref).mean()), borne)

    def test_images_et_consigne(self):
        br = {"scene": dict(self.scene, jonction=self.j), "video": film(os.path.join(self.d, "b.mp4"), 3), "positions": {}, "modele_guide": "muse-guide"}
        vus = {}

        def gen(params, ident, video, images, consigne, sortie, *a, **k):
            vus.update(ident=ident, images=images, consigne=consigne, depart=k.get("depart"))
            return film(sortie, 3)
        with mock.patch.object(GV, "generer_guide", gen), mock.patch.object(B3, "consigne_video", return_value="0-1 s: the plane"):
            r = MP.filmer_plan3d({"clef_fal": "a:b"}, self.plan, br, self.images, self.d)
            self.assertEqual((vus["ident"], vus["depart"], vus["images"][0]), ("muse-guide", self.j["image"], self.j["image"]))
            br["modele_guide"] = "seedance-guide"
            MP.filmer_plan3d({"clef_fal": "a:b"}, self.plan, br, self.images, self.d)
        self.assertIn("locked on a tripod", vus["consigne"])
        self.assertEqual(r["jonction"]["id_decor"], "decor")
        self.assertTrue(r["chemin"].endswith("_joint.mp4"))
        lib = {"ressources": {"images": self.images, "videos": {"e": dict(r, en="x")}}}
        t = MP.consigne_ressources(lib, taille=(1280, 720))
        self.assertIn("INVISIBLE JUNCTION", t)
        self.assertIn("IMG.piper at rest", t)
        rq = J.remarque([{"t": 6.4, "id": "e", "sens": "entree"}], {"libre": lib, "taille": [1280, 720]})
        self.assertIn("at 6.4 s", rq)
        self.assertEqual(J.remarque([], {"libre": lib}), "")

    def test_grok_retire(self):
        """24/12 : jamais proposé pour suivre un brouillon, même s'il était choisi avant."""
        p = {"clef_fal": "a:b", "clef_xai": "k", "motion_pro_guide": "grok-guide"}
        self.assertNotIn("grok-guide", [m["id"] for m in GV.guides(p)])
        self.assertEqual(MP.modele_guide(p)["id"], "seedance-guide")
        self.assertIsNone(MP.modele_guide({"clef_xai": "k"}))

    def test_fenetre_du_brouillon(self):
        from app.dialogues_brouillon3d import DialogueBrouillon3D
        br = {"video": film(os.path.join(self.d, "b.mp4")), "scene": dict(self.scene, jonction=self.j), "positions": {}}
        p = {"clef_fal": "a:b"}
        d = DialogueBrouillon3D(None, p, br, "Piper", GV.guide("seedance-guide"), 5, self.d)
        d.regler(self.plan, self.images, ["pièces 3D : panne"])
        self.assertFalse(d.l_avis.isHidden())
        self.assertTrue(d.zone_outils.isHidden() and d.b_decor.isHidden())
        d.b_outils.click()
        self.assertFalse(d.zone_outils.isHidden())
        avant = d.b_ok.text()
        d.choisir_modele("muse-guide")
        self.assertNotEqual(d.b_ok.text(), avant)
        self.assertEqual(d.brouillon["modele_guide"], "muse-guide")
        self.assertLess(d.minimumSizeHint().width(), 980)


class Fenetres(unittest.TestCase):
    def setUp(self):
        from test_garde_fous import _fenetre
        self.f, self.ed = _fenetre()
        self.d = tempfile.mkdtemp(prefix="philcut-t1267-")

    def tearDown(self):
        self.ed.projet.modifie = False

    def test_musique_choisie_ecoutee_et_posee(self):
        from app.dialogues_motion import ResultatAnimation
        v = film(os.path.join(self.d, "v.mp4"), 3)
        m = commun.musique_test(self.d, duree=4)
        r = ResultatAnimation(self.ed, v, {"genre": "libre", "duree": 3})
        from PySide6.QtWidgets import QPushButton
        b = next(x for x in r.findChildren(QPushButton) if x.text() == "Choisir…")
        with mock.patch("app.widgets.ouvrir_fichier", return_value=m) as o:
            b.click()
        self.assertTrue(o.called and r.avec_musique.isChecked() and r.b_ecouter.isEnabled())
        ch = r.ecouter()
        self.assertTrue(moteur.sonder(ch)["audio"])
        self.ed.timeline.position = 1.0
        r.sons_a_part.setChecked(False)                                                         # 1.4.193 : un seul clip, au choix
        with mock.patch("app.prolonger.inserer") as ins:
            next(x for x in r.findChildren(QPushButton) if x.text() == "Insérer à la ligne rouge").click()
        self.assertTrue(moteur.sonder(ins.call_args[0][1])["audio"])                             # la musique part avec
        self.assertEqual(ins.call_args[0][2], self.ed.timeline.position)                         # à la ligne rouge, pas à 0

    def test_image_de_la_bibliotheque(self):
        from app.dialogues_motion_libre import DialogueMotionLibre
        ch = os.path.join(self.d, "a.png")
        cv2.imwrite(ch, np.full((50, 50, 3), 90, np.uint8))
        dl = DialogueMotionLibre(self.ed)
        dl._test_oui = True
        dl._mes_images = [{"id": "piper", "chemin": ch, "role": "telle"}]
        with mock.patch.object(MP, "bibliotheque_citee", return_value=[{"id": "maxime", "nom": "Maxime", "fiche": ch}]):
            dl._montrer_mes_images()
            dl.liste_images.setCurrentRow(1)
            dl._test_biblio = 0
            self.assertEqual(dl._image_choisie(), (None, None))                                 # jamais le Piper à sa place
            dl._test_biblio = 1
            i, m = dl._image_choisie()
        self.assertEqual((i, m["id"], dl.liste_images.count()), (1, "maxime", 2))

    def test_ancienne_animation_de_cote(self):
        from app.dialogues_motion_libre import DialogueMotionLibre
        dl = DialogueMotionLibre(self.ed)
        dl._test_oui = True
        dl.anim = {"titre": "Ancienne", "description": "avant", "libre": {"plan": [(0, 1, "x")]}}
        dl.description.setPlainText("nouvelle animation")
        with mock.patch.object(dl, "_lancer") as l:
            dl.creer()
            self.assertTrue(l.called)
        self.assertIsNone(dl.anim)
        self.assertEqual(dl._etat_en_cours()["anim"]["titre"], "Ancienne")                       # toujours gardée sur le disque
        dl._fin_ia(None, None)
        self.assertEqual(dl.anim["titre"], "Ancienne")

    def test_barre_verte_et_boutons(self):
        from PySide6.QtWidgets import QMenu
        tl = self.ed.timeline
        with mock.patch.object(tl, "etats_preparation", lambda: [(1.0, 3.0, "pret")]):
            self.assertEqual((tl._etat_barre(2.0), tl._etat_barre(5.0)), ("pret", ""))
        self.assertEqual(len(tl.menu_preparation(QMenu()).actions()), 3)
        self.ed._demande_menu("", "preparation_couper")
        self.assertFalse(self.ed.b_prepa.isChecked())
        c = self.ed.projet.clips_piste("video")[0]
        self.ed._maj_barre_ctx([c["id"]])
        for large in (300, 520, 2400):
            self.ed.barre_ctx.resize(large, 30)
            self.ed._ranger_ctx()
            vus = [b for b in self.ed._boutons_ctx if not b.isHidden()]
            self.assertLessEqual(sum(b.sizeHint().width() for b in vus), large)
            reste = 0 if self.ed._b_plus_ctx.isHidden() else len(self.ed._menu_plus_ctx(False).actions())
            self.assertEqual(len(vus) + reste, len(self.ed._actions_ctx))

    def test_journal(self):
        from app import journal
        journal.noter_motion("essai de journal")
        self.assertIn("essai de journal", open(journal.chemin_motion(), encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
