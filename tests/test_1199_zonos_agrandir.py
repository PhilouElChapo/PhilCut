"""1.4.99 : voix ZONOS3-Mini sur ce poste ; agrandir un plan en haute définition chez Modal (SeedVR2)."""
import os, sys, tempfile, time, unittest, unittest.mock, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np


def video_petite(d, duree=1.0):
    from app import moteur
    v = os.path.join(d, "petite.mp4")
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={duree}", "-f", "lavfi", "-i",
                   f"sine=f=330:d={duree}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", v])
    return v


def faux_modal(params, video, hauteur, progression=None):
    """Comme SeedVR2 : la vidéo agrandie (petit côté = hauteur), sans son."""
    from app import moteur
    sortie = video + f".grand{hauteur}.mp4"
    moteur.lancer(["-y", "-v", "error", "-i", video, "-an", "-vf", f"scale=-2:{hauteur}", "-c:v", "libx264", "-preset",
                   "ultrafast", sortie])
    with open(sortie, "rb") as f:
        return f.read(), 12.0


class Zonos(unittest.TestCase):
    def test_morceaux(self):
        from app import voix_zonos as VZ
        self.assertEqual(VZ.morceaux("  "), [])
        t = "Bonjour. " * 120
        m = VZ.morceaux(t, 100)
        self.assertTrue(all(len(x) <= 100 for x in m))
        self.assertEqual(" ".join(m).replace("  ", " "), t.strip())
        self.assertEqual(VZ.morceaux("Une seule phrase sans point"), ["Une seule phrase sans point"])

    def test_commande(self):
        from app import voix_zonos as VZ
        with unittest.mock.patch.object(VZ, "_fichiers", lambda: {"backbone": "b.gguf", "decodeur": "z.gguf",
                                                                  "encodeur": "s.gguf"}):
            c = VZ.commande("Salut.", "o.wav", "ref.wav", "emp.npy")
            self.assertEqual(c[1:5], ["b.gguf", "--tts", "Salut.", "o.wav"])
            self.assertIn("--clone", c)
            self.assertIn("--save-speaker-embedding", c)
            self.assertEqual(c[c.index("--zac") + 1], "z.gguf")
            d = tempfile.mkdtemp()
            emp = os.path.join(d, "e.npy")
            open(emp, "wb").write(b"x")
            c = VZ.commande("Salut.", "o.wav", "ref.wav", emp)       # empreinte gardée : plus d'extrait à relire
            self.assertIn("--speaker-embedding", c)
            self.assertNotIn("--clone", c)

    def test_dire_avec_faux_programme(self):
        from app import voix_zonos as VZ, voix_clone as V
        d = tempfile.mkdtemp()
        ref = os.path.join(d, "ref.wav")
        V.ecrire(ref, np.zeros(24000, np.float32))
        appels = []

        def faux(cmd, arret):
            appels.append(cmd)
            sortie, texte = cmd[4], cmd[3]
            court = len(appels) == 1                               # la première fois, la voix s'arrête trop tôt
            n = int(44100 * (0.5 if court else len(texte) / 15.0))
            with wave.open(sortie, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(44100)
                w.writeframes((np.sin(np.arange(n) / 20) * 8000).astype(np.int16).tobytes())
        with unittest.mock.patch.object(VZ, "_fichiers", lambda: {"backbone": "b.gguf", "decodeur": "z.gguf",
                                                                  "encodeur": "s.gguf"}), \
                unittest.mock.patch.object(VZ, "dossier_sorties", lambda: d):
            sortie, duree = VZ.dire("Première phrase. " * 40, ref, os.path.join(d, "out.wav"), lancer=faux)
        morceaux = VZ.morceaux("Première phrase. " * 40)
        self.assertGreater(len(morceaux), 1)                      # texte long : plusieurs morceaux
        self.assertEqual(len(appels), len(morceaux) + 1)          # le morceau trop court a été refait (autre graine)
        self.assertEqual(appels[1][appels[1].index("--seed") + 1], "2")
        attendu = sum(len(m) / 15.0 for m in morceaux) + 0.25 * (len(morceaux) - 1)
        self.assertAlmostEqual(duree, attendu, places=1)
        self.assertTrue(V.lire_mention(sortie))                   # le fichier dit qu'il est fait par IA
        self.assertIn("--save-speaker-embedding", appels[0])

    def test_dialogue_choix_du_moteur(self):
        from app.fenetre import Fenetre
        from app.dialogues_voix_suite import DialogueVoixSuite
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = DialogueVoixSuite(ed)
        self.assertEqual(dl.moteur.count(), 2)
        dl.moteur.setCurrentIndex(dl.moteur.findData("zonos"))
        self.assertIn("ZONOS3", dl.manque.text())                 # pas installé dans les essais : on dit quoi installer
        self.assertFalse(dl.langue.isEnabled())
        dl.moteur.setCurrentIndex(dl.moteur.findData("chatterbox"))
        self.assertTrue(dl.langue.isEnabled())
        self.assertEqual(ed.params["voix_suite_moteur"], "chatterbox")
        dl.close()


class Agrandir(unittest.TestCase):
    def test_cibles_et_prix(self):
        from app import agrandir_hd as AH, calcul_modal as CM
        self.assertEqual([c[1] for c in AH.cibles_utiles(1280, 720)], [1080, 1440, 2160])
        self.assertEqual([c[1] for c in AH.cibles_utiles(1920, 1080)], [1440, 2160])
        self.assertEqual(AH.cibles_utiles(3840, 2160), [])
        self.assertEqual([c[1] for c in AH.cibles_utiles(832, 480)], [720, 1080, 1440, 2160])
        self.assertGreater(CM.prix_agrandir(10, 2160), CM.prix_agrandir(10, 1080))
        self.assertGreater(CM.prix_agrandir(10, 2160), CM.prix_agrandir(2, 2160))

    def test_agrandir_avec_faux_modal(self):
        from app import agrandir_hd as AH, moteur
        d = tempfile.mkdtemp()
        v = video_petite(d)
        sortie = os.path.join(d, "grand.mp4")
        AH.agrandir({}, v, 0.0, 1.0, 1080, sortie, calcul=faux_modal)
        s = moteur.sonder(sortie)
        self.assertEqual(s["video"]["hauteur"], 1080)
        self.assertTrue(s.get("audio"))                           # le son d'origine est remis

    def test_fenetre_et_pose(self):
        from app.fenetre import Fenetre
        from app import moteur
        from app.dialogues_agrandir_hd import DialogueAgrandirHD
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = video_petite(d)
        mb = ed.projet.ajouter_media(v, moteur.sonder(v))
        c = ed.projet.ajouter_clip(mb["id"], "video", 0.0, 0.0, 1.0)
        ed.rafraichir()
        dl = DialogueAgrandirHD(ed, c, 0.0, 1.0)
        self.assertFalse(dl.b_go.isEnabled())                     # sans jeton Modal : on dit quoi faire
        self.assertIn("Modal", dl.etat.text())
        ed.params["clef_modal"] = "ak-x:as-y"
        dl = DialogueAgrandirHD(ed, c, 0.0, 1.0)
        self.assertEqual(dl.cible.currentData(), 2160)
        dl.cible.setCurrentIndex(dl.cible.findData(1080))
        self.assertIn("$", dl.b_go.text())
        dl._test_oui, dl._test_calcul = True, faux_modal
        avant = len(ed.projet.clips)
        t = dl.lancer()
        t0 = time.time()
        while t.isRunning() and time.time() - t0 < 60:
            app.processEvents()
            time.sleep(0.05)
        for _ in range(20):
            app.processEvents()
        self.assertTrue(dl.resultat and os.path.exists(dl.resultat))
        self.assertEqual(len(ed.projet.clips), avant + 1)        # posé au-dessus du film
        dl.close()


if __name__ == "__main__":
    import unittest.mock  # noqa: F401
    unittest.main()
