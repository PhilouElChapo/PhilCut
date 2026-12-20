"""1.4.157 (Philippe, 19/12 : « vidéo complexe comme le tarmac : Muse Video 2 ; moyenne, simple : Grok ») : Muse Video 2 par
fal.ai : demande (20 images, première image, voix), vidéo envoyée aux règles de Muse, prolonger, retoucher, moteur conseillé
selon la scène, comparaison côte à côte."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, generateurs_video as GV, moteur, pas_a_pas as PAP, sequence_ia as Q


class Muse(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1248-")
        self.im = []
        for k in range(25):
            f = os.path.join(self.d, f"i{k}.png")
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=0x{k * 9:02x}4060:s=640x640", "-frames:v", "1", f])
            self.im.append(f)
        self.voix = os.path.join(self.d, "voix.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=40", self.voix])
        self.video = os.path.join(self.d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x480:d=2.5:r=30", "-f", "lavfi", "-i",
                       "sine=f=220:d=2.5", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", self.video])
        self.params = {"clef_fal": "fal-test", "clef_xai": "xai-test"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_modeles(self):
        m = GV.modele("muse-2-ref", self.params)
        self.assertEqual((m["prix_s"], m["max_images"], min(m["durees"]), max(m["durees"])), (0.08, 20, 4, 30))
        self.assertEqual(GV.niveau(m), "complexe")
        self.assertEqual(GV.niveau(GV.modele("grok-15-ref")), "simple")
        self.assertEqual(GV.niveau(GV.modele("kling-3-pro")), "autre")
        self.assertEqual(GV.prix(m, 15), 1.2)
        self.assertEqual(GV.prix(m, 2), 0.32)                # 4 s au moins
        self.assertEqual(GV.prix_muse_prolonger(8, 10), 1.44)

    def test_corps_references_voix(self):
        m = GV.modele("muse-2-ref")
        refs = [("Maxime", self.im[0:8]), ("Hôtesse", self.im[8:16]), ("Falcon 10", self.im[16:25])]
        envoyes = []
        corps = GV.corps_muse("k", m, "They walk to the plane.", 12, "9:16", image=self.im[24], references=refs,
                              voix=[("Hôtesse", self.voix)], envoyer=lambda ch: envoyes.append(ch) or f"url{len(envoyes)}")
        self.assertEqual(len(corps["reference_image_urls"]), 20)            # 1 départ + 19 références
        self.assertEqual(corps["duration"], 12)
        self.assertEqual(corps["aspect_ratio"], "9:16")
        self.assertTrue(corps["prompt"].startswith("La vidéo commence EXACTEMENT par @Image1"))
        self.assertIn("@Image2 est Maxime.", corps["prompt"])                 # 1.4.164 : les images nommées
        self.assertIn("Hôtesse speaks with the voice of @Audio1", corps["prompt"])
        self.assertIn("They walk to the plane.", corps["prompt"])
        self.assertEqual(len(corps["reference_audio_urls"]), 1)
        ref_voix = envoyes[-1]
        self.assertLessEqual(float(moteur.sonder(ref_voix)["duree"]), 25.5)
        # les trois fiches passent avant les vues d'appui ; celles d'une personne restent ensemble
        ch = GV.choisir_images_muse(refs, 5)
        self.assertEqual([(n, r) for n, _i, r in ch], [("Maxime", "fiche"), ("Maxime", "appui"), ("Hôtesse", "fiche"),
                                                        ("Hôtesse", "appui"), ("Falcon 10", "fiche")])

    def test_generer_passe_par_fal(self):
        vus = {}

        def faux(cle, point, corps, sortie, progression=None, arret=None, attente=300.0):
            vus.update(point=point, corps=corps)
            shutil.copy(self.video, sortie)
            return sortie
        with mock.patch.object(GV, "attendre_fal", faux), mock.patch.object(GV, "televerser", lambda c, ch: "u:" + os.path.basename(ch)):
            GV._generer_sans_compte(self.params, "muse-2-ref", "A shot.", os.path.join(self.d, "o.mp4"), 33, "16:9",
                                    references=[("Maxime", self.im[:2])], voix=[("Maxime", self.voix)])
            self.assertEqual(vus["point"], "meta/muse-video-2/reference-to-video")
            self.assertEqual(vus["corps"]["duration"], 30)
            self.assertIn("reference_audio_urls", vus["corps"])
            GV._generer_sans_compte(self.params, "muse-2", "A shot.", os.path.join(self.d, "o2.mp4"), 6, "21:9", image=self.im[0])
            self.assertEqual(vus["point"], "meta/muse-video-2/image-to-video")
            self.assertEqual((vus["corps"]["duration"], vus["corps"]["aspect_ratio"]), (6, "21:9"))
            self.assertIn("image_url", vus["corps"])

    def test_video_envoyee(self):
        s, d = GV.video_pour_muse(self.video, os.path.join(self.d, "m.mp4"))
        info = moteur.sonder(s)
        v = info.get("video") or {}
        self.assertEqual((v.get("largeur"), v.get("hauteur")), (960, 720))   # 4:3, la forme la plus proche
        self.assertGreaterEqual(float(info["duree"]), 4.0)
        self.assertAlmostEqual(float(v.get("cadence") or v.get("fps") or 24), 24, delta=0.1)

    def test_prolonger_retoucher(self):
        vus = []

        def faux(cle, point, corps, sortie, progression=None, arret=None, attente=300.0):
            vus.append((point, corps))
            shutil.copy(self.video, sortie)
            return sortie
        with mock.patch.object(GV, "attendre_fal", faux), mock.patch.object(GV, "televerser", lambda c, ch: "u"):
            suite, d0 = GV.prolonger_muse(self.params, self.video, "She climbs the stairs.", 40, os.path.join(self.d, "s.mp4"),
                                          references=[("Hôtesse", self.im[:1])])
            GV.retoucher_muse(self.params, self.video, "The stairs are white.", os.path.join(self.d, "r.mp4"))
        self.assertEqual(vus[0][0], GV.MUSE_PROLONGER)
        self.assertEqual(vus[0][1]["duration"], 30)
        self.assertIn("video_url", vus[0][1])
        self.assertNotIn("aspect_ratio", vus[0][1])
        self.assertAlmostEqual(d0, 2.5, delta=0.2)
        self.assertEqual(vus[1][0], GV.MUSE_RETOUCHE)
        self.assertTrue(vus[1][1]["prompt"].startswith("Edit @Video1, do not continue it"))

    def test_conseil_selon_scene(self):
        seq = Q.nouvelle() if hasattr(Q, "nouvelle") else {"personnages": [], "plans": []}
        seq["personnages"] = [Q.personnage("A"), Q.personnage("B")]
        seq["plans"] = [Q.plan("x", ["A"], duree=8)]
        self.assertEqual(A.complexite(seq)[0], "simple")
        self.assertEqual(A.moteur_conseille(self.params, seq), "grok-15-ref")
        seq["personnages"].append(Q.personnage("Falcon"))
        self.assertEqual(A.complexite(seq)[0], "complexe")
        self.assertEqual(A.moteur_conseille(self.params, seq), "muse-2-ref")
        self.assertEqual(A.moteur_conseille({"clef_xai": "x"}, seq), "grok-15-ref")    # sans clef fal : Grok
        seq["moteur"] = "muse-2-ref"
        self.assertTrue(PAP.par_muse(seq, self.params))
        seq["moteur"] = "grok-15-ref"
        self.assertFalse(PAP.par_muse(seq, self.params))
        self.assertTrue(PAP.par_muse(seq, {"clef_fal": "f"}))

    def test_parole_et_comparaison(self):
        seq = {"titre": "t", "plans": [Q.plan("x", ["Hôtesse"], duree=6)], "personnages": [Q.personnage("Hôtesse")], "dossier": self.d}
        seq["plans"][0]["dit"] = {"texte": 'Bienvenue "à bord"', "qui": "Hôtesse", "voix": {"chemin": self.voix}}
        texte, voix = Q.parole_muse(seq, seq["plans"][0], "Shot.")
        self.assertIn("Bienvenue 'à bord'", texte)
        self.assertEqual(voix, [("Hôtesse", self.voix)])          # 1.4.164 : le nom de la fiche

        def fab(s, i, params, mv, progression=None, arret=None):
            f = os.path.join(self.d, f"{mv}.mp4")
            shutil.copy(self.video, f)
            return f
        with mock.patch.object(Q, "dossier", lambda s: self.d):
            r = Q.comparer_moteurs(seq, 0, self.params, ["muse-2-ref", "grok-15-ref"], fabriquer=fab)
        info = moteur.sonder(r["comparaison"])
        self.assertEqual((info["video"]["hauteur"]), 540)
        self.assertGreater(info["video"]["largeur"], 1000)
        seq["plans"][0]["fichier"] = self.video
        f = Q.garder_comparaison(seq, 0, "muse-2-ref")
        self.assertTrue(f.endswith("muse-2-ref.mp4"))
        self.assertIn(os.path.join(self.d, "grok-15-ref.mp4"), seq["plans"][0]["prises"])
        self.assertIn(self.video, seq["plans"][0]["prises"])

    def test_bouton_comparer(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params.update(self.params)
        m = ed.projet.ajouter_media(self.video, moteur.sonder(self.video))
        c = ed.projet.ajouter_clip(m["id"], "video", 0.0)
        dl = ed.assistant_creation(c)
        dl.apercu.charger = lambda *a, **k: None
        dl.apercu.arreter = lambda: None
        dl.apercu.show = lambda: None
        dl.seq["plans"] = [Q.plan("x", [], duree=5)]
        dl.l_plans.clear()
        dl.l_plans.addItem("1")
        dl.l_plans.setCurrentRow(0)
        self.assertEqual(dl.moteurs_a_comparer(), ["muse-2-ref", "grok-15-ref"])
        dl._test_oui, dl._test_choix = True, 0

        def fab(s, i, params, mv, progression=None, arret=None):
            g = os.path.join(self.d, f"ui_{mv}.mp4")
            shutil.copy(self.video, g)
            return g
        with mock.patch.object(Q, "dossier", lambda s: self.d):
            dl.comparer_moteurs(fabriquer=fab)
            self.assertTrue(commun.attendre(lambda: dl.seq["plans"][0].get("moteur_garde") == "muse-2-ref", 60)
                            if hasattr(commun, "attendre") else _attendre(lambda: dl.seq["plans"][0].get("moteur_garde")))
        self.assertIn("Muse", dl.etat.text())
        dl.close()


def _attendre(cond, s=60):
    import time
    t = time.time()
    while time.time() - t < s:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


if __name__ == "__main__":
    unittest.main()
