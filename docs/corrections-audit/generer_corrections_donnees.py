#!/usr/bin/env python3
"""Corrections audit DeliSwipe 17/12/2026 — partie données.
Lit les copies /tmp/data_*.json (état main), écrit les versions corrigées
dans ce dossier. Ne pousse rien. Relançable : repart toujours des sources.
"""
import json, copy, os, collections

SRC = {n: f"/tmp/data_{n}.json" for n in ["ingredients", "substitutions", "prix", "tout-fait"]}
OUT = os.path.dirname(os.path.abspath(__file__))
VOCAB = ["gluten", "crustaces", "oeufs", "poissons", "arachides", "soja", "lait",
         "fruits_a_coque", "celeri", "moutarde", "sesame", "sulfites", "lupin", "mollusques"]
changes = []  # (fichier, element, detail)

def load(n):
    with open(SRC[n], encoding="utf-8") as f:
        return json.load(f)

def dump(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")

# ---------------------------------------------------------------- ingredients
ing = load("ingredients")
I = ing["ingredients"]
orig = copy.deepcopy(I)

# 1) Allergènes certains corrigés / ajoutés (al)
AL_CERTAIN = {
    "germes de soja": ["soja"],            # était al: [] (pousses de soja l'avait déjà)
    "pignons de pin": ["fruits_a_coque"],  # champ al absent
    "levure maltée": ["gluten"],           # malt d'orge ; était al: []
}
# 2) Champ al absent -> al explicite (produits bruts, aucun allergène EU)
AL_ABSENT_VIDE = ["bœuf émincé", "dinde émincée", "haricots rouges", "maïs",
                  "poulet émincé", "salade", "champignons de Paris", "muscade",
                  "blanquette de veau", "lentilles corail", "oignons rouges",
                  "olives noires", "poireaux"]
for k, v in AL_CERTAIN.items():
    old = I[k].get("al", "<absent>")
    I[k]["al"] = v
    changes.append(("ingredients.json", k, f"al {old} -> {v} (certain)"))
for k in AL_ABSENT_VIDE:
    assert "al" not in I[k], k
    I[k]["al"] = []
    changes.append(("ingredients.json", k, "al absent -> al: [] (produit brut, aucun allergène EU certain)"))

# 3) Allergènes possibles selon marque/recette (al_possibles + al_a_verifier).
#    al ne contient que du certain ; al_possibles n'affirme rien, il bloque en fail-closed.
POSSIBLES = {
    # générique inconnu : composition dépend du choix (soja / amande-noisette / avoine)
    "lait végétal": ["soja", "fruits_a_coque", "gluten"],
    # bouillons (cubes/poudres : céleri fréquent, lactose, soja, blé possibles)
    "bouillon de légumes": ["celeri", "gluten", "soja", "lait", "moutarde"],
    "bouillon de volaille": ["celeri", "gluten", "soja", "lait", "oeufs"],
    "bouillon de poulet": ["celeri", "gluten", "soja", "lait", "oeufs"],
    "bouillon de bœuf": ["celeri", "gluten", "soja", "lait"],
    "bouillon de poisson": ["celeri", "gluten", "soja", "lait", "crustaces", "mollusques"],
    # charcuteries / viandes transformées (lactose, protéines de lait/soja, chapelure, épices)
    "chipolatas de porc": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de bœuf": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de dinde": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de poulet": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de sanglier": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de Toulouse": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses fumées de porc": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "saucisses de Strasbourg": ["lait", "gluten", "soja", "celeri", "moutarde", "sulfites"],
    "merguez": ["lait", "gluten", "soja", "moutarde", "celeri", "sulfites"],
    "chorizo": ["lait", "soja", "moutarde", "sulfites", "gluten"],
    "jambon blanc": ["lait", "soja", "gluten", "celeri"],
    "jambon de dinde": ["lait", "soja", "gluten", "celeri"],
    "jambon cru": ["sulfites", "lait"],
    "lardons": ["sulfites", "lait", "soja"],
    "bacon": ["sulfites", "lait", "soja"],
    "poitrine de porc demi-sel": ["sulfites"],
    "boudin noir": ["gluten", "lait", "oeufs", "celeri", "moutarde", "soja"],
    "boudin blanc": ["celeri", "moutarde", "soja", "sulfites"],
    "cuisses de canard confites": ["sulfites"],
    # plats / sauces transformés
    "falafels": ["gluten", "sesame", "celeri", "moutarde", "soja"],
    "ketchup": ["celeri", "moutarde", "sulfites"],
    "houmous": ["sulfites", "moutarde", "gluten", "lait", "oeufs"],
    "sauce tomate cuisinée": ["celeri", "gluten", "lait", "soja", "moutarde"],
    "sauce béarnaise toute prête": ["moutarde", "sulfites", "celeri", "gluten", "soja"],
    "sauce aux champignons toute prête": ["gluten", "celeri", "soja", "oeufs", "moutarde"],
    "béchamel toute prête": ["celeri", "moutarde", "soja", "oeufs"],
    "mayonnaise en pot": ["sulfites", "soja", "gluten"],
    "mayonnaise": ["sulfites"],
    "pesto en pot": ["gluten", "soja", "oeufs", "arachides"],
    "sauce nuoc-mâm": ["soja", "gluten", "crustaces"],
    "sauce poisson": ["soja", "gluten", "crustaces"],
    "pâte de curry rouge": ["crustaces", "poissons", "soja", "arachides", "sesame", "gluten"],
    "kimchi": ["crustaces", "soja", "sesame", "gluten"],
    "concentré de tomate": ["celeri"],
    "coulis de tomate": ["celeri", "gluten", "lait"],
    "légumes surgelés mélangés": ["celeri", "soja", "gluten", "lait"],
    "wontons aux crevettes surgelés": ["oeufs", "soja", "sesame", "poissons", "mollusques", "celeri"],
    "tortellini au fromage": ["soja", "celeri", "moutarde"],
    "gnocchis": ["oeufs", "lait", "soja"],
    # conserves / marinés / vinaigres
    "cornichons": ["sulfites", "moutarde", "celeri"],
    "choucroute crue": ["sulfites", "moutarde", "celeri"],
    "câpres": ["sulfites"],
    "citrons confits": ["sulfites"],
    "olives vertes": ["sulfites"],
    "olives noires": ["sulfites"],
    "cœurs d’artichauts surgelés": ["sulfites"],
    "vinaigre de cidre": ["sulfites"],
    "moutarde": ["sulfites", "gluten", "celeri"],
    "thon en conserve": ["soja", "lait", "oeufs", "gluten", "moutarde", "celeri"],
    "anchois": ["sulfites"],
    "saumon fumé": ["sulfites"],
    # alcools (sulfites en plus du gluten déjà certain pour la bière)
    "bière brune": ["sulfites"],
    # fruits secs / compotes / jus (sulfites possibles)
    "raisins secs": ["sulfites"],
    "abricots secs": ["sulfites"],
    "figues séchées": ["sulfites"],
    "pruneaux": ["sulfites"],
    "pruneaux dénoyautés": ["sulfites"],
    "compote de pommes": ["sulfites"],
    "compote de poires": ["sulfites"],
    "compote de coings": ["sulfites"],
    "compote d’ananas": ["sulfites"],
    "confiture": ["sulfites"],
    "crème de marrons": ["sulfites", "lait"],
    "jus d’orange": ["sulfites"],
    "jus de pomme": ["sulfites"],
    "jus de grenade": ["sulfites"],
    "jus de citron": ["sulfites"],
    "lait de coco": ["sulfites", "lait", "soja"],
    "lait de coco léger": ["sulfites", "lait", "soja"],
    # biscuits / chocolat / confiserie
    "biscuits secs": ["oeufs", "soja", "fruits_a_coque", "arachides", "sesame", "lupin"],
    "biscuits à l’avoine": ["oeufs", "soja", "fruits_a_coque", "arachides", "sesame", "lupin"],
    "biscuits à la cuillère": ["lait", "soja", "fruits_a_coque", "arachides"],
    "spéculoos": ["lait", "oeufs", "soja", "fruits_a_coque", "arachides", "sesame"],
    "chocolat noir à 85 %": ["lait", "fruits_a_coque", "arachides", "gluten", "oeufs", "sesame"],
    "chocolat": ["fruits_a_coque", "arachides", "gluten", "oeufs", "sesame"],
    "chocolat noir": ["fruits_a_coque", "arachides", "gluten", "oeufs", "sesame"],
    "chocolat au lait": ["soja", "fruits_a_coque", "arachides", "gluten", "oeufs"],
    "nougat": ["lait", "soja", "arachides", "gluten", "sesame"],
    "pâte de pistache": ["arachides", "lait", "soja", "gluten", "sesame"],
    "purée de noisettes": ["arachides", "lait", "soja", "gluten", "sesame"],
    "purée de châtaignes": ["sulfites", "lait", "fruits_a_coque"],
    "poudre d’amandes": ["arachides", "lait", "soja", "gluten", "sesame"],
    "poudre de noisettes": ["arachides", "lait", "soja", "gluten", "sesame"],
    "beurre de cacahuète": ["fruits_a_coque", "soja", "lait", "gluten", "sesame"],
    "tahini": ["arachides", "fruits_a_coque", "soja", "gluten"],
    # pâtes à dérouler / pains (beurre = lait fréquent, œuf, soja, sésame, lupin)
    "pâte brisée": ["lait", "oeufs", "soja"],
    "pâte brisée allégée": ["lait", "oeufs", "soja"],
    "pâte feuilletée": ["lait", "oeufs", "soja"],
    "pâte filo": ["lait", "oeufs", "soja"],
    "pâte kadaïf": ["lait", "oeufs", "soja"],
    "pâte à pizza": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pâte à gyoza": ["oeufs", "soja"],
    "feuilles de brick": ["lait", "oeufs", "soja"],
    "piadina": ["lait", "oeufs", "soja"],
    "feuilles de lasagne": ["lait", "soja"],
    "pain": ["lait", "oeufs", "soja", "sesame", "fruits_a_coque", "lupin"],
    "pain de mie": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pain complet": ["lait", "oeufs", "soja", "sesame", "fruits_a_coque", "lupin"],
    "pain de campagne": ["lait", "oeufs", "soja", "sesame", "fruits_a_coque", "lupin"],
    "petits pains": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "baguettes": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pains pita": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pains naan": ["lait", "oeufs", "soja", "sesame"],
    "pains bao": ["lait", "oeufs", "soja", "sesame"],
    "pains burger complets": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pains hot-dog complets": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "pains ciabatta complets": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "muffins anglais": ["oeufs", "soja", "sesame", "lupin"],
    "tortillas": ["lait", "soja"],
    "chapelure": ["lait", "oeufs", "soja", "sesame", "lupin"],
    "nouilles ramen": ["oeufs", "soja", "sesame"],
    "nouilles de blé": ["oeufs", "soja"],
    "nouilles aux œufs": ["lait", "soja", "sesame"],
    # céréales / farines alternatives (contacts croisés mouture, malt d'orge)
    "pétales de maïs nature": ["gluten", "lait", "soja", "fruits_a_coque", "arachides"],
    "galettes de riz": ["soja", "sesame", "lait", "gluten"],
    "gâteaux de riz coréens": ["soja", "sesame", "gluten", "poissons"],
    "quinoa soufflé": ["gluten", "lait", "soja", "fruits_a_coque", "arachides", "sesame"],
    "farine de sarrasin": ["gluten", "lupin", "soja", "sesame"],
    "farine de riz": ["gluten", "lupin", "soja", "sesame"],
    "farine de pois chiches": ["gluten", "lupin", "soja", "sesame"],
    "farine de maïs précuite": ["gluten", "lupin", "soja", "sesame"],
    "fécule de maïs": ["gluten", "soja"],
    "flocons de sarrasin": ["gluten", "lupin", "soja", "sesame", "lait", "fruits_a_coque"],
    "farine d’avoine": ["lait", "soja", "lupin", "sesame", "fruits_a_coque", "arachides"],
    "avoine": ["lait", "soja", "lupin", "sesame", "fruits_a_coque", "arachides"],
    "flocons d’avoine": ["lait", "soja", "lupin", "sesame", "fruits_a_coque", "arachides"],
    "levure chimique": ["gluten"],
    "levure de boulanger": ["gluten", "soja"],
    "sucre vanillé": ["lait", "gluten"],
    "gélatine": ["poissons"],
    # laits végétaux précis : autres allergènes possibles selon marque
    "lait d’amande": ["soja", "lait", "gluten", "arachides"],
    "lait d’avoine": ["lait", "soja", "fruits_a_coque", "arachides"],
    # mélanges d'épices / algues
    "curry": ["moutarde", "celeri", "sesame", "arachides", "gluten"],
    "garam masala": ["moutarde", "sesame", "arachides", "gluten"],
    "épices tandoori": ["moutarde", "celeri", "sesame", "arachides", "gluten", "lait"],
    "cinq épices": ["moutarde", "celeri", "gluten"],
    "quatre-épices": ["moutarde", "celeri", "gluten"],
    "zaatar": ["gluten", "fruits_a_coque", "arachides"],
    "algues wakamé séchées": ["crustaces", "mollusques", "poissons", "soja", "sesame"],
    "feuilles de nori": ["crustaces", "mollusques", "poissons", "soja", "sesame"],
}
for k, poss in POSSIBLES.items():
    assert k in I, k
    poss = [p for p in poss if p not in I[k]["al"]]
    I[k]["al_possibles"] = poss
    I[k]["al_a_verifier"] = True
    changes.append(("ingredients.json", k, f"+ al_possibles {poss} + al_a_verifier:true (al certain inchangé : {I[k]['al']})"))

# générique inconnu distinct
I["lait végétal"]["al_inconnu"] = True
changes.append(("ingredients.json", "lait végétal", "+ al_inconnu:true (composition générique inconnue : soja / fruits à coque / avoine-gluten selon le produit choisi)"))

# 4) Nutrition manquante : valeurs approchées reprises de l'équivalent déjà au catalogue
NUTRI = {
    "haricots rouges": ("haricots rouges en boîte",
                        "Valeurs approchées Ciqual 2020, reprises de « haricots rouges en boîte » (achat en boîte égouttée, correction audit 17/12/2026), à vérifier"),
    "maïs": ("maïs doux",
             "Valeurs approchées Ciqual 2020, reprises de « maïs doux » (correction audit 17/12/2026), à vérifier"),
    "salade": ("laitue",
               "Valeurs approchées Ciqual 2020, reprises de « laitue » (correction audit 17/12/2026), à vérifier"),
}
for k, (ref, src) in NUTRI.items():
    assert "n" not in I[k]
    I[k]["n"] = list(orig[ref]["n"])
    I[k]["src"] = src
    changes.append(("ingredients.json", k, f"n absent -> {I[k]['n']} (approché, = {ref}) + src"))

# 5) Métadonnées schéma (additif, aucun champ existant modifié hors ci-dessus)
ing["allergenes"] = {
    "vocabulaire": VOCAB,
    "regle_fail_closed": ("Un ingrédient est exclu d'un profil allergie strict si l'allergène est dans al "
                          "OU dans al_possibles, ou si al_inconnu vaut true. al: [] seul ne prouve l'absence "
                          "que sans al_possibles/al_inconnu. L'étiquette du produit acheté prime toujours."),
    "champs": {
        "al": "allergènes certains (toujours présent, liste éventuellement vide)",
        "al_possibles": "allergènes plausibles selon marque/recette, non affirmés ; à traiter comme présents en filtrage strict",
        "al_a_verifier": "true si al_possibles est présent : vérifier l'étiquette avant de proposer à un profil concerné",
        "al_inconnu": "true si la composition générique est inconnue (ex. lait végétal) : exclu de tout profil allergie strict tant que le produit précis n'est pas choisi",
    },
    "avertissement": "DeliSwipe fait attention mais n'est pas infaillible : vérifie toujours les étiquettes.",
}
ing["correction_audit_2026_12_17"] = {
    "base": "état main copié le 17/12/2026 (/tmp/data_ingredients.json)",
    "changements": "voir notes.md (partie données) ; version à incrémenter à l'intégration par Claude",
}
dump("ingredients.json", ing)

# ------------------------------------------------------------- substitutions
sub = load("substitutions")
# Allergènes déduits du seul titre : certain uniquement si l'ingrédient est nommé,
# sinon possibles. La vraie source reste la recette : refiltrer obligatoire.
SUB_AL = {
    "Steak de bœuf à la poêle": ([], []),
    "Steak de bœuf sans matière grasse": ([], []),
    "Frites maison": ([], ["gluten"]),
    "Potatoes maison au four": ([], ["gluten"]),
    "Potatoes maison au air fryer": ([], ["gluten"]),
    "Frites au four": ([], ["gluten"]),
    "Frites au air fryer": ([], ["gluten"]),
    "Purée maison": ([], ["lait"]),
    "Salade verte vinaigrette": ([], ["moutarde", "sulfites"]),
    "Salade verte vinaigrette légère": ([], ["moutarde", "sulfites"]),
    "Sauce au poivre": ([], ["lait", "gluten", "sulfites"]),
    "Sauce au poivre allégée": ([], ["lait", "gluten", "sulfites"]),
    "Burgers maison au bœuf": ([], ["gluten", "oeufs", "lait", "soja", "sesame", "moutarde"]),
    "Burgers maison au porc": ([], ["gluten", "oeufs", "lait", "soja", "sesame", "moutarde"]),
    "Burgers maison au poulet": ([], ["gluten", "oeufs", "lait", "soja", "sesame", "moutarde"]),
    "Burgers maison à la dinde": ([], ["gluten", "oeufs", "lait", "soja", "sesame", "moutarde"]),
    "Burger classique au cheddar": (["lait"], ["gluten", "oeufs", "soja", "sesame", "moutarde"]),
    "Carbonnade flamande": ([], ["gluten", "moutarde", "sulfites", "celeri"]),
    "Vol-au-vent maison": ([], ["gluten", "lait", "oeufs", "celeri"]),
    "Vol-au-vent maison, garniture seule": ([], ["lait", "oeufs", "celeri"]),
    "Poulet rôti et compote": ([], ["sulfites"]),
    "Poulet à la cocotte et compote": ([], ["sulfites", "celeri"]),
    "Boulets sauce liégeoise maison": ([], ["gluten", "oeufs", "lait", "sulfites", "celeri", "moutarde"]),
    "Moules marinières": (["mollusques"], ["celeri", "sulfites", "lait", "gluten"]),
    "Nuggets de poulet maison au four": ([], ["gluten", "oeufs", "lait", "soja"]),
    "Nuggets de poulet maison au air fryer": ([], ["gluten", "oeufs", "lait", "soja"]),
    "Nuggets de poulet maison à la poêle": ([], ["gluten", "oeufs", "lait", "soja"]),
}
n_opt = 0
for gname, g in sub["groupes"].items():
    for opt in g["options"]:
        al, poss = SUB_AL[opt["titre"]]
        opt["al"] = al
        opt["al_possibles"] = poss
        opt["al_a_verifier"] = True
        opt["al_inconnu"] = True
        opt["refiltrer"] = True
        n_opt += 1
        changes.append(("substitutions.json", f"{gname} / {opt['titre']}",
                        f"+ al {al}, al_possibles {poss}, al_a_verifier/al_inconnu/refiltrer:true"))
sub["garde_fous"] = {
    "regle": ("Avant de proposer une option à un profil allergie/santé, refiltrer la recette réelle "
              "(ingrédients -> ingredients.json al + al_possibles, seuils santé du profil). "
              "al/al_possibles ci-dessous ne sont déduits que du titre : ils ne remplacent pas ce refiltrage. "
              "al_inconnu:true = composition non vérifiée ici, donc fail-closed tant que refiltrer n'a pas été fait."),
    "champs_par_option": ["al", "al_possibles", "al_a_verifier", "al_inconnu", "refiltrer"],
}
sub["correction_audit_2026_12_17"] = {"options": n_opt, "changements": "voir notes.md ; version à incrémenter à l'intégration"}
dump("substitutions.json", sub)

# ---------------------------------------------------------------------- prix
prix = load("prix")
sans_prix = [k for k in I if k not in prix["prix"]]
prix["prix_inconnus"] = sans_prix
prix["affichage_prix_inconnu"] = {
    "texte": "prix inconnu",
    "regle_budget": ("Ne jamais compter un ingrédient sans prix comme 0 €. Le total affiché est un minimum "
                     "partiel : afficher « dès X € (prix inconnu pour : …) » ou la couverture "
                     "(ingrédients chiffrés / ingrédients totaux), et exclure les recettes à prix inconnu "
                     "d'un filtre budget strict tant que le prix n'est pas connu."),
    "couverture_catalogue": f"{len(prix['prix'])}/{len(I)} ingrédients avec prix",
}
prix["legende"]["prix_inconnus"] = "ingrédients sans prix connu : afficher « prix inconnu », jamais 0 €"
prix["correction_audit_2026_12_17"] = {"prix_inconnus": len(sans_prix),
                                       "aucun_prix_invente": True,
                                       "changements": "voir notes.md ; version à incrémenter à l'intégration"}
changes.append(("prix.json", "prix_inconnus", f"+ liste des {len(sans_prix)} ingrédients sans prix : {sans_prix}"))
changes.append(("prix.json", "affichage_prix_inconnu", "+ texte « prix inconnu » + règle budget (jamais 0 €, total = minimum partiel)"))
changes.append(("prix.json", "legende.prix_inconnus", "+ entrée de légende"))
dump("prix.json", prix)

# ------------------------------------------------------------------ tout-fait
tf = load("tout-fait")
TEXTE_ETIQUETTE = ("Vérifie toujours les étiquettes (allergènes) : la composition varie selon la marque, "
                   "et DeliSwipe n'est pas infaillible.")
tf["regle_etiquette"] = {
    "obligatoire": True,
    "texte_a_afficher": TEXTE_ETIQUETTE,
    "quand": "à chaque proposition tout-fait, avant l'achat, sans exception",
    "filtrage": ("Un produit tout-fait est exclu d'un profil allergie strict si l'allergène est dans "
                 "allergenes_produit.al ou .al_possibles (delta_allergenes.ajoutes_possibles inclus), "
                 "tant que l'étiquette du produit précis n'a pas été vérifiée par l'utilisateur."),
}
for p in tf["produits"]:
    achat = p["achat"][0]
    assert achat in I, achat
    al = list(I[achat]["al"])
    poss = list(I[achat].get("al_possibles", []))
    retires_al = sorted({a for nom, _ in p["retire"] for a in I[nom].get("al", []) if nom in I})
    # delta : possibles du produit qui n'étaient pas certains dans la version maison retirée
    ajoutes = [a for a in poss if a not in retires_al]
    # certains du produit absents de la maison (ex. lait pâte brisée resterait possible, pas certain)
    ajoutes_certains = [a for a in al if a not in retires_al]
    p["verifie_etiquette"] = True
    p["texte_etiquette"] = TEXTE_ETIQUETTE
    p["allergenes_produit"] = {"ingredient_achat": achat, "al": al, "al_possibles": poss,
                               "al_a_verifier": True}
    p["delta_allergenes"] = {
        "ajoutes_certains": ajoutes_certains,
        "ajoutes_possibles": ajoutes,
        "possibles_a_verifier_produit": poss,
        "retires_certains_maison": retires_al,
        "note": ("Comparer au plat maison : les allergènes « ajoutés possibles » dépendent de la marque "
                 "(ex. pâte brisée au beurre = lait). Vérifier l'étiquette avant de proposer à un profil concerné."),
    }
    p["conseil"] = (p["conseil"].rstrip() + " " + TEXTE_ETIQUETTE).strip()
    changes.append(("tout-fait.json", p["id"],
                    f"+ verifie_etiquette/texte_etiquette, allergenes_produit al {al} possibles {poss}, "
                    f"delta ajoutés certains {ajoutes_certains} possibles {ajoutes}, conseil complété"))
tf["correction_audit_2026_12_17"] = {"produits": len(tf["produits"]),
                                     "changements": "voir notes.md ; version à incrémenter à l'intégration"}
dump("tout-fait.json", tf)

# ---------------------------------------------------------------- validations
assert all("al" in v and isinstance(v["al"], list) for v in I.values()), "al manquant"
assert len(I) == 448
for k, v in I.items():
    assert set(v["al"]) <= set(VOCAB), (k, v["al"])
    assert not set(v["al"]) & set(v.get("al_possibles", [])), k
    assert set(v.get("al_possibles", [])) <= set(VOCAB), k
    if "al_possibles" in v:
        assert v.get("al_a_verifier") is True, k
assert all("n" in v for v in I.values()), "nutrition manquante"
assert set(sans_prix) == set(I) - set(prix["prix"]) and len(sans_prix) == 45
for name in ["ingredients.json", "substitutions.json", "prix.json", "tout-fait.json"]:
    json.load(open(os.path.join(OUT, name), encoding="utf-8"))

stats = {
    "ingredients": len(I),
    "al_present": sum(1 for v in I.values() if "al" in v),
    "al_non_vide": sum(1 for v in I.values() if v["al"]),
    "al_possibles": sum(1 for v in I.values() if v.get("al_possibles")),
    "al_a_verifier": sum(1 for v in I.values() if v.get("al_a_verifier")),
    "al_inconnu": sum(1 for v in I.values() if v.get("al_inconnu")),
    "nutrition_complete": sum(1 for v in I.values() if "n" in v),
    "vocabulaire": VOCAB,
    "options_substitutions": n_opt,
    "prix_connus": len(prix["prix"]),
    "prix_inconnus": len(sans_prix),
    "produits_tout_fait": len(tf["produits"]),
    "changements": len(changes),
    "changements_par_fichier": dict(collections.Counter(c[0] for c in changes)),
}
with open(os.path.join(OUT, "_changements.json"), "w", encoding="utf-8") as f:
    json.dump({"stats": stats, "changements": changes}, f, ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1))
