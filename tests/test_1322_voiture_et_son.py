"""1.4.245 (Philippe, 01/01/2027) : changer la voiture d'une vidéo d'après une photo (HappyWan) ; le son d'après l'image (Sonilo)."""
import os, shutil, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import generateurs_video as GV, moteur, sequence_ia as Q, son_video as SV, zone_video as ZV
from app.fenetre import Fenetre
from app.widgets import debordements
from test_1276_trace_deplacements import image


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1322-")
        self.v = commun.video_test(self.d, duree=6)
        for nom, par in (("televerser", lambda c, p: "http://x/" + os.path.basename(p)), ):
            m = mock.patch.object(GV, nom, par)
            m.start()
            self.addCleanup(m.stop)
        m = mock.patch.object(Q, "_anglais", lambda t, *a, **k: t)
        m.start()
        self.addCleanup(m.stop)

    def attendre(self, f, s=20):
        fin = time.time() + s
        while not f() and time.time() < fin:
            app.processEvents()
            time.sleep(0.02)
        return f()


class Voiture(Base):
    def test_demande_et_son_remis(self):
        vu = {}

        def fal(cle, point, corps, sortie, *a, **k):
            vu.update(point=point, corps=corps)
            shutil.copy2(commun.video_test(self.d, "r.mp4", duree=4, son=False), sortie)
        s = os.path.join(self.d, "s.mp4")
        with mock.patch.object(GV, "attendre_fal", side_effect=fal):
            ZV.changer_photo({"clef_fal": "k"}, self.v, 1.0, 4.0, 1.0, [image(), image()], "the grey car", "a red car", s, "480p")
        self.assertEqual(vu["point"], "alibaba/happy-wan/edit-video")
        c = vu["corps"]
        self.assertEqual((c["resolution"], c["audio"], len(c["reference_image_urls"])), ("480p", False, 2))
        self.assertIn("Replace the grey car with the one shown in Image 1 and Image 2 (a red car)", c["prompt"])
        self.assertTrue(moteur.sonder(s).get("audio"))
        self.assertAlmostEqual(ZV.prix_photo(10), 2.0)
        with self.assertRaises(ZV.ErreurZoneVideo):
            ZV.changer_photo({"clef_fal": "k"}, self.v, 0, 4, 1.0, [], "x", "", s)

    def test_fenetre(self):
        from app.dialogues_zone_video import DialogueZoneVideo
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params["clef_fal"] = "k"
        ed.importer([self.v])
        self.assertTrue(self.attendre(lambda: ed.projet.medias))
        c = ed.projet.ajouter_clip(ed.projet.medias[0]["id"], "video", 0.0)
        d = DialogueZoneVideo(ed, c, 0.0, 6.0)
        d._test_oui = True
        d.show()
        prix = d.b_go.text()
        d.facon.setCurrentIndex(1)
        app.processEvents()
        self.assertTrue(d.w_photo.isVisible() and not d.phrase.isVisible())
        self.assertNotEqual(d.b_go.text(), prix)
        self.assertIsNone(d.lancer())                              # rien dit, aucune photo
        d.quoi.setText("la voiture")
        d.ajouter_photos([image()])
        self.assertFalse(debordements(d))
        self.assertLessEqual(d.width(), 1024)
        self.assertLessEqual(d.height(), 760)
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
        n = len(ed.projet.clips)
        with mock.patch.object(ZV, "changer_photo", side_effect=lambda *a, **k: self.v):
            d.lancer()
            self.assertTrue(self.attendre(lambda: d.resultat))
        self.assertEqual(len(ed.projet.clips), n + 1)
        d.facon.setCurrentIndex(0)
        self.assertEqual(d.b_go.text(), prix)
        d.hide()


class Son(Base):
    def son(self):
        p = os.path.join(self.d, "son.mp3")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=90:d=3", p])
        return p

    def test_son(self):
        vu = {}

        def dem(cle, point, corps, *a, **k):
            vu.update(point=point, corps=corps)
            return {"seed": 1, "audio": [{"url": "http://x/a.mp3"}]}
        s = os.path.join(self.d, "s.wav")
        with mock.patch.object(GV, "demande_fal", side_effect=dem), mock.patch.object(GV, "telecharger", side_effect=lambda u, c: shutil.copy2(self.son(), c)):
            SV.fabriquer({"clef_fal": "k"}, self.v, 0.0, 4.0, 2.0, "moteur", s)
        self.assertEqual((vu["point"], vu["corps"]["prompt"]), ("sonilo/v1.1/video-to-sound-effects", "moteur"))
        self.assertAlmostEqual(moteur.sonder(s)["duree"], 2.0, delta=0.05)         # plan accéléré 2 fois : 2 s dans le film
        self.assertEqual(SV._adresse({"a": 1, "x": {"y": {"url": "http://z"}}}), "http://z")
        self.assertEqual(SV._adresse({"erreur": "rien"}), "")
        self.assertAlmostEqual(SV.prix(15), 0.14, delta=0.01)

    def test_fenetre(self):
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params["clef_fal"] = "k"
        ed.importer([self.v])
        self.assertTrue(self.attendre(lambda: ed.projet.medias))
        c = ed.projet.ajouter_clip(ed.projet.medias[0]["id"], "video", 1.0)
        d = ed.son_d_apres_image(c["id"])
        d._test_oui = d._test_sans_lecteur = True
        with mock.patch.object(SV, "fabriquer", side_effect=lambda *a, **k: self.son()):
            d.fabriquer()
            self.assertTrue(self.attendre(lambda: d.essais.count()))
        app.processEvents()
        self.assertFalse(debordements(d))
        d.poser()
        x = ed.projet.clips[-1]
        self.assertIn(x["piste"], ed.projet.pistes_audio())
        self.assertAlmostEqual(x["debut"], 1.0)
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"] + "2.png")
        d.hide()


if __name__ == "__main__":
    unittest.main()
