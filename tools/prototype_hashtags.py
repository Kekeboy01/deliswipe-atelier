#!/usr/bin/env python3
"""Prototype DeliSwipe : aliment = source de vérité, hashtags dérivés.

Entrée JSON : {"titre":..., "type":"plat", "portions":4,
  "ingredients":[{"nom":"riz","quantite_g":300}, ...],
  "etapes":"... cuisson à cœur ..."}
Sortie : allergènes certains/possibles/inconnus (union, jamais soustraction),
nutrition et prix par portion, hashtags maladies accordés/refusés avec raisons.
Inconnu ou possible = pas de hashtag santé concerné (fail-closed).
Aucune promesse médicale : un hashtag dit seulement que les critères
stricts codés ci-dessous sont remplis avec les données connues.
"""
import argparse, json, sys, unicodedata
from pathlib import Path

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s.lower().replace('’',"'"))
                   if not unicodedata.combining(c)).strip()

VIANDES = {'filets de poulet','poulet','bœuf haché','boeuf hache','dinde','porc','jambon','lardons','saucisses','merguez','chorizo','bacon','escalope de dinde','dinde émincée','poulet émincé','bœuf émincé'}
POISSONS = {'pavés de saumon','saumon','thon en conserve','thon','cabillaud','crevettes'}
ANIMAUX = VIANDES | POISSONS | {'œufs','oeufs','lait','crème légère','creme legere','sauce yaourt','yaourt','fromage','feta','beurre','miel'}
SUCRANTS = {'sucre','miel','confiture','sirop d’érable',"sirop d'erable",'sirop d’agave','sucre glace','lait concentré','ketchup','jus de pomme','jus d’orange','spéculoos','biscuits','caramel'}
ALCOOL = {'vin','vin blanc','vin rouge','bière','biere','champagne','rhum','cognac','porto'}
CRU_RISQUE = {'saumon fumé','jambon cru','fromage au lait cru','huîtres','tartare de bœuf'}
SEUILS_GLUCIDES = {'plat':60,'petit_dejeuner':45,'collation':20,'entree':25,'dessert':35,'boisson':20,'potage':25}

def charger_table(chemin):
    data = json.loads(Path(chemin).read_text(encoding='utf-8'))
    aliments = data.get('aliments') or data.get('ingredients') or data
    return {norm(k): (k, v) for k, v in aliments.items()}

def analyser(recette, table):
    portions = recette.get('portions') or 4
    certains, possibles, inconnus, a_verifier, manquants = set(), set(), set(), set(), []
    nutrition = [0.0]*4; prix_total = 0.0; prix_inconnus = []
    noms = []
    for ing in recette['ingredients']:
        nom = ing['nom']; noms.append(norm(nom))
        q = float(ing.get('quantite_g') or ing.get('quantite') or 0)
        if norm(nom) not in table:
            manquants.append(nom); inconnus.add(nom); prix_inconnus.append(nom); continue
        _, a = table[norm(nom)]
        certains |= set(a.get('al') or [])
        possibles |= set(a.get('al_possibles') or [])
        if a.get('al_inconnu'): inconnus.add(nom)
        if a.get('al_a_verifier'): a_verifier.add(nom)
        n = a.get('nutrition_100g') or a.get('n')
        if n:
            for i in range(4): nutrition[i] += n[i]*q/100
        else: inconnus.add(nom)
        p = a.get('prix_eur_kg')
        if p is None and isinstance(a.get('prix'), dict): p = a['prix'].get('k')
        if p is None: prix_inconnus.append(nom)
        else: prix_total += p*q/1000
    possibles -= certains
    par_portion = [round(x/portions,1) for x in nutrition]
    etapes = norm(recette.get('etapes',''))
    noms_set = set(noms)
    accordes, refuses = [], {}
    def refuser(tag, raison): refuses[tag] = raison
    def allergene_bloque(al):
        if al in certains: return f'{al} certain'
        if al in possibles: return f'{al} possible (étiquette à vérifier)'
        return None
    # sans-gluten / coeliaque
    b = allergene_bloque('gluten')
    if b or manquants or inconnus: refuser('sans-gluten', b or f'composition non qualifiée: {sorted(inconnus|set(manquants))}')
    else: accordes.append('sans-gluten')
    if b or inconnus or a_verifier or manquants:
        refuser('coeliaque', b or f'composition non entièrement qualifiée: {sorted(inconnus|a_verifier|set(manquants))}')
    else: accordes.append('coeliaque')
    b = allergene_bloque('lait')
    if b or manquants or inconnus: refuser('sans-lactose', b or f'composition non qualifiée: {sorted(inconnus|set(manquants))}')
    else: accordes.append('sans-lactose')
    # diabète : seuil glucides + aucun sucrant
    seuil = SEUILS_GLUCIDES.get(recette.get('type','plat'), 60)
    sucrants = sorted(noms_set & {norm(x) for x in SUCRANTS})
    if sucrants: refuser('diabete', f'produit sucrant: {sucrants}')
    elif par_portion[2] > seuil: refuser('diabete', f'glucides {par_portion[2]} g/portion > seuil {seuil} g')
    elif manquants or inconnus: refuser('diabete', f'ingrédient inconnu: {manquants}')
    else: accordes.append('diabete')
    # grossesse : alcool/cru exclus, cuisson à cœur explicite si animal
    alcool = sorted(noms_set & {norm(x) for x in ALCOOL})
    cru = sorted(noms_set & {norm(x) for x in CRU_RISQUE})
    animal = sorted(noms_set & {norm(x) for x in VIANDES|POISSONS|{'œufs'}})
    cuisson_ok = any(m in etapes for m in ['a coeur','bien cuit','cuisson complete','75'])
    if alcool: refuser('grossesse', f'alcool: {alcool}')
    elif cru: refuser('grossesse', f'produit cru à risque: {cru}')
    elif animal and not cuisson_ok: refuser('grossesse', f'cuisson à cœur non explicite pour: {animal}')
    elif manquants or inconnus: refuser('grossesse', f'ingrédient inconnu: {manquants}')
    else: accordes.append('grossesse')
    # végétarien / vegan / léger
    chair = sorted(noms_set & {norm(x) for x in VIANDES|POISSONS})
    if chair: refuser('vegetarien', f'chair animale: {chair}')
    elif manquants or inconnus: refuser('vegetarien', f'ingrédient inconnu: {manquants}')
    else: accordes.append('vegetarien')
    animal_total = sorted(noms_set & {norm(x) for x in ANIMAUX})
    if animal_total: refuser('vegan', f'produit animal: {animal_total}')
    elif manquants or inconnus: refuser('vegan', f'ingrédient inconnu: {manquants}')
    else: accordes.append('vegan')
    limite = 300 if recette.get('type') in ('potage','entree') else 550
    if par_portion[0] <= limite: accordes.append('leger')
    else: refuser('leger', f'{par_portion[0]} kcal/portion > {limite}')
    # maladies sans données suffisantes : jamais accordées en prototype
    for tag in ('hta','cholesterol','reflux','crohn','rch','sii','endometriose'):
        refuser(tag, 'données insuffisantes dans la table (sel/saturés/fibres/preuve) : pas de hashtag sans critère vérifiable')
    return {
        'titre': recette.get('titre'), 'type': recette.get('type','plat'), 'portions': portions,
        'allergenes_certains': sorted(certains), 'allergenes_possibles': sorted(possibles),
        'composition_a_verifier': sorted(inconnus|a_verifier), 'composition_inconnue': sorted(inconnus), 'ingredients_inconnus': manquants,
        'nutrition_par_portion': {'kcal':par_portion[0],'proteines_g':par_portion[1],'glucides_g':par_portion[2],'lipides_g':par_portion[3]},
        'prix_par_portion_eur': round(prix_total/portions,2) if not prix_inconnus else None,
        'prix_minimum_partiel_eur': round(prix_total/portions,2), 'prix_inconnus': prix_inconnus,
        'hashtags': ['#'+t for t in accordes], 'hashtags_refuses': refuses,
        'avertissement': "Allergènes calculés par union des ingrédients connus ; vérifie toujours les étiquettes, l'application n'est pas infaillible.",
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('recette', help='fichier JSON recette, ou - pour stdin')
    ap.add_argument('--table', default=str(Path(__file__).with_name('aliments-20.json')))
    a = ap.parse_args()
    texte = sys.stdin.read() if a.recette=='-' else Path(a.recette).read_text(encoding='utf-8')
    recette = json.loads(texte)
    table = charger_table(a.table)
    recettes = recette if isinstance(recette, list) else [recette]
    print(json.dumps([analyser(r, table) for r in recettes], ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
