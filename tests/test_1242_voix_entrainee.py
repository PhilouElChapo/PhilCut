"""1.4.146 (Philippe, 15/12 11h47-12h41) : entraîner une voix de la bibliothèque (extraits démêlés : voix isolée, chant et
parole triés ; Modal) et s'en servir partout ; narration lue d'après les sous-titres (traduite si on veut) ; voix gardée
dans le doublage."""
import os, shutil, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_son as S, bibliotheque_creations as B, labo_local as LL, voix as V, voix_entrainement as VE

T = 44100


def chant(d, nom, duree=4.0, f0=220.0):
    """Des notes tenues (0,5 s chacune), avec un peu de vibrato."""
    t = np.arange(int(T * duree)) / T
    notes = f0 * 2 ** (np.floor(t / 0.5) % 4 * 2 / 12)
    ph = 2 * np.pi * np.cumsum(notes * (1 + 0.004 * np.sin(2 * np.pi * 5 * t))) / T
    y = 0.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph))
    return S.ecrire_wav(np.stack([y, y], 1), os.path.join(d, nom), T)


def parole(d, nom, duree=4.0):
    """Des syllabes courtes (0,12 s) à la hauteur qui glisse, séparées de petits blancs."""
    t = np.arange(int(T * duree)) / T
    syl = (t % 0.2) < 0.12
    f = 140 + 60 * np.sin(2 * np.pi * 1.7 * t) + 40 * np.sin(2 * np.pi * 6.3 * t)
    ph = 2 * np.pi * np.cumsum(f) / T
    y = 0.5 * (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)) * syl
    return S.ecrire_wav(np.stack([y, y], 1), os.path.join(d, nom), T)


class Briques(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1242-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_decoupe(self):
        y = np.zeros(T * 30)
        y[T * 1:T * 4] = 0.3
        y[T * 6:T * 29] = 0.3                                      # 23 s d'affilée : recoupé à 12 s
        y[T * 5:int(T * 5.5)] = 0.3                                # 0,5 s : trop court
        m = VE.morceaux(y.astype(np.float32))
        self.assertEqual(len(m), 3)
        self.assertTrue(all(VE.MINI_S <= b - a <= VE.MAXI_S for a, b in m))

    def test_chant_ou_parole(self):
        self.assertEqual(VE.genre(chant(self.d, "c.wav")), "chant")
        self.assertEqual(VE.genre(parole(self.d, "p.wav")), "parole")

    def test_preparer_et_entrainer(self):
        params = {}
        musique = chant(self.d, "avec_musique.wav", 12.0)
        e = B.garder(params, "voix", "Essai voix 1242", "", {"son1": musique, "voix_seule": parole(self.d, "v.wav", 12.0)},
                     {"accord": True, "role": "narration"})
        self.addCleanup(lambda: B.retirer(params, e))
        vu = []

        def faux_separer(source, dossier, params=None, progression=None, arret=None):
            vu.append(os.path.basename(source))
            return {"voix": source, "musique": source, "bruits": source}
        prep = VE.preparer(e, params, os.path.join(self.d, "prep"), separer=faux_separer)
        self.assertEqual(len(vu), 1)                               # la voix déjà isolée n'est pas re-séparée
        self.assertGreater(prep["chant"], 8)
        self.assertGreater(prep["parole"], 5)
        self.assertIn("morceaux de voix", VE.resume(prep))
        self.assertGreater(VE.prix(prep), 0)
        envoye = {}

        def faux_modal(params, extraits, sortie, pas, progression=None):
            envoye.update(n=len(extraits), pas=pas)
            with open(sortie, "wb") as f:
                f.write(b"modele")
            return sortie, 1.0
        x = VE.entrainer(e, params, prep, executer=faux_modal)
        self.assertEqual(envoye["n"], len(prep["extraits"]))
        self.assertTrue(VE.modele(x))
        self.assertIn("voix entraînée", B.resume(x))
        self.assertEqual(x["donnees"]["accord"], True)
        self.assertEqual(VE.modele_de_reference(params, x["fichiers"]["voix_seule"]), VE.modele(x))
        self.assertEqual([r for r, _c, _i in VE.extraits(x)], ["son1", "voix_seule"])      # le modèle n'est pas un extrait
        with self.assertRaises(ValueError):
            VE.entrainer(e, params, dict(prep, parole=3.0, chant=2.0), executer=faux_modal)

    def test_role_remplace_dans_le_moteur(self):
        os.environ["PHILCUT_LABO_MODELES"] = "dit=/base.pth;dit_config=/c.yml"
        try:
            cmd = LL._commande("voixchant", ["--source", "a"], {"dit": "/voix.pth"})
        finally:
            del os.environ["PHILCUT_LABO_MODELES"]
        mods = [cmd[i + 1] for i, x in enumerate(cmd) if x == "--modele"]
        self.assertEqual(mods[-1], "dit=/voix.pth")                  # le dernier l'emporte dans le moteur

    def test_sous_titres_lus(self):
        from app.projet import Projet
        p = Projet.nouveau("16:9") if hasattr(Projet, "nouveau") else Projet()
        p.d["sous_titres"] = [[0.5, 2.0, "Bonjour"], [3.0, 4.5, "Au revoir"]]
        dits = []

        def faux_lire(texte, sortie, params, moteur, voix, vitesse=1.0, langue=None, convertir=True):
            dits.append((texte, langue, convertir))
            y = np.zeros(int(24000 * 0.8), np.float32)
            S.ecrire_wav(np.stack([y, y], 1), sortie, 24000)
            return sortie
        anc_l, anc_t, anc_p = V.lire, V.traduire, V.passer_par_voix_entrainee
        conv = []
        V.lire = faux_lire
        V.traduire = lambda textes, l, params, en_ligne=False: [t.upper() for t in textes]
        V.passer_par_voix_entrainee = lambda ch, params, ref, progression=None, arret=None: conv.append(ref) or True
        try:
            sortie = os.path.join(self.d, "lus.wav")
            ch, st = V.lire_sous_titres(p, {}, sortie, "/ref.wav", "ma_voix", "en")
        finally:
            V.lire, V.traduire, V.passer_par_voix_entrainee = anc_l, anc_t, anc_p
        self.assertTrue(os.path.exists(ch))
        self.assertEqual([t for t, _l, _c in dits], ["BONJOUR", "AU REVOIR"])
        self.assertEqual({(l, c) for _t, l, c in dits}, {("en", False)})       # une seule conversion, à la fin
        self.assertEqual(conv, ["/ref.wav"])
        self.assertEqual(st[0][:2], (0.5, 2.0))

    def test_fenetres(self):
        from app.dialogues_voix import DialogueSousTitresLus, DialogueDoublage
        from app import voix_familles as VF, voix_clone as VC
        anc_vp, anc_m = VF.voix_parlees, VC.manquant
        VF.voix_parlees = lambda params: [{"nom": "Narratrice", "chemin": "/n.wav", "entree": "x", "variante": ""}]
        VC.manquant = lambda params: None
        try:
            d = DialogueSousTitresLus(None, {})
            self.assertEqual(d.voix.itemData(0), ("ma_voix", "/n.wav"))
            self.assertTrue(d.b_ok.isEnabled())
            d.accepter()
            self.assertEqual((d.reglages["moteur"], d.reglages["langue"], d.reglages["remplacer"]), ("ma_voix", "fr", False))
            db = DialogueDoublage(None, {})
            self.assertEqual(db.voix.itemData(0), ("ma_voix", "/n.wav"))
        finally:
            VF.voix_parlees, VC.manquant = anc_vp, anc_m


if __name__ == "__main__":
    unittest.main()
