"""1.4.207 : changer la tenue dans un plan (WearAct chez Modal, Muse par fal.ai), l'objet qui fond (Grok), la transition fonte.
Rien ne part sur le réseau : les services sont remplacés par de fausses fonctions."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import calcul_modal as CM, effets_ia as EI, fonte as FO, generateurs_video as V, moteur, tenue_video as TV


def video(chemin, taille="640x360", d=3, son=True, source="testsrc"):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"{source}=s={taille}:d={d}:r=25"]
                  + (["-f", "lavfi", "-i", f"sine=440:d={d}"] if son else []) + ["-pix_fmt", "yuv420p", chemin])
    return chemin


class Fonte(unittest.TestCase):
    def test_du_premier_plan_au_second(self):
        a, b = np.full((180, 320, 3), 40, np.uint8), np.full((180, 320, 3), 200, np.uint8)
        c = FO._coulures(320, 180, 3)
        self.assertTrue((FO.image(a, b, 0, c) == a).all())
        self.assertTrue((FO.image(a, b, 1, c) == b).all())
        u = FO.fin_utile(320, 180, c)
        parts = [float((FO.image(a, b, u * t, c) > 150).mean()) for t in (0.3, 0.6, 0.9)]
        self.assertLess(parts[0], parts[1])
        self.assertLess(parts[1], parts[2])
        self.assertGreater(FO.bord(320, 180, u, c).min(), 180)          # tout l'ancien plan est parti, tous formats
        for L, H in ((1080, 1920), (1080, 1080)):
            c = FO._coulures(L, H, 3)
            self.assertGreater(FO.bord(L, H, FO.fin_utile(L, H, c), c).min(), H)

    def test_clip(self):
        d = tempfile.mkdtemp()
        s = FO.transition(np.full((181, 321, 3), 40, np.uint8), np.full((90, 160, 3), 200, np.uint8), os.path.join(d, "f.mp4"), 0.8, 25)
        i = moteur.sonder(s)
        self.assertAlmostEqual(i["duree"], 0.8, delta=0.1)
        with self.assertRaises(InterruptedError):
            FO.transition(np.zeros((90, 160, 3), np.uint8), np.zeros((90, 160, 3), np.uint8), os.path.join(d, "g.mp4"), arret=lambda: True)


class Tenue(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = video(os.path.join(self.d, "plan.mp4"))

    def test_wearact_seulement_les_tenues_livrees(self):
        ts = TV.tenues({}, "wearact")
        self.assertGreater(len(ts), 10)
        self.assertTrue(all(t["id"].startswith("cat:") and os.path.exists(t["image"]) for t in ts))
        self.assertFalse({t["id"] for t in ts} & set(TV.ECARTEES))
        a_moi = {"id": "biblio:x", "nom": "x", "description": "x", "en": "x", "image": self.src}
        with mock.patch.object(CM, "wearact_video", lambda *a, **k: self.fail("ne doit pas partir")):
            with self.assertRaises(ValueError):
                TV.fabriquer({}, "wearact", self.src, 0, 1, a_moi, os.path.join(self.d, "s.mp4"))

    def test_wearact_garde_le_son_et_la_duree(self):
        vu = {}

        def faux(params, v, image, consigne, progression=None):
            vu.update(info=moteur.sonder(v), image=image, consigne=consigne)
            petit = video(os.path.join(self.d, "480.mp4"), "832x480", 2, son=False)
            return open(petit, "rb").read(), 12.0
        t = next(x for x in TV.tenues({}, "wearact") if x["id"] == "cat:t_smoking")
        with mock.patch.object(CM, "wearact_video", faux):
            s = TV.fabriquer({}, "wearact", self.src, 0.5, 2.0, t, os.path.join(self.d, "s.mp4"))
        i = moteur.sonder(s)
        self.assertTrue(i.get("audio"))
        self.assertEqual(i["video"]["hauteur"], 480)
        self.assertAlmostEqual(vu["info"]["duree"], 2.0, delta=0.1)
        self.assertIn("[image1]", vu["consigne"])
        self.assertIn("tuxedo", vu["consigne"])
        possibles = TV.agrandissements({"clef_modal": "a:b"}, s)
        self.assertEqual([p[0] for p in possibles if p[0] != "local"][:2], ["720", "1080"])
        self.assertEqual([p for p in TV.agrandissements({}, s) if p[0] != "local"], [])

    def test_tenue_d_essai_sans_bibliotheque(self):
        from app import bibliotheque_creations as B, sequence_ia as Q
        vu = {}

        def grok(params, v, consigne, sortie, progression=None, arret=None, conserver=True):
            vu.update(consigne=consigne, conserver=conserver)
            return video(sortie, "1280x720", 1)
        t = TV.essai("pantalon en tweed brun", piece=True)
        pa = {"clef_xai": "x", "clef_modal": "a:b", "clef_fal": "a:b"}
        self.assertEqual(TV.moteur_pour(pa, t, "wearact"), "grok")          # jamais WearAct, qui n'a pas de filtre
        with mock.patch.object(V, "retoucher_xai", grok), mock.patch.object(Q, "_anglais", lambda a, b: "brown tweed trousers"), \
                mock.patch.object(B, "garder", lambda *a, **k: self.fail("rien ne doit être gardé")):
            TV.fabriquer(pa, "grok", self.src, 0, 1.0, t, os.path.join(self.d, "g.mp4"))
        self.assertIn("brown tweed trousers", vu["consigne"])
        self.assertIn("all the other clothes stay the same", vu["consigne"])
        self.assertFalse(vu["conserver"])
        photo = TV.essai("", next(x["image"] for x in TV.tenues({}, "wearact")))
        self.assertEqual(TV.moteur_pour(pa, photo, "grok"), "muse")
        with mock.patch.object(CM, "wearact_video", lambda *a, **k: self.fail("ne doit pas partir")):
            with self.assertRaises(ValueError):
                TV.fabriquer(pa, "wearact", self.src, 0, 1, photo, os.path.join(self.d, "s.mp4"))
        with self.assertRaises(ValueError):
            TV.essai("  ")

    def test_muse_recoit_la_tenue(self):
        vu = {}

        def faux(params, v, consigne, sortie, progression=None, arret=None, references=None):
            vu.update(consigne=consigne, refs=references)
            return video(sortie, "1280x720", 1)
        t = next(x for x in TV.tenues({}, "muse") if x.get("image"))
        with mock.patch.object(V, "retoucher_muse", faux):
            TV.fabriquer({}, "muse", self.src, 0, 1.0, t, os.path.join(self.d, "m.mp4"))
        self.assertEqual(len(V.choisir_images_muse(vu["refs"], 19)), 1)
        self.assertIn("@Image1", vu["consigne"])


class Fenetres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        cls.f = Fenetre()
        cls.ed = cls.f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        cls.src = video(os.path.join(d, "plan.mp4"))
        p = cls.ed.projet
        m = p.ajouter_media(cls.src, moteur.sonder(cls.src))
        cls.c = p.ajouter_clip(m["id"], "video", 0.0, 0.0, 2.0)
        p.ajouter_clip(m["id"], "video", 2.0, 0.0, 1.0)

    def _atelier(self, ident):
        from app.dialogues_creatif import DialogueAtelierIA
        dl = DialogueAtelierIA(self.ed, "video")
        for r in range(dl.liste.count()):
            dl.liste.setCurrentRow(r)
            if dl.effet()["id"] == ident:
                return dl
        self.fail(ident)

    def test_dans_les_effets_tout_faits(self):
        from app.widgets import debordements
        ids = {e["id"] for e in EI.tous({}) if e["famille"] == "video"}
        self.assertTrue({"v_tenue", "v_transition_fonte", "g_fond_glace", "g_fond_chocolat", "g_fond_cire"} <= ids)
        self.ed.timeline.position = 1.9
        dl = self._atelier("v_transition_fonte")
        dl.show()
        app.processEvents()
        self.assertTrue(dl._disponible(dl.effet())[0])
        self.assertAlmostEqual(dl._valeur_force(), 1.6, delta=0.05)
        dl.creer()
        self.assertTrue(dl.tache.wait(60000))
        for _i in range(20):
            app.processEvents()
        self.assertIsNone(dl.tache.erreur)
        self.assertTrue(os.path.exists(dl.resultat))
        self.assertAlmostEqual(dl._pose, 2.0 - 0.8, delta=0.06)
        self.assertEqual(debordements(dl), [])
        dl.close()

    def test_objet_qui_fond_par_grok(self):
        from PySide6.QtWidgets import QMessageBox
        dl = self._atelier("g_fond_chocolat")
        self.assertEqual(dl._valeur_force(), 5)
        dl._charger_source()
        vu = {}

        def faux(params, ident, consigne, sortie, duree=5, format_="16:9", image=None, *a, **k):
            vu.update(ident=ident, consigne=consigne, duree=duree, format=format_, image=image)
            return video(sortie, "640x360", 1, son=False)
        questions = []
        self.ed.params["clef_xai"] = "x"
        with mock.patch.object(V, "clef", lambda p, f: "x"), mock.patch.object(V, "generer", faux), \
                mock.patch.object(QMessageBox, "question", lambda *a, **k: (questions.append(a[2]), QMessageBox.Yes)[1]):
            dl.creer()
            self.assertTrue(dl.tache.wait(60000))
            for _i in range(20):
                app.processEvents()
        self.ed.params["clef_xai"] = ""
        self.assertIsNone(dl.tache.erreur)
        self.assertEqual((vu["duree"], vu["format"]), (5, "16:9"))
        self.assertIn("chocolate", vu["consigne"])
        self.assertTrue(os.path.exists(vu["image"]))
        self.assertIn("$", questions[0])
        dl.close()

    def test_fenetre_de_la_tenue(self):
        from app.dialogues_tenue_video import DialogueTenueVideo
        from app.widgets import debordements
        self.ed.params["clef_modal"] = "ak:as"
        dl = DialogueTenueVideo(self.ed, self.c, 0.0, 2.0)
        dl.show()
        app.processEvents()
        self.assertEqual(dl.moteur.currentData(), "wearact")
        self.assertFalse(dl.b_go.isEnabled())                            # sans la case, rien ne part
        dl._test_oui = True
        self.assertIsNone(dl.fabriquer())
        dl.accord.setChecked(True)
        self.assertTrue(dl.b_go.isEnabled())
        self.assertEqual(debordements(dl), [])

        self.ed.params["clef_xai"] = "x"                                  # une tenue d'essai : en tête de liste, oubliée ensuite
        dl.ajouter(TV.essai("jupe en cachemire beige"))
        self.assertEqual(dl.moteur.currentData(), "grok")
        self.assertEqual(dl.tenue()["source"], "essai")
        self.assertFalse(dl.b_garder.isHidden())
        self.assertEqual(debordements(dl), [])
        autre = DialogueTenueVideo(self.ed, self.c, 0.0, 2.0)
        self.assertFalse([1 for i in range(autre.liste.count()) if autre.liste.item(i).data(0x0100)["id"].startswith("essai")])
        autre.close()

        from app import tenue_composee as TC                            # 1.4.211 : photos vérifiées, puis WearAct
        img = next(x["image"] for x in TV.tenues({}, "wearact"))
        photo = dict(TV.essai("", img), photo=True, verifiee=True, categorie="nuit", empreinte=TC.empreinte(img), personne=True)
        with mock.patch.object(TV, "verifier_photo", lambda p, c, piece: (photo, True)):
            dl.photos([img, img])
            self.assertTrue(dl.tache.wait(60000))
            for _i in range(20):
                app.processEvents()
        self.assertEqual((dl.moteur.currentData(), dl.tenue()["id"]), ("wearact", photo["id"]))
        self.assertIn("seuls", dl.etat.text())
        self.assertTrue(dl.b_go.isEnabled())
        self.assertEqual(debordements(dl), [])

        def faux(params, moteur_, chemin, debut, duree, tenue, sortie, *a, **k):
            return video(sortie, "832x480", 2)
        with mock.patch.object(TV, "fabriquer", faux):
            dl.fabriquer()
            self.assertTrue(dl.tache.wait(60000))
            for _i in range(20):
                app.processEvents()
        self.assertTrue(dl.resultat)
        self.assertGreaterEqual(dl.plus.count(), 2)
        self.assertEqual(debordements(dl), [])
        n = len(self.ed.projet.pistes_video())
        dl.poser()
        self.assertTrue(any((c.get("nom") or "").strip() and self.ed.projet.media(c["media"])["chemin"] == dl.resultat
                            for p in self.ed.projet.pistes_video()[1:] for c in self.ed.projet.clips_piste(p)), n)
        self.ed.params["clef_modal"] = self.ed.params["clef_xai"] = ""
        dl.close()


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
