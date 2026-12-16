/* DeliSwipe — MES NOTES SUR UNE RECETTE (6.11.3)
   Demande de Jérémy : une case pour noter soi-même (ex. « j'ai mis du sanglier à la place du porc : une tuerie »).
   Une note par recette, gardée sur ce téléphone (localStorage sr517_notesRecettes), clé = titre d'origine du plat
   (un plat assemblé garde sa note quel que soit l'accompagnement choisi). Rien n'est envoyé au serveur. */
(function(root){
if(typeof state==='undefined'||typeof root.modal!=='function')return;
const S=state,doc=root.document,K='sr517_notesRecettes';
let N={};try{N=JSON.parse(root.localStorage.getItem(K)||'{}')||{}}catch(e){}
const sauver=()=>{try{root.localStorage.setItem(K,JSON.stringify(N))}catch(e){}};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function cle(r){if(!r)return '';const m=r[11]||{};if(m.plat_type&&m.plat_type.id)return 'plat:'+m.plat_type.id;try{const b=root.SRAssemblage&&root.SRAssemblage.base&&root.SRAssemblage.base(r);if(b&&b[11]&&b[11].plat_type)return 'plat:'+b[11].plat_type.id}catch(e){}return (r._sr&&r._sr.t)||r[1]}
function boite(r){const k=cle(r),t=N[k]||'';
 return `<section class="panel note7"><label for="note7" class="note7-t">📝 Mes notes</label><textarea id="note7" data-note7="${esc(k)}" rows="${t?4:2}" maxlength="2000" placeholder="Ce que tu as changé, ce que tu referais… ex. avec du sanglier à la place du porc">${esc(t)}</textarea><small class="muted note7-ok" aria-live="polite">${t?'Gardée sur ton téléphone.':''}</small></section>`}
const m0=root.modal;root.modal=function(i){const h=m0.apply(this,arguments);try{if(S.sub6||S.cons6!=null)return h;const r=S.recipes[i];if(!r)return h;const k=h.indexOf('<div class="bar6">');return k>=0?h.slice(0,k)+boite(r)+h.slice(k):h}catch(e){return h}};
let minut=null;
doc.addEventListener('input',e=>{const t=e.target;if(!t||!t.dataset||t.dataset.note7===undefined)return;const k=t.dataset.note7,v=t.value.slice(0,2000);
 if(v.trim())N[k]=v;else delete N[k];clearTimeout(minut);minut=setTimeout(()=>{sauver();const ok=t.parentNode&&t.parentNode.querySelector('.note7-ok');if(ok)ok.textContent=v.trim()?'Gardée sur ton téléphone.':''},400)});
doc.addEventListener('blur',e=>{const t=e.target;if(t&&t.dataset&&t.dataset.note7!==undefined){clearTimeout(minut);sauver()}},true);
const st=doc.createElement('style');st.textContent='.note7{margin:.8rem 0}.note7-t{display:block;font-weight:700;margin-bottom:.4rem}.note7 textarea{width:100%;box-sizing:border-box;font:inherit;padding:.7rem;border-radius:14px;border:1px solid var(--border,#E9DCC3);background:#fff;resize:vertical}.note7-ok{display:block;margin-top:.25rem;min-height:1em}';doc.head.appendChild(st);
root.SRNotes={lire:r=>N[cle(r)]||'',cle};
})(window);
