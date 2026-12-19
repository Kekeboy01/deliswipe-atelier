import json, math
from pathlib import Path
T=json.loads((Path(__file__).resolve().parents[1]/"data/table-textures-448.json").read_text(encoding="utf-8"))
AXES=T["axes"]; A=T["aliments"]
def cos(a,b):
    va=[A[a]["texture"][x] for x in AXES]; vb=[A[b]["texture"][x] for x in AXES]
    return sum(x*y for x,y in zip(va,vb))/math.sqrt(sum(x*x for x in va)*sum(y*y for y in vb))
def score(a,b):
    # texture 55, rôle 20, forme 15, cuisson 10 (proxys texte, à raffiner)
    role=1.0 if A[a]["role"]==A[b]["role"] else (0.5 if A[a]["role"].split("_")[0]==A[b]["role"].split("_")[0] else 0.0)
    forme=1.0 if A[a]["forme"]==A[b]["forme"] else 0.4
    mots_a=set(A[a]["cuissons"].replace(","," ").split()); mots_b=set(A[b]["cuissons"].replace(","," ").split())
    cuisson=len(mots_a&mots_b)/max(1,len(mots_a|mots_b))
    return round(0.55*cos(a,b)+0.20*role+0.15*forme+0.10*cuisson,3)
def verdict(s): return "reconstituer" if s>=0.70 else ("confirmation seulement" if s>=0.55 else "refuser, plat dénaturé")
if __name__=="__main__":
    cas=[("thon","poulet émincé"),("thon","champignons de Paris"),("thon en conserve","émincé de poulet"),
    ("bœuf haché","poulet haché"),("crème fraîche","lait de coco"),("saumon","champignons de Paris"),
    ("moules","cabillaud"),("endive","poireaux"),("haricots rouges","pois chiches"),
    ("tortillas","pains pita"),("chapelure","flocons d’avoine"),("tofu ferme","filets de poulet"),
    ("crevettes","poulet émincé"),("fromage de chèvre frais","mozzarella")]
    for a,b in cas:
        s=score(a,b); print(f"{a} -> {b} : {s:.2f} {verdict(s)} (texture cos {cos(a,b):.2f})")
