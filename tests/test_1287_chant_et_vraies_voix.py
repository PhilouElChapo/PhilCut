"""1.4.213 (essais de Philippe, 26/12 au soir) : paroles chantées dans une musique réorchestrée, variantes d'une vraie voix, phrase dite en
entier, vidéo ajoutée à une fiche, retour du modèle de Modal. Aucun moteur ni service n'est appelé."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import (atelier_son as S, bibliotheque_creations as B, calcul_modal as CM, creatif as C, labo_local as LL, moteur, musique_ia as MI,
                 separation as SEP, voix_clone as VC, voix_entrainement as VE, voix_familles as VF)


def son(f, hz=220.0, s=6.0, fort=0.3, blanc=0.0):
    t = np.arange(int(s * 44100)) / 44100
    y = fort * np.sin(2 * np.pi * hz * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t)) if fort else np.zeros(len(t))
    y = np.concatenate([np.zeros(int(blanc * 44100)), y]).astype(np.float32)
    S.ecrire_wav(np.stack([y, y], axis=1), f, 44100)
    return f


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut_chant_")
        self.params = {"dossier_bibliotheque": tempfile.mkdtemp(prefix="philcut_chant_")}

    def f(self, nom):
        return os.path.join(self.d, nom)

    def fiche_voix(self, **k):
        return B.garder(self.params, "voix", "Marie", "", {"voix_seule": son(self.f("v.wav"), 220, 8, blanc=6)},
                        {"accord": True, "reel": True, "vraie": True, **k})


class Paroles(Base):
    def _creer(self, chants, **source):
        """chants : pour chaque fabrication, entend-on le chant ?"""
        src = son(self.f("origine.wav"))
        MI.declarer(src, a_moi=True)
        vus, reste = [], list(chants)
        with mock.patch.object(C, "musique", lambda *a, **k: (vus.append(k["options"]["source"]), a[1])[1]), \
                mock.patch.object(SEP, "manquant", lambda p=None: None), \
                mock.patch.object(SEP, "separer", lambda *a, **k: {"voix": "v", "musique": "sans_chanteur"}), \
                mock.patch.object(MI, "ecouter_chant", lambda *a: ("", not reste.pop(0))):
            f = dict(MI.fiche_vide(), instrumental=False, paroles="[verse]\nune ligne", duree=10, voix_decrite={"en": "female vocals"},
                     source=dict({"chemin": src, "force": 1.0}, **source))
            _r, c = MI.creer(f, self.f("s.mp3"), {})
        return vus, c["sans_chant"], src

    def test_paroles_le_chant_guide(self):
        """1.4.214 : essai réel du 26/12 : le chanteur retiré, les paroles se perdent."""
        vus, muet, src = self._creer([True])
        self.assertEqual((vus, muet), ([src], False))
        f = dict(MI.fiche_vide(), instrumental=False, paroles="la la", voix_decrite={"en": "female vocals"}, source={"chemin": src})
        self.assertFalse(MI.chant_retire(f))
        self.assertTrue(MI.chant_retire(dict(f, instrumental=True)))

    def test_retirer_demande_reste_respecte(self):
        vus, muet, _s = self._creer([False], chant="retirer")
        self.assertEqual((vus, muet), (["sans_chanteur"], True))

    def test_vraie_voix_garde_la_melodie_chantee(self):
        vus, _m, src = self._creer([True], rechante=True)
        self.assertEqual(vus, [src])

    def test_entendre_un_chant(self):
        m = son(self.f("m.wav"), 110, 20, 0.4)
        self.assertFalse(LL.sans_chant(son(self.f("a.wav"), 300, 6, 0.2, blanc=14), m))       # une longue introduction, puis la voix
        self.assertTrue(LL.sans_chant(son(self.f("b.wav"), 300, 20, 0.002), m))
        self.assertTrue(LL.sans_chant(son(self.f("c.wav"), 300, 20, 0), m))

    def test_rien_a_convertir_est_dit(self):
        v, m = son(self.f("v0.wav"), 300, 6, 0), son(self.f("m0.wav"), 110, 6, 0.4)
        with self.assertRaises(RuntimeError) as e:
            LL.chanter_avec_ma_voix(m, v, self.f("s.wav"), separer=lambda *a, **k: {"voix": v, "musique": m})
        self.assertIn("aucun chant", str(e.exception))


class VraieVoix(Base):
    def test_variante_part_de_l_enregistrement(self):
        e = self.fiche_voix()
        e = VF.ajouter_variante(self.params, e, "Grave", VF.appliquer(VF.reglages_de(e), {"hauteur": -22}))
        normale, grave = VF.timbre_regle(self.params, e), VF.timbre_regle(self.params, e, VF.variantes(e)[0])
        self.assertNotEqual(normale, grave)
        h = lambda f: np.abs(np.fft.rfft(S.lire_tableau(f, 44100)[:44100 * 4, 0])).argmax() / 4
        self.assertAlmostEqual(h(normale), 220, delta=4)
        self.assertLess(h(grave), 205)                                          # plus grave, et c'est bien le même son
        self.assertGreater(np.abs(S.lire_tableau(normale, 44100)[:22050]).max(), 0.02)      # pas de blanc au début
        self.assertTrue(MI.droits(grave).get("voix_accord"))
        self.assertEqual(VF.timbre_regle(self.params, e), normale)              # déjà fait : repris
        m = self.f("modele_entraine.pth")
        open(m, "wb").write(b"x")
        e = B.garder(self.params, "voix", "Marie", "", {VE.FICHIER_MODELE: m}, None, e["id"])
        self.assertEqual(VE.modele_de_reference(self.params, grave), VE.modele(e))

    def test_sans_accord_rien(self):
        self.assertEqual(VF.son_reel(self.fiche_voix(accord=False)), "")

    def test_mes_voix_joue_la_vraie(self):
        from app.dialogues_mes_voix import DialogueMesVoix
        e = self.fiche_voix(role="narration")
        e = VF.ajouter_variante(self.params, e, "Douce", VF.appliquer(VF.reglages_de(e), {"chaleur": 20}), extrait=son(self.f("ia.wav"), 500))
        d = DialogueMesVoix(None, self.params)
        joue = []
        d._jouer = joue.append
        d.arbre.setCurrentItem(d.arbre.topLevelItem(0).child(1))
        self.assertFalse(d.curseurs["vibrato"].isEnabled())
        self.assertTrue(d.curseurs["hauteur"].isEnabled())
        t = d._ecouter()
        self.assertTrue(t.wait(60000))
        for _i in range(20):
            app.processEvents()
        self.assertTrue(joue and os.path.basename(joue[0]).startswith("variante_" + e["id"]))
        d.utiliser()
        self.assertTrue(d.choisi["reelle"])
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        f = DialogueFabriqueMusique(None, self.params)
        f.poser_voix(d.choisi)
        self.assertEqual(f.ma_voix.currentData(), e["id"])                       # le chant sera refait avec son enregistrement
        f.close()


class Fiche(Base):
    def test_video_visible_et_phrase_entiere(self):
        v = self.f("ami.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=4", "-i", son(self.f("p.wav"), 150, 4), "-shortest", v])
        e = B.garder(self.params, "voix", "Paul", "", {"son_1": v}, {"accord": True, "vraie": True})
        self.assertEqual([r for r, _c, _i in VE.vrais_sons(e)], ["son_1"])
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        from app.fenetre import Fenetre
        fen = Fenetre()
        fen.bienvenue = lambda *a, **k: None
        ed = fen.nouveau_projet("16:9")
        ed.params.update(self.params)
        d = DialogueBibliothequeCreations(ed)
        d.remplir(e["id"])
        d.resize(1000, 680)
        d.show()
        app.processEvents()
        d.grab().save("/tmp/philcut_fiche.png") if os.environ.get("VOIR") else None
        self.assertEqual(d.phrase_voix.text(), d.PHRASE_ESSAI)
        self.assertGreaterEqual(d.phrase_voix.height(), d.phrase_voix.fontMetrics().lineSpacing() * d.phrase_voix.document().lineCount())
        self.assertFalse(d.phrase_voix.horizontalScrollBar().maximum())
        d._test_chanter = lambda c: c
        from app import fiche_voix
        c = fiche_voix.faire_chanter(d, v)
        self.assertTrue(c.accord.isChecked() and c.reference)
        self.assertTrue(c.boite_fins.isHidden())
        c.show()
        app.processEvents()
        c.grab().save("/tmp/philcut_chanter.png") if os.environ.get("VOIR") else None
        c.close()
        d.hide()

    def test_phrase_coupee_redite(self):
        dits = []

        def parole(s, ids, emp, ex, maxi, prog, arret, infos):
            infos["fini"] = True
            dits.append(ids)
            return np.zeros((1, 20 if len(ids) > 60 else len(ids)), dtype=np.int64)          # une longue phrase s'arrête à « Bonjour »
        with mock.patch.object(VC, "jetons_texte", lambda t, x, lg: x), mock.patch.object(VC, "parole", parole), \
                mock.patch.object(VC, "decoder", lambda s, j, emp: np.ones(j.shape[1] * 960, dtype=np.float32)):
            y = VC._morceau({"tokenizer": None}, "Bonjour, c'est ma voix dans PhilCut. Voici comment je sonne quand vous m'utilisez.", "fr", None,
                            0.5, lambda f: None, lambda: False)
        self.assertEqual(dits[1:], ["Bonjour, c'est ma voix dans PhilCut.", "Voici comment je sonne quand vous m'utilisez."])
        self.assertGreater(len(y) / VC.TAUX, 3)


class Modal(Base):
    def test_retour_relance_puis_gardé(self):
        class Vol:
            essais = 0

            def read_file(self, _p):
                Vol.essais += 1
                yield b"a" * 10
                if Vol.essais == 1:
                    time.sleep(3)                                    # plus rien ne vient
                yield b"b" * 10
        f, dits = self.f("m.pth"), []
        CM._recevoir(Vol(), "voix/x.pth", f, 20, lambda x, t="": dits.append(t), silence=0.5)
        self.assertEqual(open(f, "rb").read(), b"a" * 10 + b"b" * 10)
        self.assertEqual(Vol.essais, 2)
        with self.assertRaises(ValueError) as e:                     # incomplet : jamais pris pour bon, et rien à repayer
            CM._recevoir(Vol(), "voix/x.pth", self.f("n.pth"), 99, lambda x, t="": None, essais=2)
        self.assertIn("sans refaire ni repayer", str(e.exception))
        self.assertFalse(os.path.exists(self.f("n.pth")))


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
