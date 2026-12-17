#!/usr/bin/env python3
"""Audit allergènes approfondi 2026-12-17 — overlay fail-closed.

Ne retire jamais un allergène certain/possible existant. Ajoute seulement
des possibles (ou inconnu) justifiés par famille, avec raison par aliment.
Sorties locales + copies prêtes PR #4. Étiquette du produit acheté prime.
"""
import json, pathlib, collections, copy
ROOT=pathlib.Path.home()/"workspace/proactivity"
SRC_ING=ROOT/"corrections-audit-17-dec/pr-final/data/ingredients.json"
SRC_TABLE=ROOT/"aliments-tous-hashtags-17-dec/data/aliments-tous.json"
OUT=ROOT/"audit-allergenes-approfondi-17-dec"
VOCAB=["gluten","crustaces","oeufs","poissons","arachides","soja","lait","fruits_a_coque","celeri","moutarde","sesame","sulfites","lupin","mollusques"]

# family -> (possibles à ajouter, raison, source_id)
FAM={
 "plat_prepare_inconnu": (["lait","gluten","celeri","moutarde","soja","oeufs","sulfites"],"Plat composé générique sans composition: sauce/liaison/bouillon inconnus, fail-closed","S2"),
 "epice_simple_moulue": (["gluten","celeri","moutarde","sesame","arachides"],"Épice/herbe séchée conditionnée: contamination croisée atelier épices, céleri/moutarde cachés fréquents","S5"),
 "melange_epices": (["gluten","celeri","moutarde","sesame","arachides","fruits_a_coque","soja","lait","sulfites","lupin"],"Mélange d'épices générique: céleri/moutarde/sésame ingrédients ou traces, supports/arômes","S5"),
 "graines": (["gluten","sesame","arachides","fruits_a_coque"],"Graines conditionnées: lignes partagées graines/fruits à coque/arachide/sésame","S6"),
 "legumineuses": (["gluten","lupin"],"Légumineuses sèches/conserve génériques: tri/conditionnement partagé, lupin légumineuse protéinée voisine","S6"),
 "cereale_sans_gluten_generique": (["gluten"],"Céréale/farine naturellement sans gluten sans mention certifiée: contamination croisée blé/orge, mix lupin/soja","S7"),
 "pates_ble": (["oeufs","soja","sesame","lupin"],"Pâtes de blé génériques: œuf selon fraîche, traces lait/soja/sésame/lupin atelier","S6"),
 "boulangerie": (["lait","oeufs","soja","sesame","lupin","fruits_a_coque","arachides"],"Boulangerie générique: lait/œuf dorure, soja/lupin farines, sésame/fruits à coque traces","S7"),
 "charcuterie": (["lait","gluten","soja","celeri","moutarde","sulfites","oeufs","lupin","fruits_a_coque"],"Charcuterie transformée générique: lactose/caséinate, liants, saumure, épices céleri/moutarde, sulfites","S4"),
 "viande_preparee": (["lait","soja","gluten","sulfites","celeri","moutarde"],"Viande hachée/émincée/rôtie générique pouvant être préparation injectée/marinée: lactosérum/soja/liants à vérifier","S4"),
 "poisson_brut": (["crustaces","mollusques"],"Produit de la mer générique: sulfites conservation, contact croisé crustacés/mollusques/poisson","S8"),
 "fromage": (["oeufs","gluten","soja"],"Fromage générique: lysozyme œuf certains affinés, croûtes/coupe/râpé traces","S9"),
 "sauce_preparee": (["gluten","lait","oeufs","soja","celeri","moutarde","sesame","sulfites","arachides","fruits_a_coque"],"Sauce préparée générique: bouillon, liaison, épices, arômes, traces atelier","S4"),
 "conserve_legume": (["celeri","moutarde","sulfites","gluten","soja","lait"],"Conserve/préparation légumes: saumure, arômes, sulfites, bouillon","S4"),
 "fruit_sec_conserve": (["sulfites","arachides","fruits_a_coque","sesame"],"Fruit sec/confit/compote: sulfites couleur/conservation, traces atelier fruits secs","S10"),
 "boisson_alcool": (["sulfites","oeufs","lait","poissons","gluten"],"Vin/bière/cidre/champagne: sulfites, collage œuf/lait/poisson/blé selon produit","S11"),
 "sucre_cacao_cafe": (["lait","soja","fruits_a_coque","arachides","sulfites"],"Produit sec sucré/cacao/café/matcha conditionné: traces atelier, sulfites process selon produit","S6"),
 "algue": (["crustaces","mollusques","poissons","soja","sesame","gluten"],"Algue séchée/assaisonnée: contact mer et assaisonnements soja/sésame","S6"),
 "produit_soja_asie": (["gluten","sesame"],"Produit soja/asiatique générique: orge/blé miso, traces atelier","S6"),
 "farine_sans_gluten": (["gluten","soja","lait","oeufs","lupin","sesame"],"Farine sans gluten générique: traces documentées soja/lait/œuf/lupin, contamination blé","S6"),
 "crustace_sulfites": (["sulfites","mollusques","poissons"],"Crustacé générique: sulfites anti-mélanose E223, contact mollusques/poisson","S8"),
 "thon_conserve": (["soja","sulfites"],"Thon en boîte générique: huile de soja fréquente, sulfites selon préparation","S4"),
 "lait_vegetal": (["gluten","soja","fruits_a_coque","arachides","sesame","lupin","lait"],"Boisson végétale générique sans base précisée: soja/fruits à coque/avoine/lupin possibles, inconnu","S6"),
}

# explicit mapping name -> families
M={}
def add(names,fam):
 for n in names: M.setdefault(n,[]).append(fam)

add(["blanquette de veau"],"plat_prepare_inconnu")
add(["anis étoilé","cannelle","cardamome","clou de girofle","cumin","curcuma","gingembre moulu","muscade","paprika","paprika fumé","piment","piment d’Espelette","poivre","safran","sumac","vanille","herbes de Provence","laurier","origan","romarin","thym","citronnelle hachée"],"epice_simple_moulue")
add(["cinq épices","quatre-épices","curry","garam masala","épices tandoori","zaatar","pâte de curry rouge"],"melange_epices")
add(["graines de chia","graines de courge","graines de lin","graines de pavot","graines de tournesol","graines de sésame","cacahuètes","amandes","noisettes","noix","pistaches","pignons de pin"],"graines")
add(["fèves cuites","haricots blancs","haricots noirs","haricots rouges","haricots rouges en boîte","lentilles corail","lentilles cuites","lentilles vertes","pois cassés","pois chiches","petits pois","edamame surgelés","germes de soja","pousses de soja"],"legumineuses")
add(["riz","riz cuit","riz rond","nouilles de riz","vermicelles de riz","galettes de riz","gâteaux de riz coréens","quinoa","quinoa cuit","quinoa soufflé","millet","polenta","sarrasin décortiqué","flocons de sarrasin","farine de maïs précuite","farine de pois chiches","farine de riz","farine de sarrasin","fécule de maïs","maïs à popcorn","maïs doux","pétales de maïs nature","marrons cuits","noix de coco râpée","lait de coco","lait de coco léger"],"cereale_sans_gluten_generique")
add(["pâtes","pâtes cuites","cannelloni","vermicelles","nouilles de blé","nouilles aux œufs","nouilles ramen","boulgour","semoule","orge perlé","avoine","flocons d’avoine","farine","farine d’avoine","chapelure","tortellini au fromage","gnocchis"],"pates_ble")
add(["baguettes","pain","pain complet","pain de campagne","pain de mie","pains bao","pains burger complets","pains ciabatta complets","pains hot-dog complets","pains naan","pains pita","petits pains","muffins anglais","tortillas","piadina","feuilles de brick","feuilles de lasagne","pâte à gyoza","pâte à pizza","pâte brisée","pâte brisée allégée","pâte feuilletée","pâte filo","pâte kadaïf","biscuits à l’avoine","biscuits à la cuillère","biscuits secs","spéculoos","wontons aux crevettes surgelés"],"boulangerie")
add(["bacon","lardons","chipolatas de porc","chorizo","merguez","jambon blanc","jambon cru","jambon de dinde","boudin blanc","boudin noir","saucisses de bœuf","saucisses de dinde","saucisses de poulet","saucisses de sanglier","saucisses de Strasbourg","saucisses de Toulouse","saucisses fumées de porc","poitrine de porc demi-sel","cuisses de canard confites"],"charcuterie")
add(["bœuf émincé","bœuf haché","dinde émincée","dinde hachée","émincé de bœuf","émincé de dinde","émincé de poulet","haché de sanglier","porc haché","poulet émincé","poulet haché","rôti de dinde","rôti de porc","morceaux de porc","sauté de chevreuil","sauté de sanglier"],"viande_preparee")
add(["anchois","bar","cabillaud","colin","dorade","églefin","filets de poisson","filets de sole","lieu noir","maquereau","merlu","pavés de saumon","sardines","saumon","saumon fumé","thon","thon en conserve","truite","crevettes","moules","noix de Saint-Jacques","bouillon de poisson","sauce poisson","sauce nuoc-mâm","kimchi"],"poisson_brut")
add(["beaufort","cheddar","cheddar râpé","comté râpé","emmental râpé","fromage frais à tartiner","fromage râpé allégé","gruyère râpé","mozzarella allégée râpée","parmesan","raclette"],"fromage")
add(["béchamel toute prête","ketchup","mayonnaise","mayonnaise en pot","houmous","pesto en pot","sauce aux champignons toute prête","sauce béarnaise toute prête","sauce soja","sauce tomate cuisinée","bouillon de bœuf","bouillon de légumes","bouillon de poulet","bouillon de volaille","concentré de tomate","coulis de tomate","tomates concassées","moutarde","tahini","pâte de pistache","beurre de cacahuète","sauce yaourt"],"sauce_preparee")
add(["câpres","choucroute crue","citrons confits","cornichons","cœurs d’artichauts surgelés","légumes surgelés mélangés","olives noires","olives vertes"],"conserve_legume")
add(["abricots secs","figues séchées","pruneaux","pruneaux dénoyautés","raisin sec","raisins secs","raisins noirs","compote d’ananas","compote de coings","compote de poires","compote de pommes","confiture","crème de marrons","purée de châtaignes","purée de noisettes","poudre d’amandes","poudre de noisettes","nougat","chocolat","chocolat au lait","chocolat noir","chocolat noir à 85 %"],"fruit_sec_conserve")
add(["bière brune","champagne","cidre","vin blanc","vin rouge"],"boisson_alcool")
add(["cacao","matcha","sucre glace","sucre vanillé","jus d’orange","jus de citron","jus de grenade","jus de pomme","levure chimique","levure de boulanger","levure maltée","gélatine","eau de fleur d’oranger","fruits rouges mélangés"],"sucre_cacao_cafe")
add(["algues wakamé séchées","feuilles de nori","agar-agar"],"algue")
add(["tofu ferme","tofu soyeux","pâte miso"],"produit_soja_asie")
add(["lait végétal"],"lait_vegetal")
add(["farine de maïs précuite","farine de pois chiches","farine de riz","farine de sarrasin","fécule de maïs"],"farine_sans_gluten")
add(["crevettes"],"crustace_sulfites")
add(["thon"],"thon_conserve")
add(["betterave rouge"],"conserve_legume")

INCONNU={"blanquette de veau","lait végétal"}
# raisons aucun allergène 14 constitutif pour bruts restants: generated by category/name in report, not in data

def apply(doc, is_table=False):
    items=doc["aliments"] if is_table else doc["ingredients"]
    changes=[]
    for name,fams in M.items():
        if name not in items:
            changes.append({"aliment":name,"erreur":"absent"}); continue
        e=items[name]
        before_cert=list(e.get("al",[])); before_poss=list(e.get("al_possibles",[])); before_inc=bool(e.get("al_inconnu",False))
        poss=set(before_poss); reasons=[]
        for fam in fams:
            addposs,reason,src=FAM[fam]
            new=[a for a in addposs if a not in before_cert and a not in poss]
            poss.update(addposs); reasons.append({"famille":fam,"raison":reason,"source":src,"ajoutes":new})
        poss-=set(before_cert)
        e["al_possibles"]=[a for a in VOCAB if a in poss]
        if name in INCONNU: e["al_inconnu"]=True
        e["al_a_verifier"]=bool(e["al_possibles"] or e.get("al_inconnu"))
        if is_table:
            e["allergenes_certains"]=list(e.get("al",[]))
            e["audit_allergenes_2026_12_17"]={"familles":reasons,"regle":"possible/inconnu = exclu profil strict; étiquette prime"}
        else:
            e["audit_allergenes_2026_12_17"]={"familles":[r["famille"] for r in reasons],"sources":[r["source"] for r in reasons]}
        if e["al_possibles"]!=before_poss or bool(e.get("al_inconnu",False))!=before_inc:
            changes.append({"aliment":name,"avant_certains":before_cert,"avant_possibles":before_poss,"apres_possibles":e["al_possibles"],"ajoutes":[a for a in e["al_possibles"] if a not in before_poss],"inconnu_avant":before_inc,"inconnu_apres":bool(e.get("al_inconnu",False)),"raisons":reasons})
    # normalisation: champs toujours présents
    for e in items.values():
        e.setdefault("al",[]); e.setdefault("al_possibles",[]); e.setdefault("al_inconnu",False)
        e["al_a_verifier"]=bool(e["al_possibles"] or e["al_inconnu"])
    return changes

def main():
    ing=json.loads(SRC_ING.read_text()); table=json.loads(SRC_TABLE.read_text())
    ch1=apply(ing,False); ch2=apply(table,True)
    assert [c["aliment"] for c in ch1]==[c["aliment"] for c in ch2], (len(ch1),len(ch2))
    # coverage
    items=table["aliments"]
    cov={
      "total":len(items),
      "certains_non_vides":sum(bool(v["al"]) for v in items.values()),
      "avec_possibles":sum(bool(v["al_possibles"]) for v in items.values()),
      "inconnu":sum(bool(v["al_inconnu"]) for v in items.values()),
      "sans_certain_ni_possible_ni_inconnu":sum(not v["al"] and not v["al_possibles"] and not v["al_inconnu"] for v in items.values()),
      "aliments_changes":len(ch2),
      "ajouts_possibles_total":sum(len(c["ajoutes"]) for c in ch2),
      "possibles_par_type":dict(collections.Counter(a for v in items.values() for a in v["al_possibles"])),
      "certains_par_type":dict(collections.Counter(a for v in items.values() for a in v["al"])),
    }
    table["version"]="aliments-tous 2026-12-17 audit allergènes approfondi"
    table["audit_allergenes_2026_12_17"]={"couverture":cov,"avertissement":"DeliSwipe fait attention mais n'est pas infaillible: vérifie toujours les étiquettes. Possible/inconnu = exclu profil allergie strict.","sources":["S1 SPF Santé Belgique annexe II","S2 plat composé générique","S4 étiquettes OFF/Delhaize sauces charcuterie","S5 épices céleri moutarde","S6 traces conditionnement","S7 lupin boulangerie sans gluten","S8 sulfites crevettes","S9 lysozyme œuf fromage","S10 sulfites fruits secs","S11 collage vin"]}
    ing["audit_allergenes_2026_12_17"]={"couverture":cov,"regle":"ajouts possibles seulement, aucun retrait; possible/inconnu exclu strict; étiquette prime"}
    (OUT/"data").mkdir(parents=True,exist_ok=True)
    (OUT/"data/ingredients.json").write_text(json.dumps(ing,ensure_ascii=False,indent=2)+"\n")
    (OUT/"data/aliments-tous.json").write_text(json.dumps(table,ensure_ascii=False,indent=2)+"\n")
    (OUT/"data/changements-allergenes.json").write_text(json.dumps({"couverture":cov,"changements":ch2},ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(cov,ensure_ascii=False,indent=2))
    print("changes",len(ch2))
    for c in ch2: print(c["aliment"],"+",",".join(c["ajoutes"]),"inconnu",c["inconnu_apres"])
if __name__=="__main__": main()
