"""BANC D'ESSAI de l'assistant de création (1.4.25, décidé avec Philippe le 01/12 : « nouveautés stop », fiabiliser).

Chaque scénario joue la création de bout en bout, de l'analyse (réponse d'IA simulée, y compris les réponses bâclées d'une IA
locale) jusqu'aux images de départ et images clefs (Gemini simulé : rien n'est payé), puis vérifie les règles qui doivent
TOUJOURS être vraies : format des rushes, lieu repris à chaque plan, une fiche par personne avec sa tenue, aucun plan
inventé, personne ne disparaît, ordre du temps, un visage dessiné une seule fois, contrôle avant paiement sans défaut grave.
Un défaut trouvé par Philippe devient un scénario ici : il ne revient plus."""
import contextlib, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, sequence_ia as Q, controle as C, ia, bibliotheque_creations as B

TAILLES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1024, 1024)}


def _png(chemin, l=1280, h=720):
    from PIL import Image
    Image.new("RGB", (l, h), (120, 120, 120)).save(chemin)
    return chemin


class FauxGemini:
    """Remplace Gemini : rend une image au format demandé et note chaque demande (texte, références, format)."""
    def __init__(self):
        self.appels = []

    def _image(self, texte, refs, format_, legendes=None):
        import io
        from PIL import Image
        l, h = TAILLES.get(format_ or "", (1536, 768))           # une planche (4 vues) sans format imposé
        b = io.BytesIO()
        Image.new("RGB", (l, h), (90, 90, 90)).save(b, "PNG")
        self.appels.append({"texte": texte, "refs": list(refs or []), "format": format_, "legendes": legendes or []})
        return b.getvalue()

    @contextlib.contextmanager
    def actif(self):
        anc = (ia.generer_image, ia.generer_image_refs, Q._anglais)
        ia.generer_image = lambda params, texte, format_=None, **k: self._image(texte, [], format_)
        ia.generer_image_refs = lambda params, texte, refs, format_=None, legendes=None, **k: self._image(
            texte, refs, format_, legendes)
        Q._anglais = lambda t, traduire=True: t
        try:
            yield self
        finally:
            ia.generer_image, ia.generer_image_refs, Q._anglais = anc

    def departs(self):
        return [a for a in self.appels if "first frame" in a["texte"].lower()]

    def clefs(self):
        return [a for a in self.appels if a["texte"].startswith("KEY IMAGE")]


def jouer(analyse, histoire, format_projet="16:9", rush=None, avant=None):
    """La création comme dans l'assistant : analyse → cartes et plans → relecture et « Corriger » → format des rushes →
    fiches → images (départ si le plan ne s'enchaîne pas, image clef si demandée). Rend (seq, faux Gemini)."""
    params = {"clef_gemini": "essai"}
    seq = Q.nouvelle(format_projet)
    seq.update(mode="scenes", histoire=histoire, assistant=True)
    if avant:
        avant(seq)
    lu = A.lire_analyse(analyse)
    for cle in ("personnages", "lieux"):            # les choix faits sur les cartes (bibliothèque, tenue, planche)
        for x in lu.get(cle) or []:
            src = next((y for y in analyse.get(cle) or [] if y.get("nom") == x["nom"]), {})
            for k in ("source", "biblio", "planche", "images", "tenue", "planche_tenue", "photo"):
                if k in src:
                    x[k] = src[k]
    seq = A.appliquer(seq, lu, rush)
    if rush:
        seq["image_rush"] = rush
    A.corriger_plans(seq, A.relire_plans(seq))
    if Q.format_des_rushes(seq) and Q.format_des_rushes(seq) != seq["format"]:
        seq["format"] = Q.format_des_rushes(seq)                  # réponse « Oui » à la question du format
    g = FauxGemini()
    with g.actif():
        for li in seq.get("lieux") or []:
            if not li.get("planche"):
                Q.planche_lieu(seq, li, params)
        for i, pl in enumerate(seq["plans"]):
            if i > 0 and pl.get("enchainer"):
                continue
            Q.preparer_images(seq, i, params, quoi=("depart",) + (("arrivee",) if pl.get("clef") else ()))
    return seq, g


def _defauts(seq):
    return C.texte(C.graves(seq))


class TestSecretaire(unittest.TestCase):
    """01/12 : Directrice de la bibliothèque, autre tenue, lieu de la bibliothèque écrit autrement, ordinateur sans carte,
    plans de coupe non demandés (IA locale)."""

    def setUp(self):
        d = tempfile.mkdtemp()
        self.planche_lieu = _png(os.path.join(d, "planche_bureau.png"), 1536, 768)
        self.planche_dir = _png(os.path.join(d, "planche_directrice.png"), 1536, 768)
        self.analyse = {
            "personnages": [{"nom": "Directrice", "genre": "personne", "sur_image": False, "description": "",
                             "source": "bibliotheque", "biblio": "b1", "planche": self.planche_dir, "images": [self.planche_dir],
                             "tenue": {"id": "t2", "nom": "Tenue Directrice", "description": "jupe en cuir marron",
                                       "en": "brown leather skirt"}}],
            "lieux": [{"nom": "Bureau Phimax", "description": "bureau moderne", "source": "bibliotheque",
                       "planche": self.planche_lieu, "images": [self.planche_lieu]}],
            "plans": [
                {"action": "Directrice entre dans le bureau Phimax et va jusqu'à son bureau.", "personnages": ["Directrice"],
                 "duree": 5, "lieu": "bureau", "visages": ["Directrice"]},
                {"action": "Sa main attrape le dossier du fauteuil.", "personnages": ["Directrice"], "coupe": True, "duree": 4,
                 "lieu": "Bureau Phimax"},
                {"action": "Directrice s'assoit et ouvre son ordinateur portable.", "personnages": ["Directrice",
                                                                                                    "Ordinateur portable"],
                 "duree": 5, "lieu": "", "visages": ["Directrice"]},
                {"action": "Ses mains soulèvent l'écran.", "personnages": ["Directrice", "Ordinateur portable"], "coupe": True,
                 "duree": 4, "lieu": "Bureau Phimax"},
                {"action": "Directrice lève les yeux vers la caméra et sourit.", "personnages": ["Directrice"], "duree": 6,
                 "lieu": "le bureau", "visages": ["Directrice"], "image_clef": True}]}
        self.histoire = ("Directrice Phimax entre dans le bureau Phimax et va jusqu'à son bureau. Elle s'assoit et ouvre son "
                         "ordinateur portable. Puis elle lève les yeux vers la caméra et sourit.")

    def test_bout_en_bout(self):
        seq, g = jouer(self.analyse, self.histoire)
        self.assertEqual(len(seq["plans"]), 3, "plans de coupe non demandés retirés")
        self.assertIn("ordinateur portable", {p["nom"].lower() for p in seq["personnages"]}, "objet des plans sans carte")
        for a in g.departs():
            self.assertIn(self.planche_lieu, a["refs"], "le lieu choisi sert à chaque image de départ")
            self.assertEqual(a["format"], "16:9")
            self.assertIn("EXACTLY ONCE", a["texte"])
        fiche = [a for a in g.appels if "Character model sheet" in a["texte"]]
        self.assertEqual(len(fiche), 1, "autre tenue : la fiche est refaite une fois")
        self.assertIn("brown leather skirt", fiche[0]["texte"])
        self.assertEqual(len(g.clefs()), 1)
        self.assertIn(self.planche_lieu, g.clefs()[0]["refs"], "l'image clef aussi garde le lieu")
        self.assertEqual(_defauts(seq), "")


class TestTarmac(unittest.TestCase):
    """29/11 : rushes en paysage et projet en portrait, l'hôtesse qui disparaît, la poignée de main après la montée dans l'avion,
    trop de visages."""

    def test_bout_en_bout(self):
        d = tempfile.mkdtemp()
        rush = _png(os.path.join(d, "rush.png"), 1920, 1080)
        F, C2, M, H = "Femme brune", "Femme cheveux longs", "Pilote Maxime", "Hôtesse"
        analyse = {"personnages": [{"nom": n, "genre": "personne", "sur_image": False, "description": n} for n in (F, C2, M, H)],
                   "lieux": [{"nom": "Tarmac", "sur_image": True, "description": "tarmac"}],
                   "plans": [
                       {"action": "Maxime et l'hôtesse arrivent devant les deux femmes.", "personnages": [F, C2, M, H],
                        "visages": [M, H, F], "duree": 6, "lieu": "Tarmac"},
                       {"action": "Maxime serre la main des deux femmes.", "personnages": [F, C2, M], "duree": 6,
                        "visages": [M], "lieu": "Tarmac"},
                       {"action": "Les deux femmes montent les marches et entrent dans l'avion.", "personnages": [F, C2, M, H],
                        "duree": 7, "visages": [H], "lieu": "Tarmac", "image_clef": True},
                       {"action": "Par-dessus l'épaule des deux femmes, Maxime serre la main de la femme brune.",
                        "personnages": [F, C2, M, H], "duree": 5, "visages": [M, H], "lieu": "Tarmac"}]}
        seq, g = jouer(analyse, "Sur le tarmac, le pilote accueille les deux femmes qui montent dans le Falcon.", "9:16", rush)
        self.assertEqual(seq["format"], "16:9", "le format suit les rushes")
        self.assertIn(H, seq["plans"][1]["personnages"], "l'hôtesse ne disparaît pas")
        self.assertIn("Par-dessus", seq["plans"][2]["action"], "la poignée de main passe avant la montée")
        self.assertTrue(all(len(pl.get("visages") or []) <= 2 for pl in seq["plans"]))
        self.assertTrue(all(a["format"] == "16:9" for a in g.departs() + g.clefs()))
        self.assertEqual(_defauts(seq), "")


class TestDeuxLieux(unittest.TestCase):
    def test_plan_sans_lieu_signale(self):
        analyse = {"personnages": [{"nom": "Léa", "genre": "personne", "sur_image": False, "description": "femme"}],
                   "lieux": [{"nom": "Cuisine", "description": "cuisine"}, {"nom": "Jardin", "description": "jardin"}],
                   "plans": [{"action": "Léa cuisine.", "personnages": ["Léa"], "duree": 5, "lieu": "la cuisine"},
                             {"action": "Léa sort.", "personnages": ["Léa"], "duree": 5, "lieu": ""}]}
        seq, g = jouer(analyse, "Léa cuisine. Léa sort.")
        self.assertEqual(Q.lieu_du_plan(seq, seq["plans"][0])["nom"], "Cuisine")
        self.assertIn("pas de lieu reconnu", _defauts(seq), "deux lieux et aucun nommé : le contrôle le dit avant de payer")


class TestVehiculeEtPiece(unittest.TestCase):
    def test_voiture_et_maison(self):
        analyse = {"personnages": [{"nom": "Paul", "genre": "personne", "sur_image": False, "description": "homme"}],
                   "lieux": [{"nom": "Rue", "description": "rue"}],
                   "plans": [{"action": "Paul entre dans la maison.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul salue.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul monte dans la voiture.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"},
                             {"action": "Paul ferme la porte.", "personnages": ["Paul"], "duree": 5, "lieu": "Rue"}]}
        seq = A.appliquer(Q.nouvelle("16:9"), A.lire_analyse(analyse))
        avants = [r["plan"] for r in A.relire_plans(seq) if r["correction"].get("_avant")]
        self.assertEqual(avants, [3], "monter dans une voiture compte, entrer dans une maison non")


class TestFigurantsEtVisages(unittest.TestCase):
    def test_releves(self):
        analyse = {"personnages": [{"nom": n, "genre": "personne", "sur_image": False, "description": n}
                                   for n in ("Ana", "Bob", "Cléo")],
                   "plans": [{"action": "Ana, Bob et Cléo discutent avec des passagers.", "personnages": ["Ana", "Bob", "Cléo"],
                              "visages": ["Ana", "Bob", "Cléo"], "duree": 6}]}
        seq = A.appliquer(Q.nouvelle("16:9"), A.lire_analyse(analyse))
        textes = " ".join(r["texte"] for r in C.controler(seq))
        self.assertNotIn("personnes sans fiche", textes)          # 1.4.163 : figurants acceptés en arrière-plan
        A.corriger_plans(seq, A.relire_plans(seq))
        self.assertEqual(seq["plans"][0]["action"], "Ana, Bob et Cléo discutent avec des passagers.")
        self.assertEqual(len(seq["plans"][0]["visages"]), 2)


class TestPortrait(unittest.TestCase):
    def test_projet_vertical_sans_rush(self):
        analyse = {"personnages": [{"nom": "Léa", "genre": "personne", "sur_image": False, "description": "femme"}],
                   "lieux": [{"nom": "Plage", "description": "plage"}],
                   "plans": [{"action": "Léa marche sur la plage.", "personnages": ["Léa"], "duree": 5, "lieu": "Plage"}]}
        seq, g = jouer(analyse, "Léa marche sur la plage.", "9:16")
        self.assertEqual(seq["format"], "9:16")
        self.assertTrue(all(a["format"] == "9:16" for a in g.departs()))
        self.assertIn("vertical 9:16", g.departs()[0]["texte"])
        self.assertEqual(_defauts(seq), "")


class TestCoupeDemandee(unittest.TestCase):
    def test_gardee(self):
        analyse = {"personnages": [{"nom": "Tom", "genre": "personne", "sur_image": False, "description": "homme"}],
                   "lieux": [{"nom": "Atelier", "description": "atelier"}],
                   "plans": [{"action": "Tom prend un marteau.", "personnages": ["Tom"], "duree": 5, "lieu": "Atelier"},
                             {"action": "Gros plan sur le marteau qui frappe.", "personnages": ["Tom"], "coupe": True, "duree": 4,
                              "lieu": "Atelier"}]}
        seq, g = jouer(analyse, "Tom prend un marteau. Un gros plan sur le marteau qui frappe.")
        self.assertEqual(len(seq["plans"]), 2)
        self.assertEqual(_defauts(seq), "")


class TestControle(unittest.TestCase):
    def test_image_au_mauvais_format_et_carte_manquante(self):
        d = tempfile.mkdtemp()
        seq = Q.nouvelle("16:9")
        seq["personnages"] = [{"nom": "Léa", "description": "femme"}]
        seq["plans"] = [{"action": "x", "personnages": ["Léa", "Chien"], "duree": 5,
                         "image": _png(os.path.join(d, "p1.png"), 720, 1280)}]
        t = _defauts(seq)
        self.assertIn("Chien", t)
        self.assertIn("format 16:9", t)


class TestLieuChoisiJamaisPerdu(unittest.TestCase):
    """01/12 23h47 (Philippe) : le Bureau Phimax pris dans la bibliothèque n'était plus dans « 2. Qui et quoi » : une
    réponse de l'IA (demande en clair, redécoupage, IA locale) qui le nommait autrement ou l'oubliait le remplaçait par un
    lieu inventé, sans photo. Gemini dessinait alors une autre pièce à chaque image, quoi qu'on écrive."""

    def setUp(self):
        self.seq, self.params, self.planche_lieu, _p = _secretaire_pas_a_pas()

    def _reponse(self, lieux, lieu_plan):
        e = A.etat(self.seq)
        e["lieux"] = lieux
        for pl in e["plans"]:
            pl["lieu"] = lieu_plan
        A.appliquer(self.seq, A.lire_analyse(e))
        return self.seq

    def _phimax(self):
        return next((x for x in self.seq["lieux"] if x["nom"] == "Bureau Phimax"), None)

    def test_l_ia_le_nomme_autrement(self):
        self._reponse([{"nom": "bureau", "description": "un bureau moderne et lumineux"}], "bureau")
        li = self._phimax()
        self.assertIsNotNone(li, "le lieu garde son nom")
        self.assertEqual(li.get("planche"), self.planche_lieu, "et sa photo de la bibliothèque")
        self.assertEqual(len(self.seq["lieux"]), 1, "pas de lieu inventé à côté")
        for pl in self.seq["plans"]:
            self.assertIs(Q.lieu_du_plan(self.seq, pl), li)

    def test_l_ia_l_oublie(self):
        self._reponse([{"nom": "Couloir", "description": "couloir d'entreprise"}], "Couloir")
        self.assertIsNotNone(self._phimax(), "un lieu choisi par l'utilisateur n'est jamais retiré par l'IA")
        self.assertEqual(self._phimax().get("planche"), self.planche_lieu)

    def test_l_utilisateur_peut_le_retirer(self):
        A.appliquer(self.seq, {"personnages": A.etat(self.seq)["personnages"], "plans": A.etat(self.seq)["plans"],
                               "lieux": [], "_cartes": True})
        self.assertEqual(self.seq["lieux"], [], "retirer la carte du lieu reste possible")

    def test_un_doublon_invente_ne_cache_pas_le_lieu_choisi(self):
        """01/12 23h52 : après l'ajout du Bureau Phimax, le lieu n'était « pas repris » : un « bureau » inventé par l'IA, sans
        photo, restait à côté ; le plan (sans lieu, ou au lieu « bureau ») ne savait plus lequel prendre."""
        vrai = self.seq["lieux"][0]
        faux = Q.lieu("bureau", "un bureau moderne")
        faux["source"] = "inventer"
        self.seq["lieux"] = [faux, vrai]
        for nom in ("", "bureau", "le bureau"):
            self.seq["plans"][0]["lieu"] = nom
            self.assertIs(Q.lieu_du_plan(self.seq, self.seq["plans"][0]), vrai, repr(nom))
        g = FauxGemini()
        with g.actif():
            Q.preparer_images(self.seq, 0, self.params, ("depart",), "", force=True)
        self.assertIn(self.planche_lieu, g.departs()[0]["refs"])

    def test_un_lieu_sans_photo_est_signale(self):
        self.seq["lieux"] = [Q.lieu("Bureau", "un bureau")]
        self.seq["lieux"][0]["source"] = "inventer"
        t = C.texte(C.controler(self.seq))
        self.assertIn("n'a pas de photo", t)


# ====================================================================== 1.4.26 : construction pas à pas
class FausseVideo:
    """Remplace le moteur vidéo : rend une vraie petite vidéo (mire animée) et note chaque demande."""
    def __init__(self):
        self.appels = []

    def generer(self, params, ident, consigne, sortie, duree=5, format_="16:9", image=None, progression=None,
                arret=lambda: False, son=False, references=None, image_fin=None, multi=None):
        from app import moteur
        taille = "320x180" if format_ == "16:9" else "180x320"
        moteur.lancer(["-f", "lavfi", "-i", f"testsrc=size={taille}:rate=24:duration=1.5", "-pix_fmt", "yuv420p", sortie])
        self.appels.append({"consigne": consigne, "image": image, "image_fin": image_fin, "references": references or [],
                            "multi": multi, "moteur": ident, "duree": duree})
        return sortie

    @contextlib.contextmanager
    def actif(self):
        from app import generateurs_video as GV
        anc = GV.generer
        GV.generer = self.generer
        try:
            yield self
        finally:
            GV.generer = anc


def _secretaire_pas_a_pas():
    d = tempfile.mkdtemp()
    planche_lieu = _png(os.path.join(d, "planche_bureau.png"), 1536, 768)
    # 01/12 23h25 : dans la bibliothèque, la fiche s'appelle « planche.png » (pas « planche_… ») et la carte a aussi une photo
    os.makedirs(os.path.join(d, "biblio_b1"))
    planche_dir = _png(os.path.join(d, "biblio_b1", "planche.png"), 1536, 768)
    photo_dir = _png(os.path.join(d, "biblio_b1", "photo.png"), 600, 800)
    analyse = {
        "personnages": [{"nom": "Directrice", "genre": "personne", "sur_image": False, "description": "femme élégante",
                         "source": "bibliotheque", "biblio": "b1", "planche": planche_dir, "images": [photo_dir]}],
        "lieux": [{"nom": "Bureau Phimax", "description": "bureau moderne", "source": "bibliotheque",
                   "planche": planche_lieu, "images": [planche_lieu]}],
        "plans": [
            {"action": "Directrice entre dans le bureau et va jusqu'à son bureau.", "personnages": ["Directrice"], "duree": 5,
             "lieu": "Bureau Phimax", "visages": ["Directrice"], "image_clef": True},
            {"action": "Directrice s'assoit et ouvre son ordinateur portable.", "personnages": ["Directrice"], "duree": 4,
             "lieu": "Bureau Phimax", "visages": ["Directrice"], "image_clef": True},
            {"action": "Directrice lève les yeux vers la caméra et sourit.", "personnages": ["Directrice"], "duree": 5,
             "lieu": "Bureau Phimax", "visages": ["Directrice"], "image_clef": True}]}
    params = {"clef_gemini": "essai", "clef_fal": "essai"}
    seq = Q.nouvelle("16:9")
    seq.update(mode="scenes", histoire="La directrice entre, s'assoit, regarde la caméra.", assistant=True)
    lu = A.lire_analyse(analyse)
    for cle in ("personnages", "lieux"):
        for x in lu.get(cle) or []:
            src = next((y for y in analyse.get(cle) or [] if y.get("nom") == x["nom"]), {})
            for k in ("source", "biblio", "planche", "images"):
                if k in src:
                    x[k] = src[k]
    seq = A.appliquer(seq, lu)
    for pl in seq["plans"][1:]:
        pl["enchainer"] = False                    # l'ancienne méthode : chaque scène avec son image de départ inventée
    return seq, params, planche_lieu, planche_dir


class TestPasAPas(unittest.TestCase):
    """01/12 (idée de Philippe) : un plan à la fois ; la dernière image du plan devient la première du suivant."""

    def setUp(self):
        from app import pas_a_pas as P
        self.P = P
        self.seq, self.params, self.planche_lieu, self.planche_dir = _secretaire_pas_a_pas()
        P.activer(self.seq)

    def _fabriquer(self, v, i):
        ok, pourquoi = self.P.peut_fabriquer(self.seq, i)
        self.assertTrue(ok, pourquoi)
        f = Q.fabriquer_plan(self.seq, i, self.params, "kling-o3-ref")
        self.seq["plans"][i]["fichier"] = f
        return f

    def test_une_seule_image_avant_la_video(self):
        self.assertEqual(A.a_preparer(self.seq, self.params)[1:], (1, 0), "un départ (plan 1), aucune image clef")
        g = FauxGemini()
        with g.actif():
            A.preparer(self.seq, self.params)
        self.assertEqual(len(g.departs()), 1, "seul le départ du plan 1 est composé avant la vidéo")
        self.assertEqual(len(g.clefs()), 0, "aucune image de fin inventée")
        self.assertIn(self.planche_lieu, g.departs()[0]["refs"])
        self.assertTrue(all(not pl.get("image") for pl in self.seq["plans"][1:]))
        self.assertEqual(_defauts(self.seq), "")

    def test_le_depart_du_plan_1_montre_l_instant_d_avant(self):
        """01/12 23h23 (Philippe) : le plan 1 dit « entre dans le bureau et va jusqu'à son bureau » et l'image de départ la
        montrait déjà au bureau, ordinateur ouvert. Sans état de départ écrit, l'image doit montrer l'instant d'AVANT
        l'action, et rien de ce que font les plans suivants."""
        self.assertFalse(self.seq["plans"][0].get("etat_depart"), "le cas de l'IA locale : pas d'état de départ")
        g = FauxGemini()
        with g.actif():
            A.preparer(self.seq, self.params)
        t = g.departs()[0]["texte"]
        self.assertIn("BEFORE THE ACTION BEGINS", t)
        self.assertIn("stands at the entrance", t)
        self.assertIn("LATER in the sequence", t, "ce que font les plans suivants n'est pas encore arrivé")
        self.assertIn("ouvre son ordinateur", t)
        # avec un état de départ écrit, c'est lui qui décide
        seq2, params, *_r = _secretaire_pas_a_pas()
        self.P.activer(seq2)
        seq2["plans"][0]["etat_depart"] = "Directrice est à la porte du bureau."
        g2 = FauxGemini()
        with g2.actif():
            A.preparer(seq2, params)
        self.assertIn("à la porte", g2.departs()[0]["texte"])

    def test_corriger_le_depart_garde_le_lieu_et_la_tenue(self):
        """01/12 23h25 (Philippe) : après « Corriger le départ… », le bureau n'était plus le Bureau Phimax et la jupe de la
        fiche était devenue un pantalon. La fiche d'un personnage de la bibliothèque (« planche.png ») n'était pas envoyée ;
        et la correction pouvait redessiner la pièce."""
        g = FauxGemini()
        with g.actif():
            A.preparer(self.seq, self.params)
            Q.preparer_images(self.seq, 0, self.params, ("depart",), "elle est debout près de la porte", force=True)
        for a in g.departs():
            self.assertIn(self.planche_dir, a["refs"], "la fiche (tenue) est envoyée, même rangée dans la bibliothèque")
            self.assertIn(self.planche_lieu, a["refs"], "la planche du lieu est envoyée")
            self.assertIn("the whole image is set in this same room", a["texte"])
            self.assertEqual(len(a["legendes"]), len(a["refs"]), "chaque image de référence est nommée à Gemini")
            self.assertIn("THE PLACE", a["legendes"][a["refs"].index(self.planche_lieu)])
            self.assertIn("OUTFIT", a["legendes"][a["refs"].index(self.planche_dir)])
            self.assertIn("same garments", a["texte"])
            self.assertIn("standing in it: correct scale", a["texte"], "la personne est mise en place dans le lieu, avec échelle et profondeur")
        t = g.departs()[-1]["texte"]
        self.assertIn("positions and poses only", t, "une correction ne change ni le lieu ni la tenue")
        self.assertEqual(self.seq["plans"][0]["depart_envoye"], ["Directrice", "Bureau Phimax"],
                         "on garde ce qui a été envoyé, pour le montrer sous l'image")
        self.assertEqual(_defauts(self.seq), "")
        self.seq["plans"][0]["depart_envoye"] = ["Directrice"]          # une image faite sans le lieu : le contrôle le dit
        self.assertIn("sans la photo du lieu", _defauts(self.seq))
        self.seq["plans"][0]["depart_envoye"] = ["Bureau Phimax"]
        self.assertIn("sans la fiche de « Directrice »", _defauts(self.seq))

    def test_la_fin_d_un_plan_est_le_depart_du_suivant(self):
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            self.assertEqual(P.etape(seq), {"plan": 0, "quoi": "fabriquer"})
            self.assertFalse(P.peut_fabriquer(seq, 1)[0], "le plan 2 ne part pas avant le plan 1")
            f1 = self._fabriquer(v, 0)
            self.assertEqual(P.etape(seq), {"plan": 0, "quoi": "regarder"})
            self.assertFalse(P.peut_fabriquer(seq, 1)[0], "le plan 2 attend que le plan 1 soit gardé")
            cands = P.dernieres_images(f1, Q.dossier(seq), "plan01")
            self.assertEqual(len(cands), P.N_IMAGES)
            self.assertTrue(cands[-1]["derniere"])
            self.assertTrue(all(Q.forme_image(c["image"]) == "16:9" for c in cands))
            self.assertIn("plan 2", P.ce_qu_on_cherche(seq, 0))
            self.assertIn("s'assoit", P.ce_qu_on_cherche(seq, 0), "on dit ce que l'image doit préparer")
            P.garder(seq, 0, cands[1])                       # pas la toute dernière : la vidéo est coupée là
            pl1, pl2 = seq["plans"][0], seq["plans"][1]
            self.assertTrue(pl1["garde"])
            self.assertEqual(pl1["entier"], f1, "la vidéo entière est gardée")
            from app import moteur
            self.assertAlmostEqual(moteur.sonder(pl1["fichier"])["duree"], cands[1]["t"], delta=0.09)
            self.assertTrue(os.path.exists(pl2["image"]))
            self.assertEqual(open(pl2["image"], "rb").read(), open(cands[1]["image"], "rb").read())
            self.assertEqual(P.etape(seq), {"plan": 1, "quoi": "fabriquer"})
            self._fabriquer(v, 1)
            self.assertEqual(v.appels[1]["image"], pl2["image"], "le plan 2 démarre sur l'image choisie")
            self.assertIsNone(v.appels[1]["image_fin"], "aucune fin imposée")
            self.assertTrue(v.appels[1]["references"], "les fiches restent jointes : elles freinent la dérive")
            self.assertIsNone(v.appels[1]["multi"], "un plan par calcul")
            P.garder(seq, 1)                                  # la toute dernière image
            self._fabriquer(v, 2)
            P.garder(seq, 2)
            self.assertEqual(P.etape(seq)["quoi"], "fini")
        self.assertEqual(len(g.departs()), 1, "toujours une seule image composée")
        self.assertEqual(len(v.appels), 3)
        self.assertEqual(_defauts(seq), "")

    def test_le_debut_qui_saute_est_signale_et_coupe(self):
        """01/12 23h59 (Philippe) : la vidéo du plan 1 ne partait pas de l'image de départ ; en coupant le début à 0,3 s
        elle était juste. « Il aurait été mieux de couper en automatique ou de le signaler. » Et la coupe du début, réglée
        sous l'aperçu, doit être dans le plan gardé."""
        from app import moteur
        P, seq = self.P, self.seq
        d = Q.dossier(seq)
        saute = os.path.join(d, "saute.mp4")
        moteur.lancer(["-f", "lavfi", "-i", "color=c=red:size=320x180:rate=24:duration=0.25", "-f", "lavfi", "-i",
                       "testsrc2=size=320x180:rate=24:duration=1.5", "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]",
                       "-map", "[v]", "-pix_fmt", "yuv420p", saute])
        t = P.saut_au_debut(saute)
        self.assertAlmostEqual(t, 0.25, delta=0.08, msg="le saut du début est trouvé")
        lisse = os.path.join(d, "lisse.mp4")
        moteur.lancer(["-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=1.5", "-pix_fmt", "yuv420p", lisse])
        self.assertEqual(P.saut_au_debut(lisse), 0.0, "une vidéo sans saut n'est pas coupée")
        seq["plans"][0]["image"] = _png(os.path.join(d, "depart.png"), 320, 180)
        seq["plans"][0]["fichier"] = saute
        cands = P.dernieres_images(saute, d, "plan01")
        P.garder(seq, 0, cands[-1], debut=0.3)
        pl = seq["plans"][0]
        self.assertEqual(pl["entier"], saute, "la vidéo entière reste")
        self.assertAlmostEqual(moteur.sonder(pl["fichier"])["duree"], 1.75 - 0.3, delta=0.1)
        premiere = moteur.image(pl["fichier"], 0.0, 160)
        from PIL import Image
        import io
        r, v, b = Image.open(io.BytesIO(premiere) if isinstance(premiere, bytes) else premiere).convert("RGB").resize((1, 1)).getpixel((0, 0))
        self.assertFalse(r > 180 and v < 80 and b < 80, "le morceau rouge du début est parti")

    def test_pas_d_image_en_double_au_raccord(self):
        """02/12 00h29 (Philippe : « en lecture, on a l'impression que ça saute » entre les plans) : la dernière image d'un
        plan et la première du suivant sont la même, par construction ; le plan suivant est gardé sans sa première image."""
        from app import moteur
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            self._fabriquer(v, 0)
            P.garder(seq, 0)
            self.assertNotIn("entier", seq["plans"][0], "le plan 1 n'est pas touché")
            f2 = self._fabriquer(v, 1)
            P.garder(seq, 1)
            pl = seq["plans"][1]
            self.assertEqual(pl["entier"], f2, "la vidéo entière reste")
            d0, d1 = moteur.sonder(f2)["duree"], moteur.sonder(pl["fichier"])["duree"]
            self.assertAlmostEqual(d0 - d1, 1 / 24, delta=0.03, msg="une image de moins, pas plus")
            self.assertTrue(os.path.exists(seq["plans"][2]["image"]), "le plan 3 part toujours de la fin du plan 2")

    def test_ajouter_un_plan_apres_le_dernier(self):
        """02/12 00h29 (Philippe : « après ce plan 3, en faire un autre ») : un plan ajouté à la fin part de la dernière image
        du dernier plan gardé, qu'on choisit alors."""
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            for i in range(3):
                self._fabriquer(v, i)
                P.garder(seq, i)
            self.assertEqual(P.etape(seq)["quoi"], "fini")
            e = A.etat(seq)
            e["plans"].append(dict(e["plans"][-1], action="Directrice ferme son ordinateur et se lève."))
            A.appliquer(seq, dict(A.lire_analyse(e), _cartes=True, lieux=[{"nom": x["nom"], "description": x.get("description", ""),
                                                                           "source": x.get("source"), "images": x.get("images"),
                                                                           "planche": x.get("planche")} for x in seq["lieux"]]))
            self.assertEqual(len(seq["plans"]), 4)
            self.assertTrue(all(pl.get("garde") and pl.get("fichier") for pl in seq["plans"][:3]), "les 3 plans faits sont gardés")
            self.assertEqual(P.etape(seq), {"plan": 3, "quoi": "fabriquer"})
            ok, pourquoi = P.peut_fabriquer(seq, 3)
            self.assertFalse(ok)
            self.assertIn("Garder ce plan", pourquoi)
            source = seq["plans"][2].get("entier") or seq["plans"][2]["fichier"]
            P.garder(seq, 2, P.dernieres_images(source, Q.dossier(seq), "plan03")[-2])
            self.assertTrue(P.peut_fabriquer(seq, 3)[0])
            self._fabriquer(v, 3)
            self.assertEqual(v.appels[-1]["image"], seq["plans"][3]["image"])
        self.assertEqual(len(g.departs()), 1)

    def test_refaire_un_plan_au_milieu(self):
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            for i in range(3):
                self._fabriquer(v, i)
                P.garder(seq, i)
            f2, f3 = (seq["plans"][k].get("entier") or seq["plans"][k]["fichier"] for k in (1, 2))    # les vidéos entières
            depart2 = seq["plans"][1]["image"]
            self.assertEqual(P.defaire_apres(seq, 1), [2], "refaire le plan 2 défait le plan 3")
            seq["plans"][1]["prises"] = [f2]
            seq["plans"][1]["fichier"] = ""
            self.assertEqual(P.etape(seq), {"plan": 1, "quoi": "fabriquer"})
            self.assertEqual(seq["plans"][1]["image"], depart2, "le plan 2 repart de la même image")
            self.assertTrue(seq["plans"][0]["garde"], "le plan 1 n'est pas touché")
            self.assertIn(f3, seq["plans"][2]["prises"], "la vidéo du plan 3 n'est pas perdue")
            self.assertFalse(seq["plans"][2].get("image"), "le plan 3 attend la nouvelle fin du plan 2")
            self.assertFalse(P.peut_fabriquer(seq, 2)[0])
            self._fabriquer(v, 1)
            P.garder(seq, 1)
            self.assertTrue(P.peut_fabriquer(seq, 2)[0])

    def test_cadrage_fait_entrer_les_nouveaux_d_apres_leur_fiche(self):
        """05/12 21h18, le tarmac : plan 1 les deux amies seules, plan 2 cadré avec Maxime et l'hôtesse ; les fiches des
        amies prenaient les 4 places de Gemini, Maxime et l'hôtesse étaient inventés d'après le texte."""
        P, seq = self.P, self.seq
        d = os.path.dirname(self.planche_dir)
        for nom in ("Amie", "Maxime", "Hotesse"):
            seq["personnages"].append({"nom": nom, "genre": "personne", "description": nom,
                                       "planche": _png(os.path.join(d, f"planche_{nom}.png"), 1536, 768),
                                       "gros_plans": [_png(os.path.join(d, f"gros_{nom}.png"), 600, 600)]})
        seq["plans"][0]["personnages"] = ["Directrice", "Amie"]
        seq["plans"][1]["personnages"] = ["Directrice", "Amie", "Maxime", "Hotesse"]
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            self._fabriquer(v, 0)
            P.garder(seq, 0)
            P.recadrer(seq, 1, self.params, "plan moyen, les quatre devant l'avion")
            refs = g.appels[-1]["refs"]
        self.assertEqual(refs[0], seq["plans"][0]["fin_choisie"])
        fiches = {p["nom"]: p["planche"] for p in seq["personnages"]}
        self.assertIn(fiches["Maxime"], refs, "Maxime entre : sa fiche part")
        self.assertIn(fiches["Hotesse"], refs, "l'hôtesse entre : sa fiche part")
        self.assertNotIn(fiches["Amie"], refs, "l'amie est déjà sur la base")

    def test_changement_de_cadrage(self):
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            self._fabriquer(v, 0)
            P.garder(seq, 0)
            suite = seq["plans"][1]["image"]
            img = P.recadrer(seq, 1, self.params, "plan rapproché de face")
            a = g.appels[-1]
            self.assertEqual(a["refs"][0], seq["plans"][0]["fin_choisie"], "la base est la dernière image du plan d'avant")
            self.assertIn(self.planche_lieu, a["refs"], "le lieu reste dans les références")
            self.assertIn(self.planche_dir, a["refs"], "la fiche de la personne aussi")
            self.assertLessEqual(len(a["refs"]), 4)
            self.assertIn("ONLY THE CAMERA CHANGES", a["texte"])
            self.assertIn("LAST FRAME", a["legendes"][0])
            self.assertIn("THE PLACE", a["legendes"][a["refs"].index(self.planche_lieu)])
            self.assertIn("plan rapproché de face", a["texte"])
            self.assertEqual(a["format"], "16:9")
            self.assertEqual(seq["plans"][1]["image"], img)
            self.assertNotEqual(img, suite)
            self._fabriquer(v, 1)
            self.assertEqual(v.appels[-1]["image"], img)
            self.assertTrue(os.path.exists(P.meme_image(seq, 1)), "on peut revenir à l'image telle quelle")
            self.assertEqual(seq["plans"][1]["cadrage_depart"], "")

    def test_brouillon_puis_vraie_qualite(self):
        P, seq = self.P, self.seq
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            depart1 = seq["plans"][0]["image"]
            for i in range(3):
                seq["plans"][i]["fichier"] = Q.fabriquer_plan(seq, i, self.params, "omni-360p")
                P.garder(seq, i)
            brouillons = [pl.get("entier") or pl["fichier"] for pl in seq["plans"]]      # la vidéo entière de chaque plan
            P.tout_refaire(seq, "kling-o3-ref")
            self.assertEqual(P.etape(seq), {"plan": 0, "quoi": "fabriquer"})
            self.assertEqual(seq["plans"][0]["image"], depart1, "le départ du plan 1 est gardé")
            self.assertEqual(seq["moteur"], "kling-o3-ref")
            for pl, b in zip(seq["plans"], brouillons):
                self.assertIn(b, pl["prises"], "le brouillon reste dans les prises")
            self.assertFalse(P.peut_fabriquer(seq, 1)[0], "la vraie qualité se refait aussi dans l'ordre")
        self.assertEqual(len(g.departs()), 1)

    def test_retour_a_l_ancienne_methode(self):
        seq2, *_ = _secretaire_pas_a_pas()
        avant = [(pl.get("enchainer"), pl.get("clef"), pl.get("sans_fin")) for pl in seq2["plans"]]
        self.P.activer(seq2)
        self.assertTrue(all(pl["sans_fin"] and not pl["clef"] for pl in seq2["plans"]))
        self.assertTrue(all(pl["enchainer"] for pl in seq2["plans"][1:]))
        self.P.activer(seq2, False)
        self.assertEqual([(pl.get("enchainer"), pl.get("clef"), pl.get("sans_fin")) for pl in seq2["plans"]], avant,
                         "rien n'est perdu en revenant à « tout d'un coup »")


class TestPasAPasDansLAssistant(unittest.TestCase):
    """La fenêtre de l'assistant, de « Préparer les images » à « Poser dans le film », un plan à la fois."""

    def test_fenetre(self):
        import time
        from app.fenetre import Fenetre
        from app import dialogues_assistant_creation as D, pas_a_pas as P
        from app.dialogues_creatif import ApercuCreation

        def attendre(cond, delai=30):
            fin = time.time() + delai
            while time.time() < fin:
                app.processEvents()
                if cond():
                    return True
                time.sleep(0.02)
            return False
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        seq, params, planche_lieu, planche_dir = _secretaire_pas_a_pas()
        g, v = FauxGemini(), FausseVideo()
        anc = ApercuCreation.charger
        ApercuCreation.charger = lambda *a, **k: None
        try:
            with g.actif(), v.actif():
                dl = ed.assistant_creation(None)
                dl.params.update(params, assistant_pas_a_pas=True, assistant_realisateur=False)
                dl._test_oui, dl._test_precision, dl._test_relire, dl._test_sans_fiche = True, "", False, True
                dl.genre = "video"
                dl.seq = seq
                dl._remplir_cartes()
                dl._remplir_plans()
                k = dl.moteur.findData("kling-o3-ref")
                if k < 0:
                    dl.moteur.addItem("Kling O3", "kling-o3-ref")
                    k = dl.moteur.findData("kling-o3-ref")
                dl.moteur.setCurrentIndex(k)
                dl.aller(D.P_PLANS)
                self.assertTrue(dl.c_pas.isChecked(), "pas à pas par défaut")
                # 02/12 00h07 (Philippe : « j'ai remis le lieu qui avait disparu ») : le lieu de chaque plan se perdait à
                # chaque passage par le tableau des plans
                dl._lire()
                dl._remplir_plans()
                dl._lire()
                self.assertEqual([pl.get("lieu") for pl in dl.seq["plans"]], ["Bureau Phimax"] * 3)
                dl.suivant()                                              # « Préparer les images »
                self.assertTrue(attendre(lambda: dl.pages.currentIndex() == D.P_IMAGES and not dl._en_calcul()))
                self.assertTrue(P.actif(dl.seq))
                self.assertEqual(len(g.departs()), 1)
                self.assertEqual(len(g.clefs()), 0)
                self.assertIn("plan 1", dl.b_suiv.text())
                # 01/12 23h52 : « Ce qui ne va pas » montrait des remarques d'anciennes vidéos (plan 1, plan 2) pendant la
                # fabrication du plan 1 : une remarque de l'IA sur un plan sans vidéo n'a plus lieu d'être
                dl.seq["defauts"] = [{"id": "a", "plan": 0, "source": "ia", "texte": "visage différent", "t_seq": 0},
                                     {"id": "b", "plan": 1, "source": "ia", "texte": "visage différent", "t_seq": 5},
                                     {"id": "c", "plan": 2, "source": "vous", "texte": "à moi", "t_seq": 9}]
                dl._remplir_defauts()
                self.assertEqual(dl.l_defauts.count(), 1, "seule la remarque de l'utilisateur reste")
                dl.suivant()                                              # « fabriquer le plan 1 »
                self.assertTrue(attendre(lambda: dl.pages.currentIndex() == D.P_VIDEO and not dl._en_calcul()
                                         and dl.seq["plans"][0].get("fichier")))
                self.assertEqual(len(v.appels), 1, "un seul plan part, pas toute la séquence")
                self.assertTrue(dl.b_garder.isEnabled())
                self.assertFalse(dl.b_fab_pas.isVisibleTo(dl), "le plan 2 attend que le plan 1 soit gardé")
                dl.fabriquer()                                            # rien ne part tant que le plan 1 n'est pas gardé
                self.assertEqual(len(v.appels), 1)
                # 1.4.34 : la feuille de continuité, écrite par l'IA d'après l'image de départ puis corrigée
                anc_d = A.demander
                A.demander = lambda *a, **k: {"lignes": ["chaise de bureau : cuir marron", "ordinateur portable : fermé"]}
                try:
                    dl._test_continuite = ("depart", "• collier : or")          # ce que l'utilisateur avait déjà écrit
                    dl.feuille_continuite()
                    self.assertTrue(attendre(lambda: not dl._en_calcul() and "cuir marron" in Q.continuite(dl.seq)))
                finally:
                    A.demander = anc_d
                self.assertEqual(Q.continuite(dl.seq), "• collier : or\n• chaise de bureau : cuir marron\n• ordinateur portable : fermé",
                                 "ses lignes sont gardées, celles de l'IA s'ajoutent")
                dl._test_continuite = ("garder", "• chaise de bureau : cuir marron")
                dl.feuille_continuite()
                self.assertIn("✓", dl.b_continuite.text())
                # « Images jointes… » : la limite du moteur est tenue ; ce qui est coché fait foi
                dl.l_plans.setCurrentRow(0)
                dl._test_refs = [planche_dir, planche_lieu]
                dl.images_jointes()
                self.assertEqual(dl.seq["plans"][0].get("refs"), [planche_dir, planche_lieu])
                dl._test_refs = None
                dl.images_jointes()
                self.assertNotIn("refs", dl.seq["plans"][0], "revenir à la proposition de PhilCut")
                self.assertFalse(dl.b_entrer.isVisibleTo(dl), "personne ne revient : pas de bouton")
                dl._test_fin = (1, "")                                    # la 2e image proposée, sans changer de cadrage
                dl.garder_plan()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][0].get("garde")))
                self.assertTrue(os.path.exists(dl.seq["plans"][1]["image"]))
                self.assertIn("Fabriquer le plan 2", dl.b_fab_pas.text())
                self.assertIn("$", dl.b_fab_pas.text(), "le prix est sur le bouton")
                self.assertEqual(dl.vg_depart_pas.chemin, dl.seq["plans"][1]["image"], "on voit le départ avant de lancer")
                dl._test_precision = "plan rapproché de face"
                dl.cadrage_depart()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][1].get("cadrage_depart")))
                self.assertIn(planche_lieu, g.appels[-1]["refs"])
                dl._test_precision = ""
                dl.fabriquer()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][1].get("fichier")))
                self.assertEqual(v.appels[-1]["image"], dl.seq["plans"][1]["image"])
                dl._test_texte = "Directrice regarde la caméra et sourit largement."
                dl.l_plans.setCurrentRow(2)
                dl.modifier_texte()
                self.assertIn("largement", dl.seq["plans"][2]["action"])
                # 02/12 : la consigne se lit et se corrige avant de payer ; changer le texte du plan oublie la correction
                dl._test_consigne = "Cinematic shot. She smiles."
                dl.voir_consigne()
                e3 = 2                                                    # le plan choisi dans la liste
                self.assertEqual(dl.seq["plans"][e3].get("consigne"), "Cinematic shot. She smiles.")
                dl._test_texte = "Directrice regarde la caméra et sourit très largement."
                dl.l_plans.setCurrentRow(e3)
                dl.modifier_texte()
                self.assertFalse(dl.seq["plans"][e3].get("consigne"), "la consigne suit le texte du plan")
                dl._test_consigne = ""
                dl.voir_consigne()
                self.assertFalse(dl.seq["plans"][e3].get("consigne"))
                dl._test_fin = (3, "")
                dl.garder_plan()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][1].get("garde")))
                dl.fabriquer()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][2].get("fichier")))
                self.assertIn("largement", v.appels[-1]["consigne"] + str(v.appels[-1]))
                self.assertIn("Continuity sheet", v.appels[-1]["consigne"], "la feuille part avec chaque plan")
                self.assertIn("cuir marron", v.appels[-1]["consigne"])
                dl.garder_plan()                                          # dernier plan : rien à choisir
                self.assertEqual(P.etape(dl.seq)["quoi"], "fini")
                # refaire le plan 2 : le plan 3 est défait, sa vidéo reste dans ses prises
                f3 = dl.seq["plans"][2].get("entier") or dl.seq["plans"][2]["fichier"]
                dl.l_plans.setCurrentRow(1)
                dl.refaire_plan()
                # 1.4.56 : une autre prise ne part plus aussitôt : le plan revient « à fabriquer » (cadrage possible)
                self.assertEqual(P.etape(dl.seq), {"plan": 1, "quoi": "fabriquer"})
                self.assertTrue(dl.b_cadrage.isVisible() or not dl.isVisible())
                dl.fabriquer()
                self.assertTrue(attendre(lambda: not dl._en_calcul() and dl.seq["plans"][1].get("fichier")))
                self.assertIn(f3, dl.seq["plans"][2]["prises"])
                self.assertFalse(dl.seq["plans"][2].get("fichier"))
                self.assertEqual(P.etape(dl.seq), {"plan": 1, "quoi": "regarder"})
                # du brouillon à la vraie qualité
                dl._test_moteur = "kling-o3-ref"
                dl.tout_refaire_moteur()
                self.assertEqual(P.etape(dl.seq), {"plan": 0, "quoi": "fabriquer"})
                self.assertIn("Fabriquer le plan 1", dl.b_fab_pas.text())
                self.assertLessEqual(dl.minimumSizeHint().height(), 768, "la fenêtre tient dans 1024 × 768")
                self.assertLessEqual(dl.minimumSizeHint().width(), 1024)
                dl.close()
        finally:
            ApercuCreation.charger = anc


# ====================================================================== 1.4.34 : rien ne change sans qu'on le demande
class TestGrosPlansEtContinuite(unittest.TestCase):
    """02/12 (Philippe) : malgré la consigne, le visage dérive et la chaise en cuir passe du marron au noir. En plus de la
    consigne il faut des images précises (gros plans) et la liste de ce qui ne doit pas changer."""

    def setUp(self):
        from app import pas_a_pas as P, generateurs_video as GV
        self.P, self.GV = P, GV
        self.seq, self.params, self.planche_lieu, self.planche_dir = _secretaire_pas_a_pas()
        P.activer(self.seq)
        # un gros plan rangé dans la bibliothèque à côté de la fiche, APRES le choix de la carte
        self.portrait = _png(os.path.join(os.path.dirname(self.planche_dir), "gros_plan1.png"), 800, 800)
        with open(os.path.join(os.path.dirname(self.planche_dir), "fiche.json"), "w") as f:
            f.write("{}")
        self.pl = self.seq["plans"][0]

    # ---- lot 1 : le gros plan
    def test_le_gros_plan_part_avant_la_fiche(self):
        self.assertEqual(Q.gros_plans(self.seq["personnages"][0]), [self.portrait], "pris dans la bibliothèque, toujours à jour")
        refs = Q.references_du_plan(self.seq, self.pl, sans_objets=True)
        self.assertEqual(refs[0][0], "Character A")
        self.assertEqual(refs[0][1][:2], [self.portrait, self.planche_dir],
                         "le visage en gros plan d'abord (image « de face » du moteur), la fiche en pied ensuite")
        v = FausseVideo()
        with v.actif():
            self.pl["image"] = _png(os.path.join(Q.dossier(self.seq), "depart.png"), 1280, 720)
            Q.fabriquer_plan(self.seq, 0, self.params, "kling-o3-ref")
        self.assertEqual(v.appels[-1]["references"][0][1][0], self.portrait)

    def test_le_gros_plan_aide_aussi_l_image_de_depart(self):
        g = FauxGemini()
        with g.actif():
            A.preparer(self.seq, self.params)
        a = g.departs()[0]
        for x in (self.planche_dir, self.planche_lieu, self.portrait):
            self.assertIn(x, a["refs"])
        self.assertLessEqual(len(a["refs"]), 4)
        self.assertIn("close-up of Character A", a["legendes"][a["refs"].index(self.portrait)])
        self.assertIn("OUTFIT", a["legendes"][a["refs"].index(self.planche_dir)])
        self.assertEqual(self.seq["plans"][0]["depart_envoye"], ["Directrice", "Bureau Phimax"])

    # ---- lot 2 : la feuille de continuité
    def test_la_feuille_de_continuite_part_avec_chaque_plan(self):
        self.assertNotIn("Continuity sheet", Q.consigne(self.seq, self.pl, self.params))
        self.seq["continuite"] = {"texte": "• chaise de bureau : cuir marron\n• ordinateur portable : fermé, gris\n- collier en or"}
        g = FauxGemini()
        with g.actif():
            for pl in self.seq["plans"]:
                c = Q.consigne(self.seq, pl, self.params)
                self.assertIn("Continuity sheet", c)
                self.assertIn("chaise de bureau : cuir marron; ordinateur portable : fermé, gris; collier en or", c)
                self.assertIn("All of this stays exactly the same", c)
            A.preparer(self.seq, self.params)
        self.assertIn("cuir marron", g.departs()[0]["texte"], "l'image de départ la reçoit aussi")
        self.seq["continuite"] = {"texte": "x" * 5000}
        self.assertLess(len(Q.continuite_en(self.seq)), Q.MAX_CONTINUITE + 400, "elle ne noie pas la consigne")

    def test_l_ia_ecrit_la_feuille_d_apres_l_image(self):
        recus = {}

        def faux(params, consignes, texte, images=None, niveau="claude", **k):
            recus.update(consignes=consignes, images=list(images or []))
            return {"lignes": ["chaise de bureau : cuir marron", "ordinateur portable : fermé", "  ", "collier : or, petit diamant"]}
        anc = A.demander
        A.demander = faux
        try:
            img = _png(os.path.join(Q.dossier(self.seq), "depart.png"), 1280, 720)
            t = A.feuille_de_continuite(self.params, img, self.seq)
        finally:
            A.demander = anc
        self.assertEqual(t, "• chaise de bureau : cuir marron\n• ordinateur portable : fermé\n• collier : or, petit diamant")
        self.assertEqual(recus["images"], [img])
        self.assertIn("Directrice", recus["consignes"], "l'IA sait qui est dans la scène")

    # ---- lot 3 : ce que le moteur reçoit
    def test_les_limites_de_chaque_moteur(self):
        GV = self.GV
        self.assertEqual(Q.limite_references(GV.modele("kling-o3-ref", self.params), True), {"genre": "elements", "max": 3, "par": 4})
        self.assertEqual(Q.limite_references(GV.modele("kling-o3-ref", self.params), False)["max"], 4)
        self.assertEqual(Q.limite_references(GV.modele("kling-4-flash-ref", self.params), True), {"genre": "images", "max": 9})
        self.assertIsNone(Q.limite_references(GV.modele("kling-4-flash", self.params)))

    def test_ce_que_l_utilisateur_coche_fait_foi(self):
        prop = Q.references_proposees(self.seq, self.pl, avec_image=True)
        self.assertEqual([(x["carte"], x["role"], x["propose"]) for x in prop],
                         [("Directrice", "gros_plan", True), ("Directrice", "fiche", True), ("Directrice", "photo", True),
                          ("Bureau Phimax", "lieu", False)])
        self.pl["refs"] = [self.portrait, self.planche_lieu]                       # il décoche la fiche, coche le lieu
        refs = Q.references_du_plan(self.seq, self.pl, sans_objets=True)
        self.assertEqual(refs, [("Character A", [self.portrait]), ("The place", [self.planche_lieu])])
        self.pl["refs"] = []
        self.assertEqual(Q.references_du_plan(self.seq, self.pl, sans_objets=True), [], "tout décoché : rien n'est joint")
        del self.pl["refs"]
        self.assertEqual(len(Q.references_du_plan(self.seq, self.pl, sans_objets=True)[0][1]), 3)
        ok, pourquoi = Q.references_dans_la_limite(self.seq, self.pl, {"genre": "elements", "max": 1, "par": 4},
                                                   [self.portrait, self.planche_lieu])
        self.assertFalse(ok)
        self.assertIn("1", pourquoi)
        self.assertTrue(Q.references_dans_la_limite(self.seq, self.pl, {"genre": "images", "max": 9},
                                                    [self.portrait, self.planche_lieu])[0])

    # ---- lot 4 : le retour d'un personnage
    def test_un_personnage_qui_revient_entre_dans_l_image_de_depart(self):
        P, seq = self.P, self.seq
        d = Q.dossier(seq)
        fiche2 = _png(os.path.join(d, "fiche_pilote.png"), 1536, 768)
        seq["personnages"].append(dict(Q.personnage("Pilote", "homme en uniforme"), genre="personne", planche=fiche2, images=[],
                                       source="inventer"))
        seq["plans"][0]["personnages"] = ["Directrice", "Pilote"]
        seq["plans"][1]["personnages"] = ["Directrice"]                         # le pilote sort
        seq["plans"][2]["personnages"] = ["Directrice", "Pilote"]               # et revient
        for pl in seq["plans"]:
            pl["visibles_fixes"] = True
        self.assertEqual(P.revenants(seq, 0), [])
        self.assertEqual(P.revenants(seq, 1), [])
        self.assertEqual(P.revenants(seq, 2), ["Pilote"])
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(seq, self.params)
            for i in (0, 1):
                seq["plans"][i]["fichier"] = Q.fabriquer_plan(seq, i, self.params, "kling-o3-ref")
                P.garder(seq, i)
            telle_quelle = seq["plans"][2]["image"]
            img = P.faire_entrer(seq, 2, self.params, ["Pilote"], "il entre par la porte, à gauche")
        a = g.appels[-1]
        self.assertEqual(a["refs"][0], seq["plans"][1]["fin_choisie"], "la base est la dernière image du plan d'avant")
        self.assertIn(fiche2, a["refs"], "la fiche de celui qui revient")
        self.assertLessEqual(len(a["refs"]), 4)
        self.assertIn("ADD", a["texte"])
        self.assertIn("Character B", a["texte"])
        self.assertIn("il entre par la porte", a["texte"])
        self.assertIn("LAST FRAME", a["legendes"][0])
        self.assertNotEqual(img, telle_quelle)
        self.assertEqual(seq["plans"][2]["image"], img)
        self.assertEqual(seq["plans"][2]["entres"], ["Pilote"])
        self.assertEqual(P.revenants(seq, 2), [], "une fois entré dans l'image, il n'est plus signalé")
        self.assertFalse(seq["plans"][2].get("image_enchainee"), "ce départ est une image composée : pas de première image en double à retirer")


# ====================================================================== 1.4.37 : « elle dit : … »
class TestElleDit(unittest.TestCase):
    """01/12 (Philippe : « créer une vidéo IA où la personne fait semblant de narrer le texte ») et 02/12 (« reprendre les
    voix de la bibliothèque ») : une phrase, une voix gardée, puis les lèvres calées sur la voix, sans rien perdre."""

    def setUp(self):
        from app import pas_a_pas as P, voix as V, levres as LV, moteur
        self.P, self.V, self.LV, self.moteur = P, V, LV, moteur
        self.seq, self.params, _l, _d = _secretaire_pas_a_pas()
        P.activer(self.seq)
        self.duree_voix = 0.7
        self.dits, self.levres = [], []
        self.anc = (V.lire, V.lire_ma_voix, LV.fabriquer_local, LV.fabriquer, LV.local_manque)

        def wav(texte, sortie, *a, **k):
            moteur.lancer(["-y", "-f", "lavfi", "-i", f"sine=frequency=300:duration={self.duree_voix}", sortie])
            self.dits.append((texte, a, k))
            return sortie

        def lv(params, son, video, sortie, progression=None, arret=lambda: False, commande=None):
            moteur.lancer(["-y", "-i", video, "-i", son, "-c:v", "copy", "-c:a", "aac", "-shortest", sortie])
            self.levres.append(("local", son, video))
            return sortie
        V.lire = lambda texte, sortie, params, *a, **k: wav(texte, sortie, "poste")
        V.lire_ma_voix = lambda texte, sortie, params, ref, **k: wav(texte, sortie, ref)
        LV.fabriquer_local = lv
        LV.local_manque = lambda: ""

    def tearDown(self):
        self.V.lire, self.V.lire_ma_voix, self.LV.fabriquer_local, self.LV.fabriquer, self.LV.local_manque = self.anc

    def _garder_plan1(self):
        g, v = FauxGemini(), FausseVideo()
        with g.actif(), v.actif():
            A.preparer(self.seq, self.params)
            self.seq["plans"][0]["fichier"] = Q.fabriquer_plan(self.seq, 0, self.params, "kling-o3-ref")
            self.P.garder(self.seq, 0)
        return v

    def test_la_phrase_part_dans_la_consigne(self):
        P, seq = self.P, self.seq
        P.noter_parole(seq, 0, "Directrice", "Bienvenue chez Phimax.", {"nom": "Directrice calme", "chemin": "/v.wav"})
        c = Q.consigne(seq, seq["plans"][0], self.params)
        self.assertIn("Character A talks to the camera", c)
        self.assertNotIn("No speech", c, "plus de « no speech » sur le plan qui parle")
        self.assertIn("No speech", Q.consigne(seq, seq["plans"][1], self.params), "les autres plans restent muets (1.4.161)")

    def test_trop_long_pour_le_plan(self):
        P, pl = self.P, self.seq["plans"][0]
        self.assertEqual(P.trop_long(pl, "Bonjour."), "")
        self.assertIn("raccourcissez", P.trop_long(pl, " ".join(["mot"] * 30)))

    def test_faire_parler_avec_une_voix_de_la_bibliotheque(self):
        P, seq = self.P, self.seq
        self._garder_plan1()
        garde = seq["plans"][0]["fichier"]
        P.noter_parole(seq, 0, "Directrice", "Bienvenue.", {"nom": "Directrice calme", "chemin": "/biblio/voix.wav"})
        with self.assertRaises(ValueError, msg="visage de la bibliothèque sans accord : refusé"):
            P.faire_parler(seq, 0, self.params)
        P.noter_parole(seq, 0, "Directrice", "Bienvenue.", {"nom": "Directrice calme", "chemin": "/biblio/voix.wav"}, accord=True)
        lv = P.faire_parler(seq, 0, self.params)
        pl = seq["plans"][0]
        self.assertEqual(self.dits[-1][1], ("/biblio/voix.wav",), "la voix gardée de la bibliothèque dit la phrase")
        self.assertEqual(self.levres[-1][2], garde, "les lèvres se calent sur la vidéo gardée")
        self.assertEqual(pl["fichier"], lv)
        self.assertEqual(pl["video_brute"], garde, "la vidéo sans parole n'est pas perdue")
        self.assertTrue(self.moteur.sonder(lv).get("audio"))
        # posée dans le film, elle garde sa voix ; les autres plans restent muets
        from app.projet import Projet
        projet = Projet()
        Q.monter(projet, seq, 0.0)
        self.assertFalse(projet.clips[0].get("muet"))
        P.retirer_parole(seq, 0)
        self.assertEqual(pl["fichier"], garde)
        self.assertEqual(pl["dit"]["texte"], "Bienvenue.", "le texte reste noté")

    def test_phrase_plus_longue_que_le_plan(self):
        P, seq = self.P, self.seq
        self._garder_plan1()
        self.duree_voix = 3.0
        P.noter_parole(seq, 0, "Directrice", "Bienvenue.", None, accord=True)
        with self.assertRaises(ValueError):
            P.faire_parler(seq, 0, self.params)
        self.assertFalse(self.levres, "rien n'est calculé quand la phrase ne tient pas")

    def test_une_autre_prise_retire_la_parole(self):
        P, seq = self.P, self.seq
        self._garder_plan1()
        P.noter_parole(seq, 0, "Directrice", "Bienvenue.", None, accord=True)
        P.faire_parler(seq, 0, self.params)
        P.ranger(seq["plans"][0])
        self.assertNotIn("levres", seq["plans"][0])
        self.assertEqual(seq["plans"][0]["dit"]["texte"], "Bienvenue.")

    def test_fenetre(self):
        from app import dialogues_assistant_creation as D
        from app.fenetre import Fenetre
        import time
        P, seq = self.P, self.seq
        self._garder_plan1()
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.assistant_creation(None)
        dl.params.update(self.params)
        dl.genre, dl.seq = "video", seq
        d = D.DialogueParole(dl, seq, 0, dl.params)
        self.assertFalse(d.b_parler.isEnabled(), "sans phrase, rien")
        d.texte.setPlainText("Bienvenue.")
        self.assertTrue(d.accord.isVisibleTo(d), "visage de la bibliothèque : on demande l'accord")
        self.assertFalse(d.b_parler.isEnabled())
        d.accord.setChecked(True)
        self.assertTrue(d.b_parler.isEnabled())
        self.assertLessEqual(d.minimumSizeHint().height(), 768)
        d.close()
        dl._remplir_video()
        dl.l_plans.setCurrentRow(0)
        dl._test_parole = ("parler", {"qui": "Directrice", "texte": "Bienvenue.", "voix": None, "accord": True, "ou": "local"})
        dl.faire_parler()
        fin = time.time() + 30
        while time.time() < fin and (dl._en_calcul() or not dl.seq["plans"][0].get("levres")):
            app.processEvents()
            time.sleep(0.02)
        self.assertTrue(dl.seq["plans"][0].get("levres"), dl.etat.text())
        dl._maj_pas()
        self.assertIn("✓", dl.b_parle.text())
        dl._test_parole = ("retirer", {})
        dl.faire_parler()
        self.assertFalse(dl.seq["plans"][0].get("levres"))
        dl.close()


# ====================================================================== 1.4.42 : les défauts relevés, par l'affirmative
class TestDefautsEnContinuite(unittest.TestCase):
    """02/12 23h56 (Philippe) : « le système a mis plein de trucs qui n'allaient pas et ce n'est pas faux ; on n'en a pas tenu
    compte » ; « avec Grok la négation ne marche pas : je disais ne change pas le paysage, il le changeait »."""

    def setUp(self):
        self.seq, self.params, _l, _d = _secretaire_pas_a_pas()
        self.seq["defauts"] = [
            {"id": "d1", "plan": 2, "quoi": "objet", "texte": "Le fauteuil, brun-cuir au début, devient noir."},
            {"id": "d2", "plan": 1, "quoi": "geste", "texte": "Sa main gauche touche le dessus de l'ordinateur."},
            {"id": "d3", "plan": 0, "quoi": "visage", "texte": "le visage change de forme", "fait": True}]

    def test_ouverts(self):
        self.assertEqual([d["id"] for d in A.defauts_ouverts(self.seq)], ["d1", "d2"], "un défaut corrigé n'est plus proposé")

    def test_lignes_sans_negation(self):
        vu = {}
        anc = A.demander

        def faux(params, consigne, texte, images=(), niveau="claude", max_jetons=3000):
            vu["c"] = consigne
            return {"lignes": ["fauteuil de bureau : cuir brun, dossier haut"]}
        A.demander = faux
        try:
            r = A.lignes_depuis_defauts(self.params, [self.seq["defauts"][0]], self.seq)
        finally:
            A.demander = anc
        self.assertEqual(r, "• fauteuil de bureau : cuir brun, dossier haut")
        self.assertIn("devient noir", vu["c"])
        self.assertIn("Interdit : toute négation", vu["c"])

    def test_fenetre_ajoute_a_la_feuille(self):
        from app import dialogues_assistant_creation as D
        from app.fenetre import Fenetre
        import time
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.assistant_creation(None)
        dl.params.update(self.params)
        dl.genre, dl.seq = "video", self.seq
        self.seq["continuite"] = {"texte": "• collier : or"}
        d = D.DialogueContinuite(dl, "x", True, True, "claude", A.defauts_ouverts(self.seq))
        self.assertTrue(d.b_defauts.isEnabled())
        d.close()
        anc = A.lignes_depuis_defauts
        A.lignes_depuis_defauts = lambda params, choisis, seq, niveau="claude": "• fauteuil de bureau : cuir brun"
        try:
            dl._test_continuite = ("defauts", "• collier : or", [self.seq["defauts"][0]])
            dl.feuille_continuite()
            fin = time.time() + 20
            while time.time() < fin and dl._en_calcul():
                app.processEvents()
                time.sleep(0.02)
            app.processEvents()
        finally:
            A.lignes_depuis_defauts = anc
        self.assertEqual(dl.seq["continuite"]["texte"], "• collier : or\n• fauteuil de bureau : cuir brun",
                         "ce qui était écrit reste, la ligne s'ajoute")
        self.assertTrue(dl.seq["defauts"][0].get("en_continuite"))
        self.assertEqual([x["id"] for x in A.defauts_ouverts(dl.seq)], ["d2"])
        dl.close()

    def test_grok_par_l_affirmative(self):
        import re
        from app import generateurs_video as GV
        self.seq["continuite"] = {"texte": "• fauteuil de bureau : cuir brun"}
        c = Q.consigne(self.seq, self.seq["plans"][0], self.params, traduire=False)
        self.assertNotRegex(c, r"(?i)\bnobody\b|\bnever\b", "1.4.161 : la consigne commune est dite en positif aussi")
        corps = GV.corps_xai(GV.modele("grok-15-ref"), c, 5, "16:9", "data:d", None, [("Character A", "data:1", "fiche")])
        self.assertEqual(re.findall(r"(?i)\b(?:no(?! speech)|not|none|nobody|never|without)\b", corps["prompt"]), [],
                         "Grok ne reçoit aucune négation")
        self.assertIn("from the reference images", corps["prompt"])


# ====================================================================== 1.4.43 : gros plan d'une personne hors bibliothèque
class TestGrosPlanHorsBibliotheque(unittest.TestCase):
    """03/12 00h15 (Philippe) : « les deux femmes sont juste deux amies qui acceptent mon IA pour un test : elles n'iront pas
    dans la bibliothèque ; on aura les visages entourés sur les images fabriquées ». Le gros plan du visage se fait donc dans
    « Images jointes… », sur l'image de départ, et reste propre à la création."""

    def test_encadrer_dans_images_jointes(self):
        from app import dialogues_assistant_creation as D, generateurs_video as GV
        seq, params, _l, _d = _secretaire_pas_a_pas()
        g = FauxGemini()
        with g.actif():
            A.preparer(seq, params)
        m = GV.modele("grok-15-ref")
        limite = Q.limite_references(m, True)
        d = D.DialogueReferences(None, seq, 0, m, limite, True)
        avant = d.liste.count()
        nom = Q.visibles(seq, seq["plans"][0])[0]
        d._test_gros = (nom, 0, [0.3, 0.1, 0.6, 0.5])
        d.encadrer_gros_plan()
        p = next(x for x in seq["personnages"] if x["nom"] == nom)
        self.assertEqual(len(p["gros_plans"]), 1)
        gp = p["gros_plans"][0]
        self.assertTrue(os.path.exists(gp))
        self.assertTrue(os.path.basename(gp).startswith("gros_plan_carte"))
        self.assertEqual(d.liste.count(), avant + 1)
        self.assertIn(gp, d._coches(), "le nouveau gros plan est coché")
        self.assertIn(gp, d.choix())
        refs = Q.references_proposees(seq, seq["plans"][0], True)
        self.assertEqual([x["role"] for x in refs if x["carte"] == nom][0], "gros_plan", "le gros plan passe en premier")
        d.close()


# ====================================================================== 1.4.45 : les inventions de la console xAI
class TestGrokDansLAssistant(unittest.TestCase):
    """03/12 23h58 : « si on utilise Grok, la retouche ; si d'autres utilisent autre chose, il faut le bouton : en fonction du
    moteur vidéo on utilise l'un ou l'autre »."""

    def _dl(self, moteur_id):
        from app.fenetre import Fenetre
        seq, params, _l, _d = _secretaire_pas_a_pas()
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.assistant_creation(None)
        dl.params.update(params)
        avant = dl.params.get("clef_xai")
        dl.params["clef_xai"] = "xai-essai"
        self.addCleanup(lambda: dl.params.__setitem__("clef_xai", avant) if avant else dl.params.pop("clef_xai", None))
        seq["moteur"] = moteur_id
        dl.genre, dl.seq = "video", seq
        return dl

    def _attendre(self, dl):
        import time
        fin = time.time() + 30
        while time.time() < fin and dl._en_calcul():
            app.processEvents()
            time.sleep(0.02)
        app.processEvents()

    def test_bouton_selon_le_moteur(self):
        from app import generateurs_video as GV
        for m, attendu in (("grok-15-ref", "Retoucher le plan (Grok)…"), ("kling-o3-ref", "Proposer une correction")):
            dl = self._dl(m)
            dl.seq["defauts"] = [{"id": "d1", "plan": 0, "t": 1, "t_seq": 1, "quoi": "objet", "texte": "le fauteuil devient noir",
                                  "source": "ia"}]
            dl._remplir_video() if hasattr(dl, "_remplir_video") else None
            dl._remplir_defauts() if hasattr(dl, "_remplir_defauts") else None
            self.assertEqual(dl.b_corriger.text(), attendu, m)
            dl.close()

    def test_retoucher_garde_l_original(self):
        from app import generateurs_video as GV, moteur
        dl = self._dl("grok-15-ref")
        pl = dl.seq["plans"][0]
        pl["fichier"] = os.path.join(Q.dossier(dl.seq), "plan01_x.mp4")
        moteur.lancer(["-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=3", "-c:v", "libx264", pl["fichier"]])
        anc = GV.retoucher_xai
        vu = {}

        def faux(params, src, consigne, sortie, progression=None, arret=lambda: False):
            vu["c"] = consigne
            import shutil
            shutil.copy(src, sortie)
            return sortie
        GV.retoucher_xai = faux
        try:
            dl._test_retouche = "Le fauteuil est en cuir brun."
            d = {"id": "d1", "plan": 0, "texte": "le fauteuil devient noir"}
            dl.seq["defauts"] = [d]
            dl.retoucher_plan(d)
            self._attendre(dl)
        finally:
            GV.retoucher_xai = anc
        p = dl.seq["plans"][0]
        self.assertIn("retouche", os.path.basename(p["fichier"]))
        self.assertIn(os.path.join(Q.dossier(dl.seq), "plan01_x.mp4"), p["prises"], "l'original reste : avant / après")
        self.assertEqual(p["retouches"], ["Le fauteuil est en cuir brun."])
        self.assertTrue(dl.seq["defauts"][0]["retouche"])
        dl.close()

    def test_parole_par_grok(self):
        from app import dialogues_assistant_creation as D
        dl = self._dl("grok-15-ref")
        d = D.DialogueParole(dl, dl.seq, 0, dl.params)
        self.assertTrue(d.r_grok.isVisibleTo(d))
        self.assertTrue(d.r_grok_voix.isVisibleTo(d), "1.4.46 : l'essai « votre voix sur les lèvres de Grok »")
        d.r_grok_voix.setChecked(True)
        d.texte.setPlainText("Bonjour.")
        self.assertTrue(d.voix.isEnabled(), "on choisit sa voix")
        self.assertEqual(d.valeurs()["ou"], "grok_voix")
        d.close()
        dl._test_parole = ("parler", {"qui": "Directrice", "texte": "Bienvenue.", "voix": None, "accord": True, "ou": "grok"})
        dl._remplir_video()
        dl.l_plans.setCurrentRow(0)
        dl.faire_parler()
        self.assertTrue(dl.seq["plans"][0]["dit"]["par_grok"])
        self.assertIn("Grok dira la phrase", dl.etat.text())
        dlk = self._dl("kling-o3-ref")
        d = D.DialogueParole(dlk, dlk.seq, 0, dlk.params)
        self.assertFalse(d.r_grok.isVisibleTo(d), "avec Kling, la voix passe par la bibliothèque et LatentSync")
        d.close()
        dl.close()
        dlk.close()


if __name__ == "__main__":
    unittest.main()


class TestControleDansLAssistant(unittest.TestCase):
    def test_bloque_avant_de_payer(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dl = ed.assistant_creation(None)
        dl.seq = Q.nouvelle("16:9")
        dl.seq["plans"] = [{"action": "x", "personnages": ["Inconnu"], "duree": 5}]
        appels = []
        dl._suivant_de_la_file = lambda: appels.append(1)
        dl._test_controle = False                           # « Corriger d'abord »
        dl.fabriquer()
        self.assertEqual(appels, [])
        dl._test_controle = True                            # « Fabriquer quand même »
        dl.seq["relire"] = False
        dl.fabriquer()
        self.assertEqual(appels, [1])
        dl.close()


# ====================================================================== 1.4.47 : le tarmac du 04/12, 21h38
class TestTarmacPlan1MoteurEtReseau(unittest.TestCase):
    """04/12 21h38 : Grok choisi dans la liste, mais le plan 1 est parti chez Kling (moteur gardé par la création de la
    veille), puis une coupure réseau pendant l'attente a planté (« <lambda>() takes 1 positional argument but 2 were given »)."""

    def test_le_moteur_choisi_devient_celui_de_la_creation(self):
        dl = TestGrokDansLAssistant._dl(self, "kling-o3-ref")
        if dl.moteur.findData("grok-15-ref") < 0:
            dl.moteur.addItem("Grok", "grok-15-ref")
        if dl.moteur.findData("kling-o3-ref") < 0:
            dl.moteur.addItem("Kling", "kling-o3-ref")
        dl.aller(dl.pages.currentIndex())
        self.assertEqual(dl.moteur.currentData(), "kling-o3-ref", "la liste montre le moteur de la création reprise")
        dl.moteur.setCurrentIndex(dl.moteur.findData("grok-15-ref"))
        self.assertEqual(dl.seq["moteur"], "grok-15-ref", "le choix de la liste est celui qui fabriquera")
        dl.aller(dl.pages.currentIndex())
        self.assertEqual(dl.moteur.currentData(), "grok-15-ref")
        dl.close()

    def test_coupure_reseau_chez_fal_ne_plante_plus(self):
        from app import generateurs_video as GV
        anc = (GV._http, GV.time.sleep)
        appels = {"n": 0}

        def http(url, cle, corps=None, methode=None, **k):
            if url.endswith("/status"):
                appels["n"] += 1
                if appels["n"] == 1:
                    raise TimeoutError("The read operation timed out")
                return {"status": "COMPLETED"}
            if corps is not None and "/requests/" not in url:
                return {"request_id": "r1"}
            return {"video": {"url": "u"}}
        GV._http, GV.time.sleep = http, (lambda s: None)
        try:
            vus = []
            res = GV.demande_fal("k", "fal-ai/essai", {"prompt": "x"}, lambda f: vus.append(f))
        finally:
            GV._http, GV.time.sleep = anc
        self.assertEqual(res, {"video": {"url": "u"}})
        self.assertTrue(vus)

    def test_progression_souple(self):
        from app import generateurs_video as GV
        vus = []
        av = GV.progression_souple(lambda f: vus.append(f))
        av(0.5, "Réseau lent")
        av(0.6)
        self.assertEqual(vus, [0.5, 0.6])
        self.assertIs(GV.progression_souple(av), av)
        self.assertIsNone(GV.progression_souple(None))

    def test_creation_neuve_garde_le_conseil(self):
        dl = TestGrokDansLAssistant._dl(self, "locale")
        dl.seq.pop("moteur_choisi", None)
        avant = dl.moteur.currentData()
        dl.aller(dl.pages.currentIndex())
        self.assertEqual(dl.moteur.currentData(), avant, "« locale » par défaut d'une création neuve ne remplace pas le conseil")
        dl.close()


class TestDeFaceCeQueJEcris(unittest.TestCase):
    """05/12 22h15, le tarmac : « De face » = les quatre, la consigne n'en gardait que deux, les autres de dos."""

    def test_quatre_visages_ecrits_restent(self):
        from app.fenetre import Fenetre
        from app import dialogues_assistant_creation as D
        seq, params, _l, _d = _secretaire_pas_a_pas()
        for nom in ("Amie", "Maxime", "Hotesse"):
            seq["personnages"].append({"nom": nom, "genre": "personne", "description": nom})
        seq["montage"] = True
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        dl = f.nouveau_projet("16:9").assistant_creation(None)
        dl.genre, dl.seq = "video", seq
        dl._remplir_cartes()
        dl._remplir_plans()
        dl.t_plans.item(0, 1).setText("Directrice, Amie, Maxime, Hotesse")
        dl.t_plans.item(0, 4).setText("Directrice, Amie, Maxime, Hotesse") if dl.t_plans.item(0, 4) else \
            dl.t_plans.setItem(0, 4, D.QTableWidgetItem("Directrice, Amie, Maxime, Hotesse"))
        dl._lire()
        self.assertEqual(len(dl.seq["plans"][0]["visages"]), 4)
        self.assertNotIn("back to the camera", Q.consigne(dl.seq, dl.seq["plans"][0], params, False))
        dl.close()


class TestApresLeTarmac(unittest.TestCase):
    """1.4.51 : ce que Philippe a noté pendant le tarmac des 04 et 05/12."""

    def _dl(self, moteur_id="grok-15-ref"):
        return TestGrokDansLAssistant._dl(self, moteur_id)

    def test_ajouter_sous_le_plan_choisi_et_deplacer(self):
        dl = self._dl()
        dl._remplir_plans()
        avant = [dl.t_plans.item(r, 0).text() for r in range(dl.t_plans.rowCount())]
        dl.t_plans.setCurrentCell(0, 0)
        dl._ajouter_plan()
        self.assertEqual(dl.t_plans.currentRow(), 1, "le nouveau plan se place sous le plan choisi")
        self.assertEqual(dl.t_plans.item(0, 0).text(), avant[0])
        self.assertEqual(dl.t_plans.item(2, 0).text(), avant[1])
        dl.t_plans.item(1, 0).setText("Nouveau plan")
        dl._deplacer_plan(-1)
        self.assertEqual(dl.t_plans.item(0, 0).text(), "Nouveau plan")
        self.assertEqual(dl.t_plans.currentRow(), 0)
        dl._deplacer_plan(1)
        self.assertEqual(dl.t_plans.item(1, 0).text(), "Nouveau plan")
        dl.close()

    def test_trop_de_personnes_pour_kling(self):
        dl = self._dl("kling-o3-ref")
        for nom in ("Amie", "Maxime", "Hotesse"):
            dl.seq["personnages"].append({"nom": nom, "genre": "personne", "description": nom})
        dl.seq["plans"][0]["personnages"] = ["Directrice", "Amie", "Maxime", "Hotesse"]
        dl.seq["plans"][0]["image"] = _png(os.path.join(tempfile.mkdtemp(), "depart.png"), 320, 180)
        dl._test_limite = False
        self.assertFalse(dl._limite_personnes_ok(), "4 personnes, Kling O3 en reçoit 3 avec une image de départ")
        dl.seq["moteur"] = "grok-15-ref"
        self.assertTrue(dl._limite_personnes_ok(), "Grok reçoit des images, pas de limite de personnes")
        dl.close()

    def test_moteur_de_depart(self):
        p = {"clef_xai": "x", "clef_fal": "a:b"}
        self.assertEqual(A.moteur_conseille(p), "grok-15-ref")
        self.assertEqual(A.moteur_de_depart(dict(p, assistant_dernier_moteur="kling-o3-ref")), "kling-o3-ref")
        self.assertEqual(A.moteur_de_depart(dict(p, assistant_moteur="grok-15-lite", assistant_dernier_moteur="kling-o3-ref")),
                         "grok-15-lite", "Préférences d'abord")
        self.assertEqual(A.moteur_conseille({"clef_fal": "a:b"}), "kling-o3-ref")

    def test_cadrage_propose_quand_des_personnes_entrent(self):
        from app import dialogues_assistant_creation as D
        seq, params, _l, _d = _secretaire_pas_a_pas()
        seq["personnages"].append({"nom": "Maxime", "genre": "personne", "description": "pilote"})
        seq["plans"][0]["personnages"] = ["Directrice"]
        seq["plans"][1]["personnages"] = ["Directrice", "Maxime"]
        seq["plans"][1]["camera"] = "Plan moyen, fixe,"
        img = _png(os.path.join(tempfile.mkdtemp(), "c.png"), 320, 180)
        d = D.DialogueFinDePlan(None, seq, 0, [{"image": img, "derniere": True, "nettete": 1.0}], True)
        self.assertIn("Maxime", d.cadrage.text())
        self.assertTrue(d.cadrage.text().startswith("Plan moyen, fixe"))
        d.close()


class TestFicheEtDescription(unittest.TestCase):
    """05/12 23h10 : « avertir quand une description contredit sa fiche » (l'hôtesse brune décrite blonde)."""

    def test_contradiction_signalee_et_corrigee(self):
        dl = TestGrokDansLAssistant._dl(self, "grok-15-ref")
        p = dl.seq["personnages"][0]
        p["description"] = "femme blonde en chignon"
        dl.seq["plans"][0]["personnages"] = [p["nom"]]
        self.assertEqual([x["nom"] for x in A.fiches_a_verifier(dl.seq, 0)], [p["nom"]])
        anc = A.verifier_fiche
        appels = []

        def faux(params, q):
            appels.append(q["nom"])
            return {"contradictions": [{"quoi": "cheveux", "texte": "blonde en chignon", "image": "brune, cheveux détachés"}],
                    "description_corrigee": "femme brune aux cheveux détachés"}
        A.verifier_fiche = faux
        self.addCleanup(lambda: setattr(A, "verifier_fiche", anc))
        dl._cloud = lambda: True
        dl._test_fiches, dl._test_choix_fiches = True, "corriger"
        self.assertTrue(dl._comparer_fiches())
        TestGrokDansLAssistant._attendre(self, dl)
        self.assertEqual(appels, [p["nom"]])
        self.assertEqual(p["description"], "femme brune aux cheveux détachés")
        self.assertEqual(A.fiches_a_verifier(dl.seq, 0), [], "rien à revérifier tant que rien ne change")
        self.assertFalse(dl._comparer_fiches())
        dl.close()
