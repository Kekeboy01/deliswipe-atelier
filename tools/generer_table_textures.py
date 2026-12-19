import json, csv, math, re, sys
from pathlib import Path
# Usage: python3 tools/generer_table_textures.py [chemin/aliments-tous.json]
# Source par défaut: data/aliments-tous.json (table 448, PR #4, à fournir si absente de main).
ROOT=Path(__file__).resolve().parents[1]
SRC=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"data/aliments-tous.json"
OUT=ROOT/"data/table-textures-448.json"
AXES=["floconneux","filandreux","ferme_mache","fondant_cremeux","croustillant","croquant","juteux","spongieux","granuleux","elastique","liquide","poudreux"]
def V(**kw):
    v={a:0.0 for a in AXES}
    for k,x in kw.items(): v[k]=x
    return v
# profils de référence (texture en bouche une fois préparé classiquement)
P={
 "poisson_floconneux":V(floconneux=.95,filandreux=.55,ferme_mache=.45,juteux=.55,fondant_cremeux=.25),
 "poisson_ferme":V(floconneux=.65,filandreux=.6,ferme_mache=.7,juteux=.5),
 "volaille_emincee":V(floconneux=.55,filandreux=.9,ferme_mache=.65,juteux=.5),
 "viande_hachee":V(granuleux=.8,ferme_mache=.6,juteux=.55,filandreux=.35),
 "viande_mijotee":V(filandreux=.9,ferme_mache=.55,juteux=.65,fondant_cremeux=.3),
 "viande_grillee":V(filandreux=.85,ferme_mache=.85,juteux=.5,croustillant=.25),
 "charcuterie":V(ferme_mache=.7,elastique=.45,juteux=.35,fondant_cremeux=.3),
 "saucisse":V(ferme_mache=.75,elastique=.6,juteux=.55,croustillant=.3),
 "fruit_mer":V(elastique=.8,ferme_mache=.7,juteux=.6),
 "mollusque":V(elastique=.65,ferme_mache=.55,juteux=.75,fondant_cremeux=.3),
 "oeuf":V(fondant_cremeux=.7,ferme_mache=.45,elastique=.35,juteux=.3),
 "fromage_fondant":V(fondant_cremeux=.9,elastique=.55,ferme_mache=.35),
 "fromage_frais":V(fondant_cremeux=.95,juteux=.35,granuleux=.2),
 "fromage_rape":V(granuleux=.6,fondant_cremeux=.55,ferme_mache=.3),
 "creme":V(fondant_cremeux=1,liquide=.75,juteux=.3),
 "liquide":V(liquide=1,juteux=.4),
 "sauce":V(fondant_cremeux=.8,liquide=.65),
 "huile":V(liquide=.9,fondant_cremeux=.6),
 "legume_cru_croquant":V(croquant=.9,juteux=.8,ferme_mache=.55),
 "legume_cuit_tendre":V(fondant_cremeux=.55,juteux=.65,ferme_mache=.35,filandreux=.3),
 "legume_feuille":V(filandreux=.5,juteux=.55,fondant_cremeux=.35,croquant=.25),
 "champignon":V(spongieux=.95,juteux=.7,ferme_mache=.4,elastique=.35),
 "fruit_juteux":V(juteux=.95,fondant_cremeux=.45,croquant=.3),
 "fruit_sec":V(ferme_mache=.7,elastique=.4,granuleux=.3),
 "oleagineux":V(croquant=.9,ferme_mache=.7,granuleux=.4),
 "graine":V(croquant=.75,granuleux=.7),
 "feculent_grain":V(granuleux=.75,ferme_mache=.45,juteux=.3),
 "pates":V(elastique=.75,ferme_mache=.55,juteux=.35),
 "pain":V(spongieux=.75,croustillant=.45,elastique=.4),
 "pate_croute":V(croustillant=.85,ferme_mache=.45,elastique=.3),
 "biscuit":V(croustillant=.9,croquant=.7,granuleux=.5),
 "farine_poudre":V(poudreux=1,granuleux=.5),
 "epice":V(poudreux=.85,granuleux=.55),
 "herbe":V(filandreux=.45,croquant=.3,juteux=.4),
 "legumineuse":V(fondant_cremeux=.6,granuleux=.55,ferme_mache=.45),
 "tofu_ferme":V(ferme_mache=.6,elastique=.5,spongieux=.45,juteux=.4),
 "tofu_soyeux":V(fondant_cremeux=.95,elastique=.3,juteux=.4),
 "puree":V(fondant_cremeux=.95,granuleux=.25),
 "conserve_tomate":V(juteux=.65,fondant_cremeux=.75,liquide=.65),
 # profils créés par l'audit profils du 19 déc. (beurre/chocolat/tomate fraîche/
 # tubercules n'avaient aucun profil existant fidèle)
 "gras_fondant":V(fondant_cremeux=.75,liquide=.25,ferme_mache=.45,elastique=.25),
 "chocolat":V(ferme_mache=.55,fondant_cremeux=.65,croquant=.35,granuleux=.15),
 "legume_juteux":V(juteux=.9,fondant_cremeux=.45,ferme_mache=.35,liquide=.3),
 "feculent_racine":V(fondant_cremeux=.65,granuleux=.5,ferme_mache=.45,juteux=.3),
}
RULES=[
 # --- audit profils 19 déc. : cas que les sous-chaînes classaient faux ---
 (r"pommes de terre|patates douces","feculent_racine","feculent","morceaux","vapeur, rôti, mijoté"),
 (r"poireaux","legume_cuit_tendre","legume","morceaux","vapeur, rôti, mijoté"),
 (r"chocolat","chocolat","dessert_ou_gras","bloc","fondu"),
 (r"beurre de cacahuète|pâte de pistache","puree","sauce_gras","pâte","tartiné, sauce"),
 (r"^beurre$","gras_fondant","gras","bloc","fondu"),
 (r"tomates concassées","conserve_tomate","sauce_ou_legume","concassé en boîte","mijoté, sauce"),
 (r"^tomates$","legume_juteux","legume","frais","cru, mijoté"),
 (r"groseilles","fruit_juteux","fruit","frais","cru, cuit selon fruit"),
 (r"pruneaux","fruit_sec","fruit_ou_garniture","sec","cru, réhydraté"),
 (r"gâteaux de riz","pates","feculent","bâtonnets","eau bouillante"),
 (r"sauce aux champignons","sauce","sauce","pot","cru, chauffé selon sauce"),
 (r"nouilles","pates","feculent","pâtes","eau bouillante"),
 (r"citronnelle","herbe","assaisonnement","feuilles","cru, fin de cuisson"),
 (r"biscuits à l’avoine","biscuit","dessert_ou_croustillant","biscuit","cru"),
 (r"anis|cannelle|cardamome|cinq épices|girofle|cumin|curcuma|^curry$|tandoori|garam|gingembre moulu|herbes de provence|muscade|paprika|piment|poivre|quatre-épices|safran|sumac|vanille|zaatar","epice","assaisonnement","poudre/épice entière","selon recette"),
 (r"fruits de la passion|fruits rouges","fruit_juteux","fruit","frais","cru"),
 (r"marrons cuits","legumineuse","feculent_ou_garniture","entier cuit","rôti, mijoté"),
 (r"pâte de curry|pâte miso","sauce","assaisonnement","pâte","dilué, sauce"),
 (r"zeste","herbe","assaisonnement","zeste râpé","cru, fin de cuisson"),
 (r"thon|cabillaud|colin|merlu|lieu|églefin|filets de poisson|filets de sole|truite|dorade|bar$","poisson_floconneux","principal_proteine","filet/émietté","poêle, four, vapeur"),
 (r"saumon|maquereau|sardines|anchois","poisson_ferme","principal_proteine","filet/pavé","poêle, four, cru fumé selon produit"),
 (r"crevettes|noix de saint-jacques","fruit_mer","principal_proteine","entier","poêle, vapeur"),
 (r"moules","mollusque","principal_proteine","entier en coquille","marinière"),
 (r"poulet émincé|émincé de poulet|dinde émincée|émincé de dinde|filets de poulet|escalope","volaille_emincee","principal_proteine","émincé/filet","poêle, four"),
 (r"haché|hachée","viande_hachee","principal_proteine","haché","poêle, four, mijoté"),
 (r"à braiser|blanquette|jarret|sauté de|épaule|lapin|cuisses|chapon|magret","viande_mijotee","principal_proteine","morceaux","mijoté, rôti, confit"),
 (r"steak|pavé de|côte de porc|filet mignon|bœuf émincé|émincé de bœuf|morceaux de porc|rôti","viande_grillee","principal_proteine","pièce/émincé","grillé, poêle, rôti"),
 (r"saucisse|chipolatas|merguez|boudin","saucisse","principal_proteine","saucisse","grillé, poêle"),
 (r"bacon|lardons|jambon|chorizo|poitrine","charcuterie","principal_ou_garniture","tranches/dés","poêle, cru selon produit"),
 (r"falafels","legumineuse","principal_proteine","boulette","four, poêle"),
 (r"tofu ferme|paneer|halloumi","tofu_ferme","principal_proteine","cubes/tranches","poêle, four"),
 (r"tofu soyeux","tofu_soyeux","principal_proteine","bloc soyeux","vapeur, mixé"),
 (r"œufs|blancs d’œufs|jaune d’œuf","oeuf","principal_ou_liant","entier/battu","poêle, four, pochée"),
 (r"champignons","champignon","legume","lamelles","poêle, mijoté"),
 (r"râpé|râpée","fromage_rape","fromage_garniture","râpé","fondu, gratiné"),
 (r"mozzarella|cheddar|beaufort|emmental|gruyère|comté|parmesan|raclette|reblochon|maroilles|roquefort|feta","fromage_fondant","fromage","tranches/cubes","fondu, cru selon produit"),
 (r"fromage blanc|fromage frais|fromage de chèvre|cottage|ricotta|mascarpone|skyr|yaourt|kéfir|tomme","fromage_frais","fromage_ou_sauce","pot","cru, tartiné, sauce"),
 (r"crème|béchamel","creme","sauce_gras","liquide/épaisse","sauce, mijoté"),
 (r"mayonnaise|houmous|tahini|pesto|ketchup|moutarde|sauce|concentré|coulis","sauce","sauce","pot","cru, chauffé selon sauce"),
 (r"huile","huile","gras","liquide","cru, cuisson"),
 (r"\blait\b|\bjus\b|bouillon|\bvin\b|bière|cidre|champagne|vinaigre|\beau\b|café|rhum","liquide","liquide","liquide","selon recette"),
 (r"compote|purée de|crème de marrons|confiture|miel|sirop","puree","dessert_ou_sauce","purée","cru, chauffé"),
 (r"farine|fécule|chapelure|cacao|poudre|sucre|sel|levure|agar|gélatine|matcha","farine_poudre","liant_ou_assaisonnement","poudre","selon recette"),
 (r"pâtes|nouilles|vermicelles|cannelloni|tortellini|gnocchis","pates","feculent","pâtes","eau bouillante"),
 (r"riz|quinoa|boulgour|semoule|millet|orge|polenta|sarrasin décortiqué|avoine|flocons","feculent_grain","feculent","grains","eau, vapeur"),
 (r"pain|baguette|muffins|pains |petits pains|piadina|tortillas","pain","feculent","pain/galette","toasté, garni"),
 (r"pâte brisée|pâte feuilletée|pâte filo|feuilles de brick|pâte à pizza|pâte à gyoza|feuilles de lasagne|pâte kadaïf","pate_croute","feculent_croute","feuille/pâte","four, poêle"),
 (r"biscuits|spéculoos|galettes de riz|pétales de maïs|nougat","biscuit","dessert_ou_croustillant","biscuit","cru"),
 (r"haricots rouges|haricots blancs|haricots noirs|pois chiches|lentilles|pois cassés|fèves|edamame","legumineuse","feculent_ou_principal","grains cuits","mijoté, salade"),
 (r"amandes|noisettes|noix|cacahuètes|pistaches|pignons","oleagineux","garniture_croquante","entier/concassé","cru, torréfié"),
 (r"graines","graine","garniture_croquante","graines","cru, torréfié"),
 (r"secs|séchées|pruneaux|raisin","fruit_sec","fruit_ou_garniture","sec","cru, réhydraté"),
 (r"épinards|blettes|salade|laitue|mesclun|roquette|chicorée|\boseille\b|pak choï|cresson","legume_feuille","legume","feuilles","cru, tombé à la poêle"),
 (r"concombre|radis|céleri branche|fenouil|chou blanc|chou rouge|carottes|poivrons|cornichons|olives|câpres|kimchi|choucroute","legume_cru_croquant","legume","cru/râpé","cru, mariné, cuit court"),
 (r"basilic|persil|coriandre|menthe|ciboulette|aneth|cerfeuil|estragon|romarin|thym|laurier|origan|ciboule|algues|feuilles de nori|germes|pousses","herbe","assaisonnement","feuilles","cru, fin de cuisson"),
 (r"abricots|ananas|avocat|banane|cerises|citron|clémentine|fraises|framboises|kiwis|mangue|melon|oranges|pamplemousses|pastèque|pêches|poires|pommes|prunes|raisins|myrtilles|mûres|groseilles|cassis|figues|grenade|kakis|litchis|mirabelles|nectarines|papaye|goyaves|coings|rhubarbe","fruit_juteux","fruit","frais","cru, cuit selon fruit"),
]
VEG=r"aubergine|asperges|betterave|brocoli|chou|choux|courge|courgettes|endive|haricots verts|légumes|maïs|navet|oignon|panais|patates|petits pois|poireaux|pommes de terre|potiron|rutabaga|salsifis|céleri-rave|cœurs d’artichauts|échalote|ail|gingembre$|citronnelle"
def classify(name, cat):
    n=name.lower()
    for pat,prof,role,forme,cuisson in RULES:
        if re.search(pat,n): return prof,role,forme,cuisson,"règle mot-clé"
    if re.search(VEG,n): return "legume_cuit_tendre","legume","morceaux","vapeur, rôti, mijoté","règle légume"
    if cat=="p": return "viande_mijotee","principal_proteine","morceaux","selon recette","catégorie p (à relire)"
    if cat=="f": return "feculent_grain","feculent","selon produit","selon recette","catégorie f (à relire)"
    if cat in ("e","l"): return "epice","assaisonnement","poudre/feuilles","selon recette","catégorie e/l"
    return "legume_cuit_tendre","a_classer","à relire","à relire","défaut prudent (à relire)"
OVERRIDES={
 "lait de coco":("creme","sauce_gras","liquide crémeux","sauce, mijoté","override : crème de coco en sauce"),
 "lait de coco léger":("creme","sauce_gras","liquide crémeux","sauce, mijoté","override"),
 "flocons d’avoine":("biscuit","feculent_croustillant","flocons","panure, four","override : panure croustillante"),
 "chapelure":("biscuit","feculent_croustillant","miettes","panure, four","override : panure"),
 "endive":("legume_cru_croquant","legume","feuilles/pousses","cru, braisé","override : cru croquant, braisé tendre (préparation-dépendant)"),
}

METADATA={"source":"data/aliments-tous.json (table des 448 aliments, PR #4)","pr_source":4,"nb_aliments":448,
 "schema":"aliments: {nom: {role, forme, cuissons, profil_texture, texture{12 axes 0..1}, confiance, source, note}}",
 "genere_par":"tools/generer_table_textures.py","parite_csv":"data/table-textures-448.csv (mêmes 448 noms, mêmes valeurs)",
 "garde_fou":"sécurité allergènes/régimes/grossesse fail-closed avant tout score texture ; possiblement présent, vérifier l'étiquette"}
def valider_table(table,axes):
    """Schéma strict : 448 entrées, noms uniques non vides, 12 axes dans [0,1], champs requis."""
    assert isinstance(table,dict) and len(table)==448, f"448 aliments attendus, {len(table) if isinstance(table,dict) else type(table)} reçus"
    assert len(axes)==12 and len(set(axes))==12, "12 axes uniques requis"
    for nom,x in table.items():
        assert isinstance(nom,str) and nom.strip(), "nom d'aliment vide"
        for champ in ("role","forme","cuissons","profil_texture","texture","confiance","source"):
            assert x.get(champ) not in (None,""), f"{nom}: champ {champ} manquant"
        assert set(x["texture"])==set(axes), f"{nom}: axes texture incomplets"
        assert all(isinstance(v,(int,float)) and 0.0<=float(v)<=1.0 for v in x["texture"].values()), f"{nom}: valeur hors [0,1]"
    return True
def verifier_parite_csv(table,axes,chemin_csv):
    """Parité JSON/CSV : mêmes noms uniques, mêmes rôle/forme/profil/confiance et valeurs d'axes."""
    with open(chemin_csv,newline="",encoding="utf-8") as f: rows=list(csv.DictReader(f))
    noms=[r["aliment"] for r in rows]
    assert len(rows)==448 and len(set(noms))==448, "CSV: 448 lignes uniques attendues"
    assert set(noms)==set(table), "CSV/JSON: ensembles de noms divergents"
    for r in rows:
        x=table[r["aliment"]]
        assert (r["role"],r["forme"],r["profil"],r["confiance"])==(x["role"],x["forme"],x["profil_texture"],x["confiance"]), f"parité {r['aliment']}"
        for a in axes: assert abs(float(r[a])-float(x["texture"][a]))<1e-9, f"parité axe {a} {r['aliment']}"
    return True

if __name__=="__main__" and "--check" in sys.argv:
    _d=json.load(open(OUT,encoding="utf-8")); valider_table(_d["aliments"],_d["axes"])
    assert _d.get("metadata",{}).get("pr_source")==4, "métadonnées source PR #4 manquantes"
    verifier_parite_csv(_d["aliments"],_d["axes"],str(OUT).replace(".json",".csv")); print("OK schéma+parité 448"); sys.exit(0)
aliments=json.load(open(SRC))["aliments"]
table={}
for name,info in aliments.items():
    prof,role,forme,cuisson,source=OVERRIDES.get(name,classify(name,info.get("categorie_source")))
    table[name]={"role":role,"forme":forme,"cuissons":cuisson,"profil_texture":prof,
      "texture":P[prof],"confiance":"moyenne" if "à relire" not in source else "basse","source":source,
      "note":"texture de référence, préparation classique ; à confirmer sur cas réels avant branchement"}
valider_table(table,AXES)
json.dump({"version":"textures-prototype-19-dec-2026","axes":AXES,"metadata":METADATA,"aliments":table,
 "regle":"similarité texture 55% + rôle 20% + forme 15% + cuisson 10% ; seuil reconstitution goût ≥0,70 ; sécurité allergènes toujours avant texture"},
 open(OUT,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
with open(str(OUT).replace(".json",".csv"),"w",newline="") as f:
    w=csv.writer(f); w.writerow(["aliment","role","forme","cuissons","profil","confiance"]+AXES)
    for n,x in sorted(table.items()): w.writerow([n,x["role"],x["forme"],x["cuissons"],x["profil_texture"],x["confiance"]]+[x["texture"][a] for a in AXES])
print(len(table))
from collections import Counter
print(Counter(x["profil_texture"] for x in table.values()))
print("basse confiance:",[n for n,x in table.items() if x["confiance"]=="basse"])
