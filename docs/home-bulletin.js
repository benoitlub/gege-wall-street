(function(){
const set=(id,value)=>{document.getElementById(id).textContent=value};
const eur=v=>v.toLocaleString('fr-FR',{style:'currency',currency:'EUR',minimumFractionDigits:2,maximumFractionDigits:4});
const signed=v=>(v>0?'+':'')+eur(v);
const day=t=>new Intl.DateTimeFormat('fr-CA',{timeZone:'Europe/Paris',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(t*1000));
async function get(name){const r=await fetch('./'+name+'.json',{cache:'no-store'});if(!r.ok)throw Error('Rapport indisponible');return r.json()}
async function refresh(){
try{
const f=await get('forward'),t=f.treasury;
if(f.mode!=='paper_only'||t.real_money!==false)throw Error('Mode non vérifié');
const vals=['capital','reserve','payable','paid'].map(k=>{if(t[k]==null||t[k]==='')throw Error('Valeur manquante');return Number(t[k])});
if(vals.some(v=>!Number.isFinite(v)))throw Error('Valeur invalide');
const total=vals.reduce((a,b)=>a+b,0);
set('bullet-capital',eur(total));set('bullet-total',signed(total-20));
const now=Date.now()/1000,stamp=Number(f.observed_at);
if(!Number.isFinite(stamp)||stamp>now||stamp<=0)throw Error('Date invalide');
const today=day(now),events=f.events.filter(e=>e.action==='close'&&Number.isFinite(e.timestamp)&&e.timestamp<=now&&day(e.timestamp)===today);
if(day(stamp)===today&&events.every(e=>e.net!=null&&e.net!==''&&Number.isFinite(Number(e.net)))){
set('bullet-day',signed(events.reduce((a,e)=>a+Number(e.net),0)));
set('bullet-wins',events.filter(e=>Number(e.net)>0).length+' / '+events.length);
}else{set('bullet-day','—');set('bullet-wins','—')}
set('bullet-time','Rapport du '+new Date(stamp*1000).toLocaleString('fr-FR',{timeZone:'Europe/Paris'})+(now-stamp>7200?' · données anciennes':'')+' · simulation, hors valorisation des positions ouvertes.');
}catch(e){for(const id of ['bullet-capital','bullet-total','bullet-day','bullet-wins'])set(id,'—');set('bullet-time','Rapport indisponible. Aucun chiffre estimé.')}
try{const g=await get('quantum_gauss'),p=g.prospective;if(!p||!Number.isInteger(p.resolved_rounds))throw Error();set('bullet-learning','Gauss : '+p.resolved_rounds+' prévisions évaluées sur des données ultérieures. Rentabilité non démontrée.')}catch{set('bullet-learning','Apprentissage : bilan indisponible.')}
}
refresh();setInterval(refresh,60000);
})();