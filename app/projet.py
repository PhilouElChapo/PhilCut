"""Le projet PhilCut : medias importes, bande video, bande son, titres, Goodies, recette.

Un projet est un fichier .philcut (JSON lisible) qui ne contient que des EMPLACEMENTS : les rushes restent la ou
ils sont (local, NAS, Drive). Il se synchronise entre postes comme la session de PhilPDF ; les chemins y sont
notes avec l'empreinte du fichier pour le retrouver s'il a bouge.

Temps : tout est en secondes (float). Un clip pose sur la timeline a une position `debut` et joue la portion
[src_debut, src_fin] de son media a la vitesse `vitesse` ; sa duree affichee vaut (src_fin - src_debut) / vitesse.
"""
import copy, json, os, time, uuid

from .config import EXTENSION_PROJET, est_video, est_audio, est_image

VERSION_FORMAT = 2
# 2 (0.9.35) : révision et appareil, emplacements des médias par appareil (liens virtuels), copie légère sur le Drive ;
# tout ce que cette version ne connaît pas est gardé tel quel et réécrit à l'identique.
PARAMS = None              # réglages de l'appli (machine, Drive), donnés par la fenêtre au démarrage
FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def _id():
    return uuid.uuid4().hex[:10]


MAX_PISTES = {"video": 8, "audio": 4}      # 1.4.58 (Philippe, 07/12 : plus de pistes vidéo)


class Projet:
    def __init__(self, nom="Sans titre", format_="16:9"):
        self.chemin = None
        self.d = {"version": VERSION_FORMAT, "nom": nom, "format": format_, "cadence": 30, "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
                  "medias": [], "clips": [], "titres": [], "goodies": [], "recette": None, "notes": "", "chaine": ""}
        self._pile = []           # annuler
        self._refaire = []
        self.modifie = False

    def __deepcopy__(self, memo):
        """Une copie pour un export ou un rendu n'emporte pas la pile d'Annuler (jusqu'à 50 états du projet)."""
        q = Projet.__new__(Projet)
        q.chemin = self.chemin
        q.d = copy.deepcopy(self.d, memo)
        q._pile, q._refaire = [], []
        q.modifie = self.modifie
        return q

    # ---------------------------------------------------------------- acces
    @property
    def nom(self):
        return self.d["nom"]

    @nom.setter
    def nom(self, v):
        self.d["nom"] = v

    @property
    def format(self):
        return self.d["format"]

    @property
    def taille(self):
        return FORMATS.get(self.d["format"], FORMATS["16:9"])

    @property
    def cadence(self):
        return self.d.get("cadence") or 30

    @property
    def medias(self):
        return self.d["medias"]

    @property
    def clips(self):
        return self.d["clips"]

    @property
    def titres(self):
        return self.d["titres"]

    @property
    def goodies(self):
        return self.d["goodies"]

    # ---------------------------------------------------------------- marqueurs (0.9.48)
    @property
    def marqueurs(self):
        """Repères posés sur la règle : {id, t, texte, couleur}, triés par temps."""
        return self.d.setdefault("marqueurs", [])

    def ajouter_marqueur(self, t, texte="", couleur="#5ad1ff"):
        t = round(max(0.0, float(t)), 3)
        for m in self.marqueurs:                       # deux repères au même endroit n'en font qu'un
            if abs(m["t"] - t) < 0.05:
                if texte:
                    m["texte"] = texte
                return m
        m = {"id": _id(), "t": t, "texte": texte or "", "couleur": couleur}
        self.marqueurs.append(m)
        self.marqueurs.sort(key=lambda x: x["t"])
        return m

    def retirer_marqueur(self, ident=None):
        """Retire un marqueur (ou tous, sans identifiant)."""
        self.d["marqueurs"] = [m for m in self.marqueurs if ident is not None and m["id"] != ident]

    def ranger_medias(self, par="date"):
        """Range les médias du projet (date de prise de vue, nom, type, durée) ; l'ordre de la bibliothèque suit."""
        import unicodedata

        def nom(m):
            return unicodedata.normalize("NFD", m.get("nom", "")).encode("ascii", "ignore").decode().lower()

        def date(m):
            d = (m.get("fiche") or {}).get("date") or ""
            if not d:
                try:
                    d = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(m["chemin"])))
                except OSError:
                    d = "9999"
            return d
        ordre = {"video": 0, "image": 1, "audio": 2}
        cle = {"nom": lambda m: nom(m), "type": lambda m: (ordre.get(m.get("genre"), 3), nom(m)),
               "duree": lambda m: (-float((m.get("fiche") or {}).get("duree") or 0), nom(m)),
               "date": lambda m: (date(m), nom(m))}.get(par)
        if cle:
            self.d["medias"] = sorted(self.medias, key=cle)
        return self.medias

    def media(self, ident):
        for m in self.medias:
            if m["id"] == ident:
                return m
        return None

    def clip(self, ident):
        for c in self.clips:
            if c["id"] == ident:
                return c
        return None

    def clips_piste(self, piste):
        return sorted((c for c in self.clips if c["piste"] == piste), key=lambda c: c["debut"])

    # ---------------------------------------------------------------- pistes
    # « video » est la piste de base ; « video2 », « video3 » s'incrustent par-dessus (B-roll, image dans l'image).
    # « audio » = Musique ; « audio2 »… d'autres musiques ou sons ; « voix » = voix off et doublage.
    def pistes_video(self):
        n = max(1, int(self.d.get("nb_video") or 1))
        return ["video"] + [f"video{i}" for i in range(2, n + 1)]

    def pistes_audio(self):
        n = max(1, int(self.d.get("nb_audio") or 1))
        return ["audio"] + [f"audio{i}" for i in range(2, n + 1)]

    def toutes_pistes(self):
        return self.pistes_video() + self.pistes_audio() + ["voix"]

    def incrustations(self):
        """Plans des pistes vidéo au-dessus de la base, dans l'ordre d'empilement (video2 sous video3)."""
        return [c for p in self.pistes_video()[1:] for c in self.clips_piste(p)]

    def piste_muette(self, piste):
        """Son coupé : explicitement (M), ou parce qu'une autre piste est en solo (S)."""
        if piste in (self.d.get("pistes_muettes") or []):
            return True
        solo = self.d.get("pistes_solo") or []
        return bool(solo) and piste not in solo

    def piste_solo(self, piste):
        return piste in (self.d.get("pistes_solo") or [])

    def piste_verrouillee(self, piste):
        return piste in (self.d.get("pistes_verrou") or [])

    def piste_repliee(self, piste):
        return piste in (self.d.get("pistes_repliees") or [])

    def nom_piste(self, piste):
        return (self.d.get("noms_pistes") or {}).get(piste) or ""

    def renommer_piste(self, piste, nom):
        noms = dict(self.d.get("noms_pistes") or {})
        if nom.strip():
            noms[piste] = nom.strip()[:24]
        else:
            noms.pop(piste, None)
        self.d["noms_pistes"] = noms
        self.modifie = True

    def piste_masquee(self, piste):
        return piste in (self.d.get("pistes_masquees") or [])

    def basculer_piste(self, piste, quoi):
        """quoi : muette (son coupé à l'écoute et à l'export), masquee (image non montrée, pistes vidéo 2+), solo (on
        n'entend que les pistes en solo), verrou (plans protégés : ni déplacés, ni rognés, ni supprimés), repliee."""
        cle = {"muette": "pistes_muettes", "masquee": "pistes_masquees", "solo": "pistes_solo", "verrou": "pistes_verrou",
               "repliee": "pistes_repliees"}[quoi]
        l = list(self.d.get(cle) or [])
        if piste in l:
            l.remove(piste)
        else:
            l.append(piste)
        self.d[cle] = l
        self.modifie = True
        return piste in l

    def ajouter_piste(self, genre):
        cle = "nb_video" if genre == "video" else "nb_audio"
        self.d[cle] = min(MAX_PISTES[genre], max(1, int(self.d.get(cle) or 1)) + 1)
        self.modifie = True
        return (self.pistes_video() if genre == "video" else self.pistes_audio())[-1]

    def retirer_piste(self, piste):
        """Retire la dernière piste vidéo ou audio ajoutée, si elle est vide. Renvoie True si fait."""
        for genre, cle in (("video", "nb_video"), ("audio", "nb_audio")):
            pistes = self.pistes_video() if genre == "video" else self.pistes_audio()
            if piste == pistes[-1] and len(pistes) > 1 and not self.clips_piste(piste):
                self.d[cle] = len(pistes) - 1
                self.modifie = True
                return True
        return False

    def duree(self):
        fins = [fin_clip(c) for c in self.clips] + [t.get("fin", 0) for t in self.titres] + [g.get("fin", 0) for g in self.goodies]
        return max(fins) if fins else 0.0

    # ---------------------------------------------------------------- annuler / refaire
    def marquer(self):
        """A appeler AVANT une modification : garde l'etat pour Annuler (50 niveaux)."""
        self._pile.append(copy.deepcopy(self.d))
        del self._pile[:-50]
        self._refaire.clear()
        self.modifie = True

    def annuler(self):
        if not self._pile:
            return False
        self._refaire.append(copy.deepcopy(self.d))
        self.d = self._pile.pop()
        self.modifie = True
        return True

    def refaire(self):
        if not self._refaire:
            return False
        self._pile.append(copy.deepcopy(self.d))
        self.d = self._refaire.pop()
        self.modifie = True
        return True

    def historique(self):
        """(à annuler, à rétablir) : libellés des actions, la plus récente d'abord."""
        etats = self._pile + [self.d]
        annul = [decrire(etats[i], etats[i + 1]) for i in range(len(etats) - 1)][::-1]
        suite = [self.d] + self._refaire[::-1]
        retab = [decrire(suite[i], suite[i + 1]) for i in range(len(suite) - 1)]
        return annul, retab

    # ---------------------------------------------------------------- medias
    def ajouter_media(self, chemin, fiche=None):
        for m in self.medias:
            if os.path.normcase(os.path.abspath(m["chemin"])) == os.path.normcase(os.path.abspath(chemin)):
                return m
        genre = "video" if est_video(chemin) else "audio" if est_audio(chemin) else "image" if est_image(chemin) else "autre"
        m = {"id": _id(), "chemin": chemin, "nom": os.path.basename(chemin), "genre": genre, "fiche": fiche or {},
             "empreinte": _empreinte(chemin), "proxy": "", "etiquettes": []}
        self.medias.append(m)
        return m

    def retirer_media(self, ident):
        self.d["medias"] = [m for m in self.medias if m["id"] != ident]
        self.d["clips"] = [c for c in self.clips if c["media"] != ident]

    # ---------------------------------------------------------------- clips
    def ajouter_clip(self, media_id, piste=None, debut=None, src_debut=0.0, src_fin=None, vitesse=1.0):
        m = self.media(media_id)
        if not m:
            raise KeyError(media_id)
        piste = piste or ("audio" if m["genre"] == "audio" else "video")
        duree_media = float((m.get("fiche") or {}).get("duree") or 0) or (5.0 if m["genre"] == "image" else 0.0)
        if src_fin is None:
            src_fin = duree_media
        if debut is None:
            debut = self.fin_piste(piste)
        c = {"id": _id(), "media": media_id, "piste": piste, "debut": float(debut), "src_debut": float(src_debut),
             "src_fin": float(src_fin), "vitesse": float(vitesse), "volume": 1.0, "muet": False, "effets": [],
             "transition": None, "ajustement": "remplir", "nom": m["nom"]}
        self.clips.append(c)
        return c

    def fin_piste(self, piste):
        cs = self.clips_piste(piste)
        return fin_clip(cs[-1]) if cs else 0.0

    def retirer_clip(self, ident, refermer=True):
        c = self.clip(ident)
        if not c:
            return
        self.d["clips"] = [x for x in self.clips if x["id"] != ident]
        if refermer:
            d = duree_clip(c)
            for x in self.clips:
                if x["piste"] == c["piste"] and x["debut"] > c["debut"]:
                    x["debut"] = max(0.0, x["debut"] - d)

    def couper(self, ident, t):
        """Coupe le clip a l'instant t de la timeline : deux clips, le second commence a t."""
        c = self.clip(ident)
        if not c or not (c["debut"] + 0.01 < t < fin_clip(c) - 0.01):
            return None
        dans_src = c["src_debut"] + (t - c["debut"]) * c["vitesse"]
        droite = copy.deepcopy(c)
        droite["id"] = _id()
        droite["debut"] = t
        droite["src_debut"] = dans_src
        droite["transition"] = None
        c["src_fin"] = dans_src
        decaler_effets(droite, t - c["debut"], duree_clip(droite))
        decaler_effets(c, 0.0, duree_clip(c))
        if c.get("cles"):
            from . import cles as K
            K.decaler(droite, t - c["debut"], duree_clip(droite))
            K.decaler(c, 0.0, duree_clip(c))
        i = self.clips.index(c)
        self.clips.insert(i + 1, droite)
        return droite

    def couper_a(self, t, piste="video"):
        """Coupe le clip de la piste qui contient t."""
        for c in self.clips_piste(piste):
            if c["debut"] < t < fin_clip(c):
                return self.couper(c["id"], t)
        return None

    def partie(self, a, b, garder, sauf=()):
        """Sélection [a, b] de la timeline. garder=True : on ne garde qu'elle (elle passe au début) ;
        garder=False : on la supprime et la suite se recolle. Toutes les pistes, textes et Goodies compris, sauf les
        pistes de « sauf » (la musique qui continue sous un montage par le texte, 0.9.23)."""
        a, b = sorted((max(0.0, a), max(0.0, b)))
        eps = min(0.02, 0.25 / max(1.0, float(getattr(self, "cadence", 30) or 30)))     # 0.9.86 : une seule image se retire
        if b - a < 2 * eps:
            return False
        for piste in self.toutes_pistes():
            if piste in sauf:
                continue
            for t in (a, b):
                for c in list(self.clips_piste(piste)):
                    if c["debut"] + eps < t < fin_clip(c) - eps:
                        self.couper(c["id"], t)
        largeur = b - a

        def dedans(d, f):
            return d >= a - eps and f <= b + eps
        clips = []
        for c in self.clips:
            d, f = c["debut"], fin_clip(c)
            if c["piste"] in sauf:
                clips.append(c)
                continue
            if garder:
                if dedans(d, f):
                    c["debut"] = d - a
                    clips.append(c)
            else:
                if dedans(d, f):
                    continue
                if d >= b - eps:
                    c["debut"] = d - largeur
                clips.append(c)
        self.d["clips"] = clips
        for cle in ("titres", "goodies"):
            out = []
            for e in self.d.get(cle) or []:
                d, f = e["debut"], e["fin"]
                fdec = (lambda t: t - a) if garder else (lambda t: t if t < a else (a if t < b else t - largeur))
                decaler_suivi(e, fdec)
                if e.get("valeurs"):            # instruments : leurs valeurs suivent le montage
                    e["valeurs"] = [(round(fdec(t), 3), v) for t, v in e["valeurs"]]
                if garder:
                    d, f = max(d, a) - a, min(f, b) - a
                else:
                    if d >= a and f <= b:
                        continue
                    d = d if d < a else (a if d < b else d - largeur)
                    f = f if f <= a else (a if f <= b else f - largeur)
                if f - d > 0.05:
                    e["debut"], e["fin"] = d, f
                    out.append(e)
            self.d[cle] = out
        st = []
        for x in self.d.get("sous_titres") or []:
            d, f = x[0], x[1]
            if garder and d >= a and f <= b + 0.02:
                st.append([d - a, f - a] + list(x[2:]))
            elif not garder and (f <= a or d >= b):
                st.append([d - (largeur if d >= b else 0), f - (largeur if d >= b else 0)] + list(x[2:]))
        self.d["sous_titres"] = st
        self.modifie = True
        return True

    def deplacer(self, ident, debut):
        c = self.clip(ident)
        if c:
            c["debut"] = max(0.0, float(debut))
            self.ranger(c["piste"])

    def ranger(self, piste):
        """Interdit les chevauchements sur une piste : les clips se poussent dans l'ordre de leur debut."""
        t = 0.0
        for c in self.clips_piste(piste):
            if c["debut"] < t:
                c["debut"] = t
            t = fin_clip(c)

    def resserrer(self, piste):
        """Supprime les trous : chaque clip colle au precedent."""
        t = 0.0
        for c in self.clips_piste(piste):
            c["debut"] = t
            t = fin_clip(c)

    def rogner(self, ident, src_debut=None, src_fin=None):
        c = self.clip(ident)
        if not c:
            return
        if src_debut is not None:
            c["src_debut"] = max(0.0, min(float(src_debut), c["src_fin"] - 0.04))
        if src_fin is not None:
            c["src_fin"] = max(c["src_debut"] + 0.04, float(src_fin))

    def vitesse(self, ident, v):
        c = self.clip(ident)
        if c:
            c["vitesse"] = max(0.1, min(16.0, float(v)))
            self.ranger(c["piste"])

    def plan_visible(self, t):
        """Le plan qu'on voit vraiment à l'instant t pour la lecture brute : un plan d'une piste du dessus posé plein cadre
        et opaque (effet IA, tampon, clip créé) cache celui de la piste Vidéo 1 ; la piste du dessus l'emporte."""
        for c in reversed(self.incrustations()):
            if self.piste_masquee(c["piste"]) or not (c["debut"] <= t < fin_clip(c)):
                continue
            inc = c.get("incrust") or {}
            if float(inc.get("echelle", 1.0)) >= 0.999 and float(inc.get("opacite", 1.0)) >= 0.999 and \
                    abs(float(inc.get("x", 0.5)) - 0.5) < 0.01 and abs(float(inc.get("y", 0.5)) - 0.5) < 0.01 and not inc.get("masque") \
                    and not inc.get("fond_transparent") and not inc.get("cle") and not c.get("cles") \
                    and not inc.get("rotation") and not inc.get("recadre") and not inc.get("miroir_h") and not inc.get("miroir_v") \
                    and (inc.get("fusion") or "normal") == "normal" and not (inc.get("transparence") or {}).get("mode") \
                    and not (self.media(c["media"]) or {}).get("reglage"):
                return c
        return self.clip_a(t, "video")

    def vide_a(self, t, piste="video"):
        """(début, fin) du vide entre deux plans de cette piste à l'instant t, ou None (0.9.51)."""
        cs = sorted(self.clips_piste(piste), key=lambda c: c["debut"])
        avant = [fin_clip(c) for c in cs if fin_clip(c) <= t + 1e-6]
        apres = [c["debut"] for c in cs if c["debut"] >= t - 1e-6]
        if not apres or any(c["debut"] < t < fin_clip(c) for c in cs):
            return None
        a, b = (max(avant) if avant else 0.0), min(apres)
        return (a, b) if b - a > 0.01 else None

    def refermer_vide(self, t, piste="video"):
        """Recolle les plans : ceux qui suivent le vide (sur cette piste) avancent de sa longueur. Renvoie la durée retirée."""
        v = self.vide_a(t, piste)
        if not v:
            return 0.0
        a, b = v
        for c in self.clips_piste(piste):
            if c["debut"] >= b - 1e-6:
                c["debut"] = round(c["debut"] - (b - a), 4)
        return b - a

    def clip_a(self, t, piste="video"):
        for c in self.clips_piste(piste):
            if c["debut"] <= t < fin_clip(c):
                return c
        return None

    # ---------------------------------------------------------------- titres et goodies
    def ajouter_titre(self, texte, debut, fin, style="simple", **extra):
        t = {"id": _id(), "texte": texte, "debut": float(debut), "fin": float(fin), "style": style, "x": 0.5, "y": 0.85,
             "taille": 1.0, "couleur": "#ffffff", "police": "", "animation": "fondu", "suivi": None}
        t.update(extra)
        self.titres.append(t)
        return t

    def ajouter_goodie(self, genre, debut, fin, **extra):
        g = {"id": _id(), "genre": genre, "debut": float(debut), "fin": float(fin), "x": 0.88, "y": 0.85, "taille": 0.22,
             "style": "cadran", "valeurs": [], "options": {}}
        g.update(extra)
        self.goodies.append(g)
        return g

    def retirer_element(self, ident):
        self.d["titres"] = [t for t in self.titres if t["id"] != ident]
        self.d["goodies"] = [g for g in self.goodies if g["id"] != ident]

    # ---------------------------------------------------------------- fichier
    def enregistrer(self, chemin=None):
        chemin = chemin or self.chemin
        if not chemin:
            raise ValueError("chemin")
        if not chemin.lower().endswith(EXTENSION_PROJET):
            chemin += EXTENSION_PROJET
        self.d["modifie"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.d["version"] = max(VERSION_FORMAT, int(self.d.get("version") or 0))
        self.conflit = self._garder_version_ailleurs(chemin)
        from . import liens
        liens.noter(self.d, PARAMS)
        self._revision_lue = self.d.get("revision", 0)
        base = os.path.dirname(os.path.abspath(chemin))
        d = copy.deepcopy(self.d)
        for m in d["medias"]:                      # chemin relatif en plus, pour un dossier deplace d'un bloc
            if m.get("copie_legere") and m.get("original"):
                m["chemin"] = m["original"]        # la copie légère du Drive ne remplace jamais l'original dans le fichier
            m.pop("copie_legere", None)
            m.pop("original", None)
            try:
                m["relatif"] = os.path.relpath(m["chemin"], base)
            except ValueError:
                m["relatif"] = ""
            m.pop("proxy", None)
        tmp = chemin + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        from .config import remplacer_fichier
        remplacer_fichier(tmp, chemin)            # 1.0.6 : WinError 32 quand Drive ou l'antivirus lit le fichier
        self.chemin = chemin
        self.modifie = False
        return chemin

    def _garder_version_ailleurs(self, chemin):
        """Le fichier a été enregistré par un autre appareil depuis qu'on l'a ouvert : on enregistre quand même (la
        version la plus récente gagne) mais l'autre version est rangée dans les versions du projet, jamais perdue.
        Renvoie {appareil, quand, copie} ou None."""
        if not os.path.exists(chemin):
            return None
        try:
            with open(chemin, encoding="utf-8") as f:
                disque = json.load(f)
        except (OSError, ValueError):
            return None
        from . import liens
        ici = liens.machine(PARAMS)
        if int(disque.get("revision") or 0) <= int(getattr(self, "_revision_lue", self.d.get("revision", 0)) or 0):
            return None
        if (disque.get("appareil") or ici) == ici:
            return None
        try:
            from . import secours
            k = secours.cle(self)
            copie = os.path.join(secours.dossier(), f"{k}_{time.strftime('%Y%m%d_%H%M%S')}_autre.philcut")
            disque["_secours"] = {"origine": chemin, "nom": disque.get("nom", ""), "quand": disque.get("modifie", ""),
                                  "poste": disque.get("appareil", ""), "autre": True}
            with open(copie, "w", encoding="utf-8") as f:
                json.dump(disque, f, ensure_ascii=False)
        except OSError:
            copie = ""
        return {"appareil": disque.get("appareil", "?"), "quand": disque.get("modifie", ""), "copie": copie}

    @classmethod
    def ouvrir(cls, chemin):
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        p = cls()
        # projet d'une version plus récente (autre appareil à jour) : ouvert quand même ; ce qui n'est pas compris
        # reste dans le document et sera réécrit à l'identique
        p.plus_recent = int(d.get("version") or 0) > VERSION_FORMAT
        p.d.update(d)
        p._revision_lue = d.get("revision", 0)
        p.chemin = chemin
        base = os.path.dirname(os.path.abspath(chemin))
        for m in p.medias:                         # retrouver les rushes qui ont bouge
            m.setdefault("proxy", "")
            if not os.path.exists(m["chemin"]):
                for cand in (os.path.join(base, m.get("relatif") or ""), os.path.join(base, m["nom"])):
                    if cand and os.path.isfile(cand) and (not m.get("empreinte") or _empreinte(cand) == m["empreinte"]):
                        m["chemin"] = cand
                        break
        return p

    def manquants(self):
        return [m for m in self.medias if not os.path.exists(m["chemin"])]

    def retrouver_medias(self, chercher_disque=False, arret=lambda: False):
        """Liens virtuels : rattache les médias absents (voir liens.retrouver)."""
        from . import liens
        return liens.retrouver(self, PARAMS, chercher_disque, arret)


# ------------------------------------------------------------------ fonctions sur les clips
def duree_clip(c):
    return max(0.0, (c["src_fin"] - c["src_debut"]) / (c.get("vitesse") or 1.0))


def partiel(e):
    """(de, a) en secondes depuis le début du plan si l'effet ne couvre qu'une partie du plan, sinon None."""
    if e.get("de") is None and e.get("a") is None:
        return None
    return float(e.get("de") or 0.0), float(e.get("a") if e.get("a") is not None else 1e9)


def decaler_effets(c, delta, duree):
    """Le début du plan a avancé de `delta` secondes (coupe, extrait) et il dure `duree` : les effets posés sur une
    partie suivent ; un effet dont la partie sort du plan disparaît ; un effet qui couvre tout redevient « tout le plan »."""
    out = []
    for e in c.get("effets") or []:
        pa = partiel(e)
        if pa is None:
            out.append(e)
            continue
        de, a = max(0.0, pa[0] - delta), min(duree, pa[1] - delta)
        if a - de < 0.05:
            continue
        if de <= 0.02 and a >= duree - 0.02:
            e.pop("de", None)
            e.pop("a", None)
        else:
            e["de"], e["a"] = round(de, 3), round(a, 3)
        out.append(e)
    c["effets"] = out


def decouper_effets_partiels(projet):
    """Copie du projet où chaque plan portant un effet sur une partie est coupé aux bornes de ces parties : chaque
    morceau ne porte que les effets qui le couvrent (rendu identique pour tous les genres d'effets)."""
    if not any(partiel(e) for c in projet.clips for e in c.get("effets") or []):
        return projet
    p = copy.deepcopy(projet)
    for c in list(p.clips):
        bornes = sorted({b for e in c.get("effets") or [] if partiel(e) for b in partiel(e) if 0.04 < b < duree_clip(c) - 0.04})
        effets = copy.deepcopy(c.get("effets") or [])
        morceaux = [c]
        debut0 = c["debut"]
        for b in reversed(bornes):
            d = p.couper(morceaux[0]["id"], debut0 + b)
            if d:
                morceaux.insert(1, d)
        for m in morceaux:
            a0, a1 = m["debut"] - debut0, m["debut"] - debut0 + duree_clip(m)
            garde = []
            for e in effets:
                pa = partiel(e)
                if pa is None or (pa[0] <= a0 + 0.02 and pa[1] >= a1 - 0.02):
                    e2 = dict(e)
                    e2.pop("de", None)
                    e2.pop("a", None)
                    garde.append(e2)
            m["effets"] = garde
    return p


def decaler_suivi(x, f):
    """Les instants d'une trajectoire (texte, Goodie ou zone qui suit) passent par f : le montage a bougé dessous."""
    pos = (x.get("suivi") or {}).get("positions") if isinstance(x.get("suivi"), dict) else None
    if pos:
        x["suivi"]["positions"] = [(round(f(p[0]), 3),) + tuple(p[1:]) for p in pos]


def fin_clip(c):
    return c["debut"] + duree_clip(c)


def _empreinte(chemin):
    """Taille + debut + fin du fichier : reconnait un rush renomme sans le lire en entier."""
    import hashlib
    try:
        t = os.path.getsize(chemin)
        h = hashlib.sha1(str(t).encode())
        with open(chemin, "rb") as f:
            h.update(f.read(65536))
            if t > 131072:
                f.seek(-65536, 2)
                h.update(f.read(65536))
        return h.hexdigest()[:24]
    except OSError:
        return ""


def _nom(x):
    if x.get("genre") == "zone":
        from .langue import _
        return _("zone ({t})", t=x.get("traitement", "flou"))
    return x.get("nom") or x.get("texte", "")[:30] or x.get("genre") or "?"


def decrire(avant, apres):
    """Ce qui a changé entre deux états du projet, en quelques mots (liste d'Annuler / Rétablir)."""
    from .langue import _
    for cle, quoi in (("clips", _("plan")), ("titres", _("texte")), ("goodies", _("Goodie"))):
        a = {x["id"]: x for x in avant.get(cle) or []}
        b = {x["id"]: x for x in apres.get(cle) or []}
        ajoutes = [b[i] for i in b if i not in a]
        retires = [a[i] for i in a if i not in b]
        if cle == "clips" and len(ajoutes) == 1 and not retires and any(
                a[i].get("media") == ajoutes[0].get("media") and abs(a[i].get("src_fin", 0) - b[i].get("src_fin", 0)) > 1e-3 for i in a if i in b):
            return _("Coupe de « {n} »", n=_nom(ajoutes[0]))
        if ajoutes and not retires:
            return _("Ajout ({q}) « {n} »", q=quoi, n=_nom(ajoutes[0])) if len(ajoutes) == 1 else _("Ajout de {k} éléments", k=len(ajoutes))
        if retires and not ajoutes:
            return _("Suppression de « {n} »", n=_nom(retires[0])) if len(retires) == 1 else _("Suppression de {k} éléments", k=len(retires))
        if ajoutes or retires:
            return _("Montage refait ({k} éléments)", k=len(ajoutes) + len(retires))
        for i in a:
            if a[i] != b[i]:
                diff = {k for k in set(a[i]) | set(b[i]) if a[i].get(k) != b[i].get(k)}
                n = _nom(b[i])
                for cles, lib in ((("effets", "transition"), _("Effets de « {n} »")), (("effets_audio",), _("Retouche de la voix de « {n} »")),
                                  (("vitesse",), _("Vitesse de « {n} »")), (("volume", "muet"), _("Son de « {n} »")),
                                  (("ajustement", "cadrage", "suivi"), _("Cadrage de « {n} »")), (("src_debut", "src_fin"), _("Longueur de « {n} »")),
                                  (("debut", "fin", "piste"), _("Déplacement de « {n} »")), (("texte", "animation", "couleur", "taille", "police", "effet_texte"), _("Texte « {n} »"))):
                    if diff & set(cles):
                        return lib.format(n=n) if "{n}" in lib else lib
                return _("Réglage de « {n} »", n=n)
    if (avant.get("sous_titres") or []) != (apres.get("sous_titres") or []):
        return _("Sous-titres")
    am = {m["id"] for m in avant.get("medias") or []}
    nouveaux = [m for m in apres.get("medias") or [] if m["id"] not in am]
    if nouveaux:
        return _("Import de « {n} »", n=nouveaux[0].get("nom", ""))
    if len(apres.get("medias") or []) < len(avant.get("medias") or []):
        return _("Retrait d'un média")
    return _("Modification du projet")
