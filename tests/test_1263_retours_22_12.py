"""1.4.184 (Philippe, 22/12 22h49) : fausse erreur « adresse internet », Piper remplacé par un autre avion, fond resté après retrait,
« Nouvelle animation » incomplète, boutons oui / non, gomme du fond et liste des actions à annuler, barre d'actions fixe."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from app import motion_libre as ML, motion_pro as MP, atelier_image as AI


def image(d, nom, alpha=255, L=200, H=120):
    img = np.full((H, L, 4), 180, np.uint8)
    img[30:90, 60:140, :3] = (20, 160, 230)
    img[..., 3] = 255
    if alpha != 255:
        img[..., 3] = alpha
        img[30:90, 60:140, 3] = 255
    return AI.ecrire(img, os.path.join(d, nom))


class Regles(unittest.TestCase):
    def test_nom_de_format_n_est_pas_une_adresse(self):
        ok = 'const s = document.createElementNS("http://www.w3.org/2000/svg", "path"); // voir https://gsap.com\n'
        self.assertFalse(any("internet" in f for f in ML.verifier_code("// https://x.fr\n" + ok.split(" //")[0],
                                                                        '<svg xmlns="http://www.w3.org/2000/svg"></svg>')))
        self.assertTrue(any("internet" in f for f in ML.verifier_code('img.src = "https://exemple.fr/a.png";')))
        self.assertTrue(any("internet" in f for f in ML.verifier_code('const a="http://www.w3.org/2000/svg", b="http://x.fr/b.js";')))
        self.assertFalse(any("internet" in f for f in ML.verifier_tsx('<svg xmlns="http://www.w3.org/2000/svg"/>')))
        self.assertTrue(any("internet" in f for f in ML.verifier_tsx('<Img src="https://exemple.fr/a.png"/>')))


class MonPiper(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1263-")
        self.p = image(self.d, "piper.png", 0)

    def test_le_plan_3d_prend_mon_image(self):
        mes = MP.mes_images_valides([{"id": "piper", "chemin": self.p, "role": "telle"}])
        plan = {"id": "eclate", "en": "The yellow airplane breaks apart into an exploded view", "duree": 5, "refs": ["piper"]}
        prep = MP.lire_preparation({"images": [], "plans3d": [plan], "complexite": 2}, set(), avec_3d=True, mes=mes)
        self.assertEqual(prep["plans3d"][0]["refs"], ["piper"])            # l'IA l'a cité sans le lister dans « images »
        prep["plans3d"][0]["refs"] = []
        MP.lier_mes_images(prep, mes)
        self.assertEqual(prep["plans3d"][0]["refs"], ["piper"])            # oublié : seul objet possible
        self.assertEqual(MP.refs_objets(prep["plans3d"][0], {"piper": {"chemin": self.p, "telle": True}}), ["piper"])

    def test_un_decor_n_est_jamais_le_sujet(self):
        mes = [{"id": "piste", "chemin": self.p, "role": "telle", "decor": True}]
        prep = MP.lier_mes_images({"images": [], "plans3d": [{"id": "x", "en": "the plane turns", "refs": ["piste"]}]}, mes)
        self.assertEqual(prep["plans3d"][0]["refs"], [])

    def test_plan_filme_d_apres_une_autre_image_pas_repris(self):
        import json
        from app import motion as M
        prep = {"images": [{"id": "piper", "telle": True, "chemin_fourni": self.p}], "videos": [],
                "plans3d": [{"id": "eclate", "refs": ["piper"], "duree": 5}]}
        rep = os.path.join(self.d, "ressources", "20261222_1")
        os.makedirs(rep)
        film = os.path.join(rep, "vid_eclate.mp4")
        open(film, "wb").write(b"0" * 2000)
        with mock.patch.object(M, "dossier", lambda: self.d):
            MP.noter_payee(rep, "videos", "eclate", {"chemin": film, "duree": 5})
            self.assertEqual(MP.ressources_payees(prep)["videos"], {})     # l'avion d'avant : jamais proposé
            MP.noter_payee(rep, "videos", "eclate", {"chemin": film, "duree": 5, "signature": MP.signature_refs(prep, prep["plans3d"][0])})
            self.assertIn("eclate", MP.ressources_payees(prep)["videos"])
            image(self.d, "piper.png", 90)                                 # image retouchée : à refaire
            self.assertEqual(MP.ressources_payees(prep)["videos"], {})


class Fenetre(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.dl = DialogueMotionLibre(self.f.nouveau_projet("16:9"))
        self.d = tempfile.mkdtemp(prefix="philcut-t1263-")

    def _anim(self, chemin):
        return {"titre": "Piper", "duree": 5, "taille": [1920, 1080], "moteur_libre": "hyperframes",
                "libre": {"js": "x", "plan": [[0, 2, "entrée"], [2, 5, "éclaté"]],
                          "ressources": {"images": {"piper": {"chemin": chemin, "largeur": 200, "hauteur": 120, "telle": True}}}}}

    def test_nouvelle_animation_vide_tout(self):
        dl = self.dl
        p = image(self.d, "piper.png")
        dl.anim = self._anim(p)
        dl._mes_images = [{"id": "piper", "chemin": p, "role": "telle"}]
        dl._montrer_etapes()
        dl.duree.setValue(14)
        dl.remarque_etape.setText("x")
        self.assertEqual(dl.etapes.count(), 2)
        with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=1) as q:
            dl.nouvelle()
        self.assertEqual((dl.etapes.count(), len(dl._mes_images)), (2, 1))          # « Garder mon animation »
        self.assertIn("Repartir de zéro", q.call_args[0][3])
        with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=0):
            dl.nouvelle()
        self.assertEqual((dl.etapes.count(), dl._mes_images, dl.duree.value(), dl.remarque_etape.text(), dl.anim),
                         (0, [], 0.0, "", None))
        self.assertTrue(dl.g_etapes.isHidden() and dl.apercu.isHidden())

    def test_fond_retire_apres_coup(self):
        dl = self.dl
        p, sans = image(self.d, "piper.png"), image(self.d, "piper_sans.png", 0, 80, 60)
        dl.anim = self._anim(p)
        lance = []
        with mock.patch.object(dl, "_lancer", lambda *a: lance.append(a[1])):
            self.assertTrue(dl._maj_image_animation("piper", sans))
            self.assertFalse(dl._maj_image_animation("autre", sans))
        v = dl.anim["libre"]["ressources"]["images"]["piper"]
        neuf = AI.lire(v["chemin"])
        self.assertNotEqual(v["chemin"], p)
        self.assertEqual((neuf.shape[:2], int(neuf[2, 2, 3]), len(lance)), ((120, 200), 0, 1))

    def test_fond_signale_avant_de_construire(self):
        dl = self.dl
        dl._mes_images = [{"id": "piper", "chemin": image(self.d, "piper.png"), "role": "telle"},
                          {"id": "logo", "chemin": image(self.d, "logo.png", 0), "role": "telle"},
                          {"id": "piste", "chemin": image(self.d, "piste.png"), "role": "telle", "decor": True}]
        dl._montrer_mes_images()
        with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=None) as q:
            self.assertFalse(dl._fonds_a_retirer())
            self.assertTrue("piper" in q.call_args[0][2] and "logo" not in q.call_args[0][2] and "piste" not in q.call_args[0][2])
        with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=1) as q:
            self.assertTrue(dl._fonds_a_retirer())
            self.assertTrue(dl._fonds_a_retirer())                          # réponse gardée : pas redemandé
            self.assertEqual(q.call_count, 1)

    def test_un_modele_sans_image_ne_refait_pas_mon_avion(self):
        from app import generateurs_video as GV
        dl = self.dl
        grok, kling = GV.guide("grok-guide"), GV.guide("kling-o3-guide")
        def prep():
            return {"images": [{"id": "piper", "telle": True}], "plans3d": [{"id": "x", "refs": ["piper"], "duree": 5}]}
        with mock.patch.object(MP, "modele_guide", lambda p: grok), mock.patch.object(GV, "guides", lambda p=None: [grok, kling]):
            p = prep()
            with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=0) as q:
                self.assertTrue(dl._guide_voit_mes_images(p))
                self.assertIn("Kling", q.call_args[0][3][1])
            self.assertEqual(p["plans3d"], [])
            with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=None):
                self.assertFalse(dl._guide_voit_mes_images(prep()))
            p = prep()
            with mock.patch("app.dialogues_motion_libre.choisir_clair", return_value=1):
                self.assertTrue(dl._guide_voit_mes_images(p))
            self.assertEqual((len(p["plans3d"]), dl.params["motion_pro_guide"]), (1, "kling-o3-guide"))
            self.assertIsNone(dl.proposer_raccord({}, "", {"id": "x"}))       # rien de payant proposé
        with mock.patch.object(MP, "modele_guide", lambda p: kling):
            self.assertTrue(dl._guide_voit_mes_images(prep()))
        dl.params["motion_pro_guide"] = ""

    def test_barre_d_actions_hors_defilement(self):
        from PySide6.QtWidgets import QScrollArea
        for b in (self.dl.b_creer, self.dl.b_fabriquer, self.dl.b_reduire, self.dl.barre, self.dl.etat):
            p = b.parentWidget()
            while p is not None and p is not self.dl:
                self.assertNotIsInstance(p, QScrollArea)
                p = p.parentWidget()
        self.assertLess(self.dl.minimumSizeHint().height(), 620)


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        self.d = tempfile.mkdtemp(prefix="philcut-t1263-")
        self.at = DialogueAtelierImage(None, image(self.d, "a.png"))

    def test_enlever_remettre_annuler(self):
        at = self.at
        m = np.zeros((120, 200), np.uint8)
        m[:, :50] = 255
        at.toile.poser_masque(m)
        self.assertTrue(at.enlever_zone())
        self.assertEqual((int(at.img[10, 10, 3]), int(at.img[60, 100, 3])), (0, 255))
        at.toile.poser_masque(m)
        self.assertTrue(at.remettre_zone())
        self.assertEqual((int(at.img[10, 10, 3]), int(at.img[10, 10, 0])), (255, 180))
        self.assertEqual(len(at.historique), 2)
        at.revenir_a(0)
        self.assertEqual((len(at.historique), len(at.refaire), int(at.img[10, 10, 3])), (0, 2, 255))
        at.retablir()
        self.assertEqual(int(at.img[10, 10, 3]), 0)

    def test_trait_de_pinceau_annulable_et_liste(self):
        at = self.at
        at.show()
        app.processEvents()
        vp = at.toile.viewport()
        c = at.toile.mapFromScene(100, 60)
        QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, c)
        QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, c + QPoint(1, 0))
        self.assertGreater(int(at.toile.masque_np().max()), 200)
        self.assertEqual([h["nom"] for h in at.historique], ["Pinceau"])
        at.b_enlever_zone.click()
        self.assertEqual(at.historique[-1]["nom"], "Enlever la zone peinte")
        menu = at.menu_historique()
        self.assertIn("Enlever la zone peinte", menu.actions()[0].text())
        menu.close()
        at.revenir()
        self.assertGreater(int(at.toile.masque_np().max()), 200)            # la zone peinte est revenue
        at.revenir()
        self.assertEqual(int(at.toile.masque_np().max()), 0)
        at.hide()


class Boutons(unittest.TestCase):
    def test_choisir_clair(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QMessageBox
        from app.widgets import choisir_clair

        def clic(texte):
            def f():
                m = next(w for w in app.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible())
                next(b for b in m.buttons() if b.text() == texte).click()
            QTimer.singleShot(50, f)
        clic("Tout refaire")
        self.assertEqual(choisir_clair(None, "t", "x", ["Reprendre", "Tout refaire"], annuler=False), 1)
        clic("Annuler")
        self.assertIsNone(choisir_clair(None, "t", "x", ["Lancer"]))


if __name__ == "__main__":
    unittest.main()
