'use strict';
/* Reiter Training, Unterreiter Plan */
/* ---------- Training: Plan ---------- */
const planDateNow=()=>UI.planDate||(UI.planDate=TODAY());
/* Geltungsbereich: nur dieser Tag ('week') oder wiederholt über mehrere Wochen ('repeat') */
function scopeNow(){return UI.planScope==='repeat'?'repeat':'week';}
const wksFromNow=date=>Math.round((fromIso(weekStart(date))-fromIso(curWeek()))/(7*864e5));
/* Höchstens so viele Wiederholungen, wie die Planung (12 Wochen ab der aktuellen Woche) zulässt */
const repeatMax=date=>Math.max(0,Math.min(PLAN_AHEAD_WEEKS,PLAN_AHEAD_WEEKS-wksFromNow(date)));
function repeatN(date){const m=repeatMax(date);return Math.max(m?1:0,Math.min(m,Math.round(+UI.repeatN)||1));}
/* Zieltage: der gewählte Tag plus n weitere Wochen, nur heute und Zukunft (die Vergangenheit bleibt unverändert) */
function repeatDates(date){
  const n=repeatN(date);
  return Array.from({length:n+1},(_,k)=>addDays(date,7*k)).filter(d=>d>=TODAY());
}
const planSig=p=>p.kind==='rest'?'rest':JSON.stringify([p.name||'',cleanExercises(p.exercises||[])]);
/* Zieltage (ohne den gewählten Tag selbst), an denen schon ein anderer Plan gilt */
function repeatConflicts(date,doc){
  const sig=planSig(doc);
  return repeatDates(date).filter(d=>d!==date).map(d=>({d,cur:planFor(d)})).filter(x=>x.cur&&planSig(x.cur)!==sig);
}
function draftDoc(dr,key){
  if(dr.kind==='rest')return {day:key,kind:'rest',name:'Ruhetag',exercises:[]};
  return {day:key,kind:'training',name:(dr.name||'').trim()||'Training',exercises:cleanExercises(dr.exercises)};
}
function planDraft(){
  if(!UI.planDraft){
    const p=planFor(planDateNow());
    UI.planDraft=p?clone(p):{kind:'training',name:'',exercises:[]};
    UI.planBase=JSON.stringify(p||null);
    UI.planDirty=false;
  }
  return UI.planDraft;
}
function switchPlanDate(date){
  if(UI.planDirty)toast('Ungespeicherte Änderungen verworfen');
  UI.planDate=date;UI.planDraft=null;UI.planDirty=false;UI.planScope=null;
}
function cleanExercises(list){
  const one=s=>Object.assign({reps:toNum(s.reps)||0,kg:toNum(s.kg)},s.warmup?{warmup:true}:{});
  return list.map(e=>({exerciseId:e.exerciseId||null,name:e.name,timed:!!e.timed,
    sets:e.sets.filter(s=>s.warmup).map(one).concat(e.sets.filter(s=>!s.warmup).map(one))}));
}
function exOptions(ex){
  let found=false;
  const opts=S.exercises.map(e=>{
    const sel=ex.exerciseId?e.id===ex.exerciseId:e.name===ex.name;
    if(sel)found=true;
    return '<option value="'+esc(e.id)+'"'+(sel?' selected':'')+'>'+esc(e.name)+'</option>';
  }).join('');
  return found?opts:'<option value="__cur" selected>'+esc(ex.name)+'</option>'+opts;
}
function planView(){
  const ws=viewWeek();
  let date=planDateNow();
  if(weekStart(date)!==ws){
    UI.planDate=date=addDays(ws,DOW.indexOf(dowKey(date)));UI.planScope=null;
    UI.planDraft=null;UI.planDirty=false;
  }
  const key=dowKey(date),dr=planDraft(),rest=dr.kind==='rest';
  const hasEntry=!!planFor(date),missing=!hasEntry&&!UI.planDirty;
  const scope=scopeNow(),nRep=repeatN(date),maxRep=repeatMax(date),ds=scope==='repeat'?repeatDates(date):[date];
  const dateTxt=DOW_LONG[key]+', '+fromIso(date).getDate()+'. '+MONTHS[fromIso(date).getMonth()];
  const chips=DOW.map((k,i)=>{
    const d=addDays(ws,i),p=planFor(d),nm=p?(p.kind==='rest'?'Ruhetag':p.name):'Kein Eintrag';
    return '<button type="button" class="dc'+(d===TODAY()?' today':'')+(p?'':' none')+'" data-act="plan-day" data-d="'+d+'" aria-pressed="'+(d===date)+'"><span class="kicker">'+DOW_LONG[k]+' '+dayNum(d)+'</span><b>'+esc(nm)+'</b></button>';
  }).join('');
  const modeBtn=(a,l,on)=>'<button type="button" data-act="'+a+'" aria-pressed="'+on+'">'+l+'</button>';
  let top;
  {
    let hint;
    if(scope==='week')hint='Gilt nur für '+esc(dateTxt)+'.';
    else if(!ds.length)hint='Alle gewählten Tage liegen in der Vergangenheit. Dort wird nichts geändert.';
    else hint='Gilt für '+esc(shortDate(ds[0]))+' bis '+esc(shortDate(ds[ds.length-1]))+' ('+ds.length+(ds.length===1?' Woche':' Wochen')+', jeweils '+DOW_LONG[key]+'). '
      +(date<TODAY()?'Vergangene Tage bleiben unverändert. ':'')+'Vorhandene Pläne an diesen Tagen werden überschrieben, das bestätigst du beim Speichern.';
    top='<section class="pe"><div style="display:flex;flex-wrap:wrap;gap:12px 14px;align-items:flex-end">'
      +'<div style="flex:1 1 240px;min-width:0"><label class="lbl" for="pe-name">Name des Trainings am '+esc(dateTxt)+'</label><input class="field" id="pe-name" data-live="pname" value="'+esc(rest?'Ruhetag':dr.name)+'" placeholder="Zum Beispiel: Push Day A"'+(rest||missing?' disabled':'')+'></div>'
      +'<div class="seg" role="group" aria-label="Art des Tages">'+modeBtn('pe-mode-own','Training',!rest&&!missing)+modeBtn('pe-mode-rest','Ruhetag',rest)+'</div></div>'
      +'<div class="scope"><span class="kicker">Gilt für</span><div class="seg" role="group" aria-label="Geltungsbereich">'
        +'<button type="button" data-act="plan-scope" data-v="week" aria-pressed="'+(scope==='week')+'">Nur diese Woche</button>'
        +'<button type="button" data-act="plan-scope" data-v="repeat" aria-pressed="'+(scope==='repeat')+'"'+(maxRep<1?' disabled title="Weiter als 12 Wochen im Voraus kann nicht geplant werden"':'')+'>Wiederholen</button></div>'
        +(scope==='repeat'&&maxRep>=1?'<div class="rep"><button type="button" class="iconb" data-act="rep-dec" aria-label="Eine Wiederholung weniger"'+(nRep<=1?' disabled':'')+'>–</button>'
          +'<input class="field" id="rep-n" inputmode="numeric" data-bind="rep-n" value="'+nRep+'" aria-label="Anzahl Wiederholungen (maximal '+maxRep+')">'
          +'<button type="button" class="iconb" data-act="rep-inc" aria-label="Eine Wiederholung mehr"'+(nRep>=maxRep?' disabled':'')+'>+</button><span class="repl">mal wiederholen</span></div>':'')
        +'<p class="hint">'+hint+'</p></div>'
      +'</section>';
  }
  let body='';
  if(missing){
    body='<section class="pe"><div class="empty"><b>Kein Eintrag</b>An diesem Tag fehlt ein Eintrag. Sobald du etwas wählst, erscheint hier der Plan.</div></section>';
  }else if(rest){
    body='<section class="pe"><div class="empty"><b>Ruhetag</b>An diesem Tag steht kein Training im Plan. Wähle „Training“, um das zu ändern.</div></section>';
  }else{
    body=dr.exercises.map((ex,i)=>{
      const nWork=ex.sets.filter(x=>!x.warmup).length,nWarm=ex.sets.length-nWork;
      const sets=ex.sets.map((s,j)=>{
        const nm=s.warmup?'Aufwärmsatz '+(j+1):'Satz '+workNo(ex.sets,j);
        return (s.warmup?'<span class="sn aw" title="Aufwärmsatz">AW</span>':'<span class="sn">'+workNo(ex.sets,j)+'</span>')
        +'<input class="field" inputmode="decimal" aria-label="'+(ex.timed?'Sekunden':'Wiederholungen')+' '+nm+'" data-bind="pe-set" data-f="reps" data-i="'+i+'" data-j="'+j+'" value="'+esc(inputNum(s.reps))+'">'
        +'<input class="field" inputmode="decimal" aria-label="Gewicht '+nm+'" data-bind="pe-set" data-f="kg" data-i="'+i+'" data-j="'+j+'" value="'+esc(inputNum(s.kg))+'" placeholder="–">'
        +'<button type="button" class="iconb" data-act="pe-set-rm" data-i="'+i+'" data-j="'+j+'" aria-label="'+nm+' entfernen"'+(!s.warmup&&nWork<2?' disabled':'')+'>–</button>';
      }).join('');
      const grip=dr.exercises.length<2?'':'<button type="button" class="exdrag" data-drag="'+i+'" aria-label="'+esc(ex.name)+' verschieben" title="Zum Verschieben ziehen (oder Pfeil hoch/runter)">'+I.grip+'</button>';
      return '<section class="pe pex" data-i="'+i+'"><div class="pe-h">'+grip
        +'<div class="gr"><span class="kicker">Übung '+(i+1)+'</span><select class="field" data-bind="pe-ex" data-i="'+i+'" aria-label="Übung '+(i+1)+'">'+exOptions(ex)+'</select></div>'
        +'<button type="button" class="iconb" data-act="pe-ex-rm" data-i="'+i+'" aria-label="Übung entfernen">'+I.close+'</button></div>'
        +'<div class="pe-sets"><span class="hd">Satz</span><span class="hd">'+(ex.timed?'Sekunden':'Wiederholungen')+'</span><span class="hd">Gewicht kg</span><span></span>'+sets+'</div>'
        +'<div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn sm" data-act="pe-set-add" data-i="'+i+'">+ Satz</button>'
        +'<button type="button" class="btn sm" data-act="pe-warm-add" data-i="'+i+'">+ Aufwärmsatz</button></div>'
        +(nWarm?'<p class="awnote">AW = Aufwärmsatz. Im Training bekommt er statt RPE den Anteil am Arbeitsgewicht und zählt nicht zu Volumen und Sätzen.</p>':'')+'</section>';
    }).join('');
    body='<div class="stack" id="pe-list">'+body+'</div>';
    body+='<button type="button" class="btn dash" data-act="pe-ex-add">+ Übung aus der Bibliothek hinzufügen</button>';
  }
  const nEx=rest||missing?0:dr.exercises.length,nSets=rest||missing?0:planSets(dr),nWarmAll=rest||missing?0:dr.exercises.reduce((a,e)=>a+e.sets.filter(s=>s.warmup).length,0);
  const sum=missing?'':'<span class="sum" id="pe-sum">'+nEx+(nEx===1?' Übung':' Übungen')+' · '+nSets+(nSets===1?' Satz':' Sätze')+(nWarmAll?' + '+nWarmAll+' AW':'')+'</span>';
  const foot='<div class="pe-foot"><button type="button" class="btn pri" data-act="plan-save"'+(missing||(scope==='repeat'&&!ds.length)?' disabled':'')+'>'+(scope==='repeat'?'Plan für '+DOW_LONG[key]+' speichern ('+ds.length+(ds.length===1?' Woche':' Wochen')+')':'Plan für '+DOW_LONG[key]+' speichern')+'</button>'
      +(hasEntry?(UI.confirmDel==='plan:'+date?'<button type="button" class="btn armed" data-confirm data-act="plan-del">Eintrag wirklich löschen?</button>':'<button type="button" class="btn" data-confirm data-act="plan-del">Eintrag löschen</button>'):'')+sum+'</div>';
  return weekNavHtml()+'<div class="daychips" role="group" aria-label="Wochentage">'+chips+'</div>'
    +'<div class="stack">'+top+body+foot+'</div>';
}
const dirty=()=>{UI.planDirty=true;};
ACT['plan-day']=t=>{switchPlanDate(t.dataset.d);render();};
ACT['plan-scope']=t=>{UI.planScope=t.dataset.v==='repeat'?'repeat':'week';render();};
ACT['rep-dec']=()=>{UI.repeatN=repeatN(planDateNow())-1;render();};
ACT['rep-inc']=()=>{UI.repeatN=repeatN(planDateNow())+1;render();};
BIND['rep-n']=t=>{UI.repeatN=Math.round(toNum(t.value))||1;render();};
ACT['plan-del']=()=>{
  const date=planDateNow(),k='plan:'+date;
  if(UI.confirmDel!==k){UI.confirmDel=k;render();return;}
  UI.confirmDel=null;
  clearPlan(date);
  UI.planDraft=null;UI.planDirty=false;UI.planScope=null;
  render();toast('Eintrag für '+DOW_LONG[dowKey(date)]+', '+fromIso(date).getDate()+'. '+MONTHS[fromIso(date).getMonth()]+' gelöscht');
};
ACT['pe-mode-own']=()=>{
  const dr=planDraft();
  if(dr.kind==='rest'){dr.kind='training';if(dr.name==='Ruhetag')dr.name='';}
  dirty();render();
};
ACT['pe-mode-rest']=()=>{const dr=planDraft();dr.kind='rest';dr.name='Ruhetag';dr.exercises=[];dirty();render();};
BIND.pname=t=>{planDraft().name=t.value;dirty();};
BIND['pe-ex']=t=>{
  const dr=planDraft(),ex=dr.exercises[+t.dataset.i];
  if(!ex||t.value==='__cur')return;
  const lib=S.exercises.find(e=>e.id===t.value);
  if(lib){ex.exerciseId=lib.id;ex.name=lib.name;const was=ex.timed;ex.timed=!!lib.timed;
    if(ex.timed!==was)ex.sets.forEach(s=>{s.reps=ex.timed?(s.warmup?20:45):(s.warmup?8:10);});}
  dirty();render();
};
BIND['pe-set']=t=>{
  const dr=planDraft(),s=dr.exercises[+t.dataset.i].sets[+t.dataset.j];
  const v=toNum(t.value);
  s[t.dataset.f]=v!=null&&v>=0?v:null;t.value=inputNum(s[t.dataset.f]);dirty();
};
ACT['pe-set-add']=t=>{
  const ex=planDraft().exercises[+t.dataset.i],work=ex.sets.filter(s=>!s.warmup),last=work[work.length-1]||{reps:ex.timed?45:10,kg:null};
  ex.sets.push({reps:last.reps,kg:last.kg});dirty();render();
};
ACT['pe-warm-add']=t=>{
  const ex=planDraft().exercises[+t.dataset.i],k=leadWarm(ex.sets),first=ex.sets.find(s=>!s.warmup);
  const d=warmDefaults(ex.timed,toNum(first&&first.kg),k);
  ex.sets.splice(k,0,{reps:d.reps,kg:d.kg,warmup:true});dirty();render();
};
ACT['pe-set-rm']=t=>{
  const ex=planDraft().exercises[+t.dataset.i],s=ex.sets[+t.dataset.j];
  if(!s)return;
  if(!s.warmup&&ex.sets.filter(x=>!x.warmup).length<2)return;
  ex.sets.splice(+t.dataset.j,1);dirty();render();
};
ACT['pe-ex-rm']=t=>{planDraft().exercises.splice(+t.dataset.i,1);dirty();render();};
/* Reihenfolge im Plan ändern (Ziehen und Tastatur laufen über sortCtx in 09-training-heute.js); gespeichert wird erst mit „Plan speichern“ */
function moveRowTo(from,to){
  const a=planDraft().exercises;
  if(from===to||from<0||to<0||from>=a.length||to>=a.length)return false;
  a.splice(to,0,a.splice(from,1)[0]);
  dirty();
  return true;
}
ACT['pe-ex-add']=()=>{
  if(!S.exercises.length){toast('Lege zuerst Übungen in der Bibliothek an');UI.trainTab='library';render();return;}
  const dr=planDraft(),used=new Set(dr.exercises.map(e=>e.name));
  const lib=S.exercises.find(e=>!used.has(e.name))||S.exercises[0];
  dr.exercises.push({exerciseId:lib.id,name:lib.name,timed:!!lib.timed,sets:[1,2,3].map(()=>({reps:lib.timed?45:10,kg:null}))});
  dirty();render();
};
ACT['plan-save']=async()=>{
  const date=planDateNow(),key=dowKey(date),dr=planDraft(),scope=scopeNow();
  if(dr.kind!=='rest'&&!dr.exercises.length){toast('Füge mindestens eine Übung hinzu');return;}
  const doc=draftDoc(dr,key);
  doc.updatedAt=new Date().toISOString();
  const label=DOW_LONG[key]+', '+fromIso(date).getDate()+'. '+MONTHS[fromIso(date).getMonth()];
  if(scope==='repeat'){
    const ds=repeatDates(date);
    if(!ds.length){toast('Alle gewählten Tage liegen in der Vergangenheit');return;}
    const cf=repeatConflicts(date,doc);
    if(cf.length){
      const nm=p=>p.kind==='rest'?'Ruhetag':(p.name||'Training');
      const ok=await askConfirm({
        title:'Vorhandene Pläne überschreiben?',
        text:(cf.length===1?'An 1 Tag gilt schon ein anderer Plan.':'An '+cf.length+' Tagen gilt schon ein anderer Plan.')+' Beim Speichern werden diese ersetzt. Vergangene Tage bleiben unverändert.',
        list:cf.map(x=>[shortDate(x.d),nm(x.cur)+' → '+nm(doc)]),
        ok:'Überschreiben'
      });
      if(!ok)return;
    }
    ds.forEach(d=>{const x=clone(doc);x.day=dowKey(d);putPlan(d,x);});
    UI.planDraft=null;UI.planDirty=false;
    render();toast('Plan für '+DOW_LONG[key]+' gespeichert: '+ds.length+(ds.length===1?' Woche':' Wochen')+' bis '+shortDate(ds[ds.length-1]));
    return;
  }
  putPlan(date,doc);
  UI.planDraft=null;UI.planDirty=false;
  render();toast('Plan für '+label+' gespeichert');
};
