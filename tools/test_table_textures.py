import json, sys
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parent))
from similarite_texture import score, A
assert len(A)==448
assert score("thon","poulet émincé")>=0.70
assert score("thon","champignons de Paris")<0.55
assert score("saumon","champignons de Paris")<0.55
assert score("bœuf haché","poulet haché")>=0.70
assert score("crème fraîche","lait de coco")>=0.55
assert all(len(x["texture"])==12 for x in A.values())
print("tests table textures : OK (448 aliments, thon->poulet accepté, thon/saumon->champignons refusés)")
