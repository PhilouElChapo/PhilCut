"""1.4.150 (Philippe, 15/12 19h07) : assistant « Reel face caméra » : préparer (blancs, « euh », faux départs, -14 LUFS),
plan (IA ou règles), plans de coupe (rush, Pexels, IA), montage 9:16 sur la ligne de temps, retouche par une phrase."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import moteur, reel_face as RF, titres as T
from app.projet import Projet

PHRASE = ("Bonjour à tous. Euh aujourd'hui on va on va voir comment un avion décolle. La piste est longue, "
          "le moteur rugit, et les roues quittent le sol. Abonnez-vous !")


def mots_factices(debut=0.5, pas=0.32, blanc_a=(4, 1.4)):
    out, t = [], debut
    for i, w in enumerate(PHRASE.split()):
        if i == blanc_a[0]:
            t += blanc_a[1]                                   # un long blanc
        out.append([round(t, 3), round(t + pas - 0.06, 3), w])
        t += pas
    return out


class Briques(unittest.TestCase):
    def test_faux_departs_et_blancs(self):
        ms = [{"t0": a, "t1": b, "mot": w} for a, b, w in mots_factices()]
        fd = RF.faux_departs(ms)
        self.assertEqual([ms[i]["mot"] for i in fd], ["on", "va"])
        bl = RF.blancs_a_resserrer(ms, 0.0, 30.0)
        self.assertTrue(any(b - a > 1.0 for a, b in bl))                 # le long blanc
        self.assertTrue(all(b > a for a, b in bl))

    def test_plan_simple_et_normaliser(self):
        ms = [{"t0": a, "t1": b, "mot": w} for a, b, w in mots_factices()]
        prep = {"mots": ms, "apres": ms[-1]["t1"] + 0.3}
        beats = RF.plan_simple(prep, "Abonnez-vous")
        self.assertGreaterEqual(len(beats), 3)
        self.assertEqual(beats[0]["t0"], 0.0)
        self.assertAlmostEqual(beats[-1]["t1"], prep["apres"])
        self.assertTrue(all(a["t1"] == b["t0"] for a, b in zip(beats, beats[1:])))
        self.assertEqual(beats[-1]["grand"], "ABONNEZ-VOUS")
        self.assertTrue(any(b["visuel"] != "presentateur" for b in beats))
        n = RF.normaliser([{"t0": 0.2, "t1": 2, "visuel": "nimporte", "plan": {"source": "x"}},
                           {"t0": 2.5, "t1": 4, "visuel": "plein", "plan": {"source": "ia"}}], {"apres": 5.0, "mots": []})
        self.assertEqual((n[0]["visuel"], n[0]["t0"], n[1]["t0"], n[1]["t1"]), ("presentateur", 0.0, 2.25, 5.0))

    def test_planifier_par_ia(self):
        prep = {"mots": [{"t0": 0.5, "t1": 0.8, "mot": "Bonjour"}], "apres": 6.0}
        rep = '{"beats": [{"t0": 0, "t1": 3, "visuel": "presentateur", "cadre": "serre", "grand": "BONJOUR"},' \
              '{"t0": 3, "t1": 6, "visuel": "plein", "plan": {"source": "rush", "rush": "m:inconnu", "recherche": "plane"}}]}'
        beats, comment = RF.planifier(prep, {}, [], "", "", demander=lambda c, t: rep)
        self.assertEqual(comment, "ia")
        self.assertEqual(beats[1]["plan"]["source"], "pexels")            # rush inconnu : Pexels

    def test_animations_des_textes(self):
        for anim in ("construit", "doux", "pop", "mots"):
            t = {"texte": "DECOLLE", "debut": 1.0, "fin": 3.0, "x": 0.5, "y": 0.6, "taille": 1.8, "couleur": "#ED3B22",
                 "police": "Anton", "animation": anim, "mots_t": [[1.0, "le"], [1.4, "moteur"]], "effet_texte": "lueur",
                 "couleur2": "#ED3B22"}
            ev = T._evenements(t, 1080, 1920, 30)
            self.assertTrue(ev and ev[0].startswith("Dialogue:"), anim)
            self.assertIn("\\fnAnton", ev[0])


class Montage(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1243-")
        self.video = os.path.join(self.d, "face.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=16:r=25", "-f", "lavfi", "-i",
                       "sine=f=220:d=16", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", self.video])
        self.broll = os.path.join(self.d, "avion.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "smptebars=s=640x360:d=4:r=25", "-pix_fmt", "yuv420p", self.broll])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _prep(self):
        projet = Projet("Reel essai", "9:16")
        m = projet.ajouter_media(self.video)

        def faux_transcrire(projet, params, langue, prog, arret, piste, ids):
            projet.media(ids[0])["mots"] = mots_factices()
            return 1
        prep = RF.preparer(projet, m["id"], {}, transcrire=faux_transcrire)
        return projet, m, prep

    def test_preparer_puis_monter(self):
        projet, m, prep = self._prep()
        self.assertLess(prep["apres"], prep["avant"] - 1.5)                 # blancs, « euh », faux départ coupés
        self.assertNotIn("Euh", [x["mot"] for x in prep["mots"]])
        beats = RF.plan_simple(prep, "Abonnez-vous")
        vus = []
        remarques = RF.sourcer(beats, {}, [], os.path.join(self.d, "plans"), ia_permise=False,
                               chercher=lambda q: vus.append(q) or [{"url": "u" + q, "titre": "Avion", "auteur": "x",
                                                                     "licence": "", "page": "", "source": "pexels"}],
                               telecharger=lambda r: {"chemin": self.broll})
        self.assertTrue(vus)
        self.assertEqual(remarques, [])
        res = RF.construire(projet, prep, beats, m["id"], {"taille_textes": 1.25})
        self.assertGreater(res["plans"], 0)
        v2, v3 = projet.pistes_video()[1], projet.pistes_video()[2]
        plans = projet.clips_piste(v2)
        self.assertTrue(plans and all(c.get("reel_plan") for c in plans))
        self.assertTrue(any(e["id"] == "noir_blanc" for e in plans[0]["effets"]))
        if any(b["visuel"] == "partage" for b in beats):
            self.assertTrue(projet.clips_piste(v3))
        polices = {t["police"] for t in projet.titres}
        self.assertIn("Anton", polices)
        self.assertIn("Poppins", polices)
        self.assertTrue(any(t.get("animation") == "mots" and t.get("mots_t") for t in projet.titres))
        # une image du reel rendue (textes ASS, plans de coupe, partage)
        from app import export
        b = next((b for b in beats if b["visuel"] == "partage"), beats[1])
        png = export.image_rendue(projet, (b["t0"] + b["t1"]) / 2, os.path.join(self.d, "im.png"), largeur=360)
        self.assertTrue(os.path.getsize(png) > 1000)
        # reconstruire (retouche) ne double rien
        n_t, n_c = len(projet.titres), len(projet.clips)
        RF.construire(projet, prep, beats, m["id"], {"rythme": 0.85})
        self.assertLessEqual(len(projet.clips), n_c + 4)
        self.assertGreater(len(projet.titres), 0)
        self.assertLessEqual(len(projet.titres), n_t + 2)

    def test_fenetre(self):
        from app.dialogues_reel_face import DialogueReelFace

        class Faux:
            ajoutes = []

            def ajouter_onglet(self, p):
                self.ajoutes.append(p)
        f = Faux()
        dlg = DialogueReelFace(None, {}, None)
        dlg.fenetre = f
        dlg._test_oui = True
        dlg.c_video.insertItem(0, "face", self.video)
        dlg.c_video.setCurrentIndex(0)
        projet, m, prep = self._prep()
        dlg.base, dlg.media_id, dlg.prep = projet, m["id"], prep
        dlg.x_ia.setChecked(False)
        dlg.x_pexels.setChecked(False)
        t = dlg.proposer(demander=lambda c, x: '{"beats": [{"t0": 0, "t1": 4, "visuel": "presentateur", "grand": "BONJOUR"},'
                                                 '{"t0": 4, "t1": 30, "visuel": "presentateur", "cadre": "serre", "grand": "ABONNEZ"}]}')
        t.wait(20000)
        t0 = time.time()
        while not dlg.beats and time.time() - t0 < 20:
            app.processEvents()
        self.assertEqual(dlg.table.rowCount(), 2)
        dlg.table.item(0, 2).setText("salut")
        self.assertEqual(dlg.beats[0]["grand"], "SALUT")
        dlg.monter()
        t0 = time.time()
        while not f.ajoutes and time.time() - t0 < 30:
            app.processEvents()
            time.sleep(0.02)
        self.assertEqual(len(f.ajoutes), 1)
        self.assertTrue(f.ajoutes[0].nom.endswith("v1"))
        self.assertTrue(any(x.get("texte") == "SALUT" for x in f.ajoutes[0].titres))


if __name__ == "__main__":
    unittest.main()
