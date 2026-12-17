#!/usr/bin/env python3
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from prototype_hashtags import analyser, charger_table
table = charger_table(pathlib.Path(__file__).with_name('aliments-20.json'))
def R(titre, ings, etapes='Cuisson à cœur, bien cuit.', type='plat'):
    return analyser({'titre':titre,'type':type,'portions':4,'ingredients':[{'nom':n,'quantite_g':q} for n,q in ings],'etapes':etapes}, table)
cas = []
r=R('Germes soja', [('germes de soja',200),('carottes',200)]); assert 'soja' in r['allergenes_certains']; cas.append(r)
r=R('Pignons', [('pignons de pin',40),('courgettes',400)]); assert 'fruits_a_coque' in r['allergenes_certains']; cas.append(r)
r=R('Lait végétal générique', [('lait végétal',400),('riz',200)])
assert 'sans-lactose' in r['hashtags_refuses'] and 'coeliaque' in r['hashtags_refuses'] and 'lait végétal' in r['composition_a_verifier']; cas.append(r)
r=R('Bouillon', [('bouillon de légumes',1000),('carottes',400)])
assert {'celeri','gluten','soja','lait','moutarde'} <= set(r['allergenes_possibles'])
assert 'sans-gluten' in r['hashtags_refuses'] and 'sans-lactose' in r['hashtags_refuses']; cas.append(r)
r=R('Poulet grossesse sans cuisson explicite', [('filets de poulet',600),('riz',200)], etapes='Fais cuire le poulet.')
assert 'grossesse' in r['hashtags_refuses']; cas.append(r)
r=R('Poulet grossesse cuisson à cœur', [('filets de poulet',600),('riz',200)])
assert '#grossesse' in r['hashtags'] and '#diabete' in r['hashtags'] and '#sans-gluten' in r['hashtags']; cas.append(r)
r=R('Diabète sucre', [('riz',200),('sucre',40)]); assert 'diabete' in r['hashtags_refuses']; cas.append(r)
r=R('Diabète riz énorme', [('riz',600)]); assert 'glucides' in r['hashtags_refuses']['diabete']; cas.append(r)
r=R('Multi-maladies tofu légumes', [('tofu ferme',400),('courgettes',400),('carottes',200),('huile d’olive',14)])
assert {'#sans-gluten','#coeliaque','#sans-lactose','#diabete','#grossesse','#vegetarien','#vegan','#leger'} <= set(r['hashtags']), r; cas.append(r)
r=R('Ingrédient inconnu', [('aliment mystère',100),('riz',200)])
assert r['ingredients_inconnus'] and 'sans-gluten' in r['hashtags_refuses']; cas.append(r)
out = pathlib.Path(__file__).parent.parent/'docs/prototype-aliments/resultats-tests-pieges.json'
out.write_text(json.dumps(cas, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'{len(cas)}/{len(cas)} cas pièges OK')
for r in cas: print(r['titre'], '=>', ' '.join(r['hashtags']) or '(aucun)', '| certains:', r['allergenes_certains'], '| possibles:', r['allergenes_possibles'])
