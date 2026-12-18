"""1.4.156 (Philippe, 18/12 : « on fait A et C ») : finesse du montage : coupes dans les creux de volume, relecture par une 2e
transcription, pas d'éclair d'image à côté d'un plan posé au-dessus, musique 15 dB sous la voix."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import finesse as F, moteur
from app.projet import Projet, fin_clip


class Finesse(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1246-")
        self.video = os.path.join(self.d, "v.mp4")       # son : 1 s de note, 0,5 s de silence, 4,5 s de note
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=6:r=25", "-f", "lavfi", "-i",
                       "sine=f=220:d=6", "-af", "volume='if(between(t,1,1.5),0,1)':eval=frame", "-shortest", "-pix_fmt",
                       "yuv420p", "-c:a", "aac", self.video])
        self.image = os.path.join(self.d, "i.png")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=320x180", "-frames:v", "1", self.image])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_creux(self):
        env = F.enveloppe(self.video)
        self.assertGreater(len(env), 500)
        t = F.caler(env, 0.97)                            # au bord de la note : glisse dans le silence
        self.assertTrue(1.0 <= t <= 1.05, t)
        self.assertEqual(F.caler(env, 3.0), 3.0)          # en pleine note : ne bouge pas
        (a, b), = F.caler_plages([(0.96, 1.53)], env)
        self.assertTrue(a >= 1.0 and b <= 1.5 and b > a, (a, b))
        self.assertEqual(F.caler(None, 2.0), 2.0)

    def test_redites_et_relecture(self):
        mots = [{"mot": w, "t0": i * 0.4, "t1": i * 0.4 + 0.3} for i, w in enumerate("un autre exemple un autre exemple de de la".split())]
        self.assertEqual(F.redites(mots), [(0, 2)])       # « de de » : mot court, laissé
        p = Projet("x", "16:9")
        m = p.ajouter_media(self.video)
        p.ajouter_clip(m["id"], "video", 0.0, 0.0, 3.0)
        p.ajouter_clip(m["id"], "video", 3.0, 3.5, 6.0)   # une coupe : 0,5 s en moins
        segs = [(0.0, 5.0, "", [(0.2, 0.5, "voilà"), (0.6, 0.9, "voilà"), (1.6, 1.9, "euh"), (2.2, 2.5, "donc"),
                                (4.6, 4.9, "fin")])]
        trouve, texte = F.relire(p, {}, transcrire=lambda ch: segs)
        genres = [f["genre"] for f in trouve]
        self.assertEqual(sorted(genres), ["blanc", "hesitation", "redite"])
        self.assertEqual(texte, "voilà voilà euh donc fin")
        blanc = next(f for f in trouve if f["genre"] == "blanc")
        self.assertTrue(2.6 < blanc["t0"] < blanc["t1"] < 4.6)
        avant = fin_clip(p.clips_piste("video")[-1])
        enleve, n = F.corriger(p, [f for f in trouve if f["genre"] != "blanc"])
        self.assertGreater(enleve, 0.3)
        self.assertLess(max(fin_clip(c) for c in p.clips_piste("video")), avant - 0.3)

    def test_flashs(self):
        p = Projet("x", "16:9")
        m = p.ajouter_media(self.video)
        p.ajouter_clip(m["id"], "video", 0.0, 0.0, 2.0)
        p.ajouter_clip(m["id"], "video", 2.0, 2.0, 3.0)   # même rush qui continue : pas une coupe
        p.ajouter_clip(m["id"], "video", 3.0, 3.8, 5.8)   # vraie coupe à 3,0
        self.assertEqual(F.coupes_base(p), [0.0, 3.0, 5.0])
        p.ajouter_piste("video")
        im = p.ajouter_media(self.image)
        c = p.ajouter_clip(im["id"], p.pistes_video()[1], 3.3, 0.0, 1.4)      # 0,3 s après la coupe, finit 0,3 s avant la fin
        c["nom"] = "Image"
        fl = F.flashs(p)
        self.assertEqual([(f["bord"], f["vers"]) for f in fl], [("debut", 3.0), ("fin", 5.0)])
        for f in fl:
            self.assertTrue(F.corriger_flash(p, f))
        self.assertAlmostEqual(c["debut"], 3.0)
        self.assertAlmostEqual(fin_clip(c), 5.0, places=2)
        self.assertEqual(F.flashs(p), [])
        petit = p.ajouter_clip(im["id"], p.pistes_video()[1], 0.2, 0.0, 1.0)
        petit["incrust"] = {"echelle": 0.4}               # une vignette ne cache pas l'image : pas d'éclair
        self.assertEqual(F.flashs(p), [])

    def test_musique(self):
        self.assertAlmostEqual(F.gain_musique(-9.0), 10 ** (-20 / 20), places=2)     # -14 - 15 - (-9) = -20 dB
        self.assertEqual(F.gain_musique(None), round(10 ** (-17 / 20), 3))

    def test_fenetre(self):
        from PySide6.QtWidgets import QWidget
        from app.dialogues_relecture import DialogueRelecture
        p = Projet("x", "16:9")
        m = p.ajouter_media(self.video)
        p.ajouter_clip(m["id"], "video", 0.0, 0.0, 6.0)
        ed = QWidget()
        ed.projet, ed.params, ed.vus = p, {}, []
        ed.aller_a = lambda t: ed.vus.append(t)
        ed.rafraichir = lambda: ed.vus.append("r")
        d = DialogueRelecture(ed)
        segs = [(0.0, 5.0, "", [(0.2, 0.5, "bonjour"), (2.0, 2.3, "bonjour"), (2.4, 2.7, "à"), (2.8, 3.0, "tous")])]
        t = d.relire(transcrire=lambda ch: segs)
        t.wait(30000)
        t0 = time.time()
        while not d.trouve and time.time() - t0 < 10:
            app.processEvents()
        self.assertEqual([f["genre"] for f in d.trouve], ["redite"])
        d.aller(0)
        self.assertTrue(ed.vus and ed.vus[0] >= 0)
        enleve, n = d.corriger()
        self.assertGreater(enleve, 0.5)
        self.assertIn("r", ed.vus)


if __name__ == "__main__":
    unittest.main()
