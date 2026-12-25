"""1.4.205 (Philippe, 25/12 : « ces plans ne sont pas raccord avec l'instrumentation ; quand ça chante, le mouvement de lèvres, bof ») :
les instruments du morceau, le musicien montré, Seedance 2.6 guidé par la chanson et recalé."""
import os, shutil, sys, tempfile, unittest, wave
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np      # noqa: E402
import commun      # noqa: E402
from PySide6.QtWidgets import QWidget      # noqa: E402
app = commun.application()
from app import clip_groupe as CG, clip_son as CS, generateurs_video as GV, instruments as INS, moteur      # noqa: E402


def ecrire(ch, x):
    x = np.stack([x, x], 1) if x.ndim == 1 else x
    with wave.open(ch, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return ch


def son(secondes, passages, f=220.0, vol=0.3):
    t = np.arange(int(secondes * 44100)) / 44100
    env = np.zeros_like(t)
    for a, b in passages:
        env[(t >= a) & (t < b)] = 1
    return vol * env * np.sin(2 * np.pi * f * t)


def faux_labo(genre, args, progression=None, arret=None):
    """Guitare de 0 à 20 s, violon de 20 à 40 s, batterie partout ; les autres pistes n'ont qu'une fuite."""
    assert genre == "instruments"
    d = args[args.index("--sortie") + 1]
    os.makedirs(d)
    jeu = {"drums": [(0, 40)], "ac_guitar": [(0, 20)], "strings": [(20, 40)]}
    for p in INS.PISTES:
        ecrire(os.path.join(d, p + ".wav"), son(40, jeu.get(p, [(0, 40)]), vol=0.3 if p in jeu else 0.002))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.morceau = ecrire(os.path.join(self.d, "morceau.wav"), son(40, [(0, 40)]) + son(40, [(3, 4), (9, 10)], 440, 0.2))


class TestInstruments(Base):
    def test_sans_carte_nvidia_on_previent(self):
        from unittest import mock
        from app import instruments as INS, labo_local as LL, packs_ia as P
        with mock.patch.object(P, "carte_graphique", lambda: ""):
            self.assertTrue(INS.lent())
            self.assertNotEqual(INS.lent(), LL.lent())
        with mock.patch.object(P, "carte_graphique", lambda: "NVIDIA GeForce RTX 3070"):
            self.assertEqual(INS.lent(), "")

    def test_qui_joue(self):
        p = INS.separer(self.morceau, lancer=faux_labo)
        self.assertEqual(set(p), set(INS.PISTES))
        self.assertEqual(INS.separer(self.morceau, lancer=None), p)              # jamais recalculé
        e = INS.ecouter(p)
        self.assertEqual(set(e["presents"]), {"drums", "ac_guitar", "strings"})    # les fuites ne comptent pas
        self.assertEqual({r for r, _p in INS.roles_dans(e, 5, 12)}, {"guitare", "batterie"})
        self.assertNotIn("cordes", [r for r, _p in INS.roles_dans(e, 5, 12)])
        self.assertIn("cordes", [r for r, _p in INS.roles_dans(e, 25, 32)])
        self.assertNotIn("guitare", [r for r, _p in INS.roles_dans(e, 25, 32)])

    def test_le_reste_redonne_le_morceau(self):
        p = INS.separer(self.morceau, lancer=faux_labo)
        r = INS.reste(self.morceau, [p["drums"]], os.path.join(self.d, "reste.wav"))

        def lire(f):
            with wave.open(f) as w:
                return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(int)
        a, b, c = lire(self.morceau), lire(r), lire(p["drums"])
        self.assertLessEqual(int(np.abs(b + c - a).max()), 1)

    def test_fenetre(self):
        from app.dialogues_separation import DialogueInstruments
        from app.projet import Projet
        ed = QWidget()
        ed.projet, ed.params, ed.rafraichir = Projet(), {}, lambda: None
        d = DialogueInstruments(ed, fichier=self.morceau)
        self.assertFalse(d.b_poser.isEnabled())
        p = INS.separer(self.morceau, lancer=faux_labo)
        d._fini((p, INS.ecouter(p)), None)
        self.assertEqual({k for k, c in d.cases.items() if c.isChecked()}, {"drums", "ac_guitar", "strings"})
        d.poser()
        self.assertEqual(sorted(m["separe"] for m in ed.projet.d["medias"] if m.get("separe")), ["ac_guitar", "drums", "reste", "strings"])
        self.assertLessEqual(d.minimumSizeHint().width(), 1000)
        d.close()


class TestClip(Base):
    def clip(self):
        e = INS.ecouter(INS.separer(self.morceau, lancer=faux_labo))
        an = {"duree": 40.0, "bpm": 120, "mesures": [float(x) for x in range(0, 41, 2)], "chante": False, "instruments": e, "caption_en": "",
              "sections": [{"type": "couplet", "groupe": 0, "debut": 0.0, "fin": 20.0, "energie": 0.5, "voix": 0},
                           {"type": "couplet", "groupe": 0, "debut": 20.0, "fin": 40.0, "energie": 0.5, "voix": 0}]}
        with mock.patch("app.fabrique.dossier_plans", lambda: self.d):
            c = CG.nouveau(self.morceau, an)
            c["plans"] = CG.decouper(c)
            CG.dossier(c)
        return c

    def test_le_groupe_et_les_plans_suivent_le_son(self):
        c = self.clip()
        self.assertEqual({m["role"] for m in c["groupe"]}, {"batterie", "guitare", "cordes"})
        self.assertIn("acoustic guitar", CG.fiche_membre(next(m for m in c["groupe"] if m["role"] == "guitare"), False))
        for p in c["plans"]:
            seul = p["qui"] if len(p["qui"]) == 1 else []
            self.assertNotEqual(seul, ["cordes"] if p["fin"] <= 20 else ["guitare"], p)
            self.assertNotIn("cordes" if p["fin"] <= 20 else "guitare", p["qui"], p)
        self.assertTrue(any("guitare" in p["qui"] for p in c["plans"] if p["fin"] <= 20))
        self.assertTrue(any("cordes" in p["qui"] for p in c["plans"] if p["debut"] >= 20))

    def test_sans_instruments_rien_ne_change(self):
        c = self.clip()
        c["analyse"]["instruments"] = {}
        self.assertEqual(CS.groupe_entendu(c["analyse"]), [])
        p = {"debut": 0, "fin": 8, "qui": ["basse"], "action": "x"}
        self.assertEqual(CS.accorder(c, dict(p)), p)

    def test_seedance_suit_la_chanson(self):
        """La vidéo rendue a 0,4 s de retard sur la chanson : le plan posé est recalé, muet, de la bonne durée."""
        c = self.clip()
        c["moteur"] = "seedance-26-flash-ref"
        rng = np.random.RandomState(3)
        t = np.arange(40 * 44100) / 44100
        x = np.zeros_like(t)
        for a in np.cumsum(rng.uniform(0.15, 0.6, 90)):
            x += (t >= a) * np.exp(-np.clip(t - a, 0, 9) * 18) * np.sin(2 * np.pi * rng.choice([180, 420, 900, 2100]) * (t - a)) * 0.4
        ecrire(self.morceau, x)
        i = next(k for k, p in enumerate(c["plans"]) if p["reprend"] is None)
        pl, vu = c["plans"][i], {}

        def generer(params, ident, consigne, sortie, duree, format_, image, progression, arret, references=None, voix=None):
            vu.update(ident=ident, consigne=consigne, duree=duree, voix=voix)
            moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d={duree}", "-i", voix[0][1], "-af",
                           "adelay=400:all=1", "-t", str(duree), "-pix_fmt", "yuv420p", "-c:a", "aac", sortie])
            return sortie
        with mock.patch.object(GV, "generer", generer), mock.patch("app.fabrique.dossier_plans", lambda: self.d):
            f = CG.fabriquer_plan(c, i, {"clef_fal": "x:y"}, avec_images=False)
        self.assertEqual((vu["ident"], vu["voix"][0][2]), ("seedance-26-flash-ref", "jouer"))
        self.assertAlmostEqual(float(moteur.sonder(vu["voix"][0][1])["duree"]), vu["duree"], delta=0.05)
        self.assertAlmostEqual(pl["recalage"]["ecart"], 0.4, delta=0.03)
        fiche = moteur.sonder(f)
        self.assertAlmostEqual(float(fiche["duree"]), pl["fin"] - pl["debut"], delta=0.1)
        self.assertFalse(fiche.get("audio"))
        self.assertIn("0,4", CS.verdict(pl))

    def test_pas_de_recalage_au_hasard(self):
        rng = np.random.RandomState(1)
        a = ecrire(os.path.join(self.d, "a.wav"), 0.1 * rng.randn(44100 * 6))
        b = ecrire(os.path.join(self.d, "b.wav"), 0.1 * rng.randn(44100 * 6))
        self.assertEqual(CS.decalage(b, a)[0], 0.0)


class TestSeedance(Base):
    def test_demande(self):
        m = GV.modele("seedance-26-flash-ref")
        img = os.path.join(self.d, "f.png")
        from PIL import Image
        Image.new("RGB", (400, 400), (90, 40, 20)).save(img)
        c = GV.corps_seedance26("k", m, "A shot.", 7.2, "9:16", img, [("Avril", [img])],
                                [("the band", self.morceau, "jouer"), ("Avril", self.morceau, "chanter")], envoyer=lambda ch: "u:" + os.path.basename(ch))
        self.assertEqual((c["duration"], c["resolution"], c["aspect_ratio"], c["generate_audio"]), ("8", "720p", "9:16", True))
        self.assertEqual(len(c["image_urls"]), 2)
        p = c["prompt"]
        self.assertIn("@Image1 is the first frame", p)
        self.assertIn("@Audio1 is the exact recording of what Avril sings", p)        # la voix d'abord, la musique ensuite
        self.assertIn("@Audio2 is the finished soundtrack", p)
        self.assertLessEqual(len(p), m["max_prompt"] + 50)

    def test_prix_annonce(self):
        self.assertAlmostEqual(GV.prix(GV.modele("seedance-26-flash-ref"), 8), 1.63, places=2)
        c = {"moteur": "seedance-26-flash-ref", "analyse": {}, "groupe": [], "plans": [
            {"debut": 0, "fin": 7.5, "chant": True, "qui": ["chant"], "reprend": None}]}
        v, l, _i, t = CG.prix_detail(c, {"clef_fal": "x:y"}, False)
        self.assertEqual((v, l, t), (1.63, 0.0, 1.63))
        self.assertEqual(CG.prix_plan(c, 0, {"clef_fal": "x:y"}), 1.63)


if __name__ == "__main__":
    unittest.main()
