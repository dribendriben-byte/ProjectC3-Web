"""C3 0.20.5: three online slots, independent offline slots and expanded GM UI.
Run after ui_020.py and races_0204.py against the pinned original alpha.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=Path(sys.argv[2])
s=p.read_text(encoding="utf-8")
def edit(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError("Slots bridge anchor mismatch: "+a[:100])
    s=s.replace(a,b,1)
edit('  async function refresh(){', '''  // Character identity is fixed for the lifetime of an entered game.
  let slotRows=[], onlineAllowed=false, offlineAccount="device", offlineRow=null, offlineSaveKey=null, formMode=null, offlineSaveError="";
  const scopedNames={c3_save:"save",c3_world_tick:"tick",c3_social:"social",c3_raid:"raid",c3_leave:"leave"};
  const rawRpc=rpc;
  async function slotApi(action,payload={}){return rawRpc("c3_slots_0205",{p_action:action,p_payload:payload});}
  async function selectedRpc(name,args={}){
    if(!scopedNames[name])return rawRpc(name,args);
    if(!active||!character?.id)throw Error("Character unavailable");
    const payload={...args,id:character.id};
    if(name==="c3_save")payload.revision=character.revision;
    const result=await slotApi(scopedNames[name],payload);
    if(name==="c3_save")character.revision=result.revision;
    return result;
  }
  const slotBox=document.createElement("div");slotBox.id="c3-online-slots";slotBox.hidden=true;
  by("c3character").before(slotBox);
  const offlineBox=document.createElement("div");offlineBox.id="c3-offline-slots";
  offlineBox.innerHTML="<h3>Офлайн · 3 локальных слота</h3>";
  const offlineRows=document.createElement("div");offlineBox.append(offlineRows);
  ui.before(offlineBox);
  const slotCss=document.createElement("style");
  slotCss.textContent="#c3-online-slots,#c3-offline-slots{margin:12px 0;text-align:left}#c3-online-slots article,#c3-offline-slots article{padding:10px;margin:7px 0;background:#252017;border:1px solid #9d8255;border-radius:8px;color:#f0e4c9}#c3-online-slots button,#c3-offline-slots button{margin:4px 4px 0 0;padding:8px;font-size:13px;width:auto}#c3-online-slots button:disabled,#c3-offline-slots button:disabled{opacity:.45}#c3character select:disabled{opacity:.55}#c3admin .gm-actions{display:flex;flex-wrap:wrap;gap:4px}#c3admin .gm-actions button{width:auto;font-size:12px}#c3admin pre{white-space:pre-wrap;word-break:break-word;max-height:220px;overflow:auto;font-size:11px}";
  document.head.append(slotCss);
  function makeButton(label,fn){const b=document.createElement("button");b.type="button";b.textContent=label;b.onclick=guarded(fn);return b;}
  function offlineKey(){return offlineSaveKey||("c3-offline-slots-0205:"+offlineAccount);}
  function readOffline(){
    try{const value=JSON.parse(localStorage.getItem(offlineKey())||"[]");return Array.isArray(value)?value:[];}catch(_){return [];}
  }
  function writeOffline(rows){localStorage.setItem(offlineKey(),JSON.stringify(rows));}
  function openSlotForm(mode,scope,slot,row=null){
    formMode={mode,scope,slot,row};by("c3character").hidden=false;
    by("c3name").value=row?.name||"";
    by("c3race").value=row?.race||Object.keys(races)[0];setDisc();
    if(row)by("c3discipline").value=row.discipline;
    by("c3gender").value=row?.gender||"male";
    by("c3appearance").value=String(row?.appearance||0);
    by("c3race").disabled=mode==="edit";by("c3discipline").disabled=mode==="edit";
    by("c3create").textContent=mode==="edit"?"Сохранить внешность":"Создать героя";
    by("c3character").scrollIntoView({block:"nearest"});
    msg((scope==="online"?"ONLINE":"OFFLINE")+" · слот "+slot);
  }
  function closeSlotForm(){formMode=null;by("c3character").hidden=true;by("c3race").disabled=false;by("c3discipline").disabled=false;}
  function renderSlots(target,rows,scope){
    target.replaceChildren();
    for(let slot=1;slot<=3;slot++){
      const r=rows.find(x=>x.slot===slot);
      const article=document.createElement("article"),title=document.createElement("div");
      title.textContent=r?("Слот "+slot+" · "+r.name+" · "+r.race+" · "+r.discipline+(r.banned?" · БЛОКИРОВКА":"")):("Слот "+slot+" · свободен");
      article.append(title);
      if(!r)article.append(makeButton("Создать",()=>openSlotForm("create",scope,slot)));
      else{
        const enter=makeButton("Играть",()=>{if(r.banned)return;closeSlotForm();if(scope==="online"){character=r;offlineRow=null;active=true;}else{offlineSaveKey=offlineKey();offlineRow=r;character=null;active=false;}play.click();});
        const modify=makeButton("Редактировать",()=>openSlotForm("edit",scope,slot,r));
        const remove=makeButton("Удалить",async()=>{
          const name=prompt("Для удаления введи имя персонажа: "+r.name);
          if(name!==r.name)return;
          if(scope==="online"){await slotApi("delete",{id:r.id,confirm:name});await refresh();}
          else{writeOffline(readOffline().filter(x=>x.id!==r.id));renderOffline();}
          msg("Персонаж удалён."+ (scope==="online"?" GM может восстановить его.":""));
        });
        enter.disabled=modify.disabled=remove.disabled=!!r.banned;
        article.append(enter,modify,remove);
      }
      target.append(article);
    }
  }
  function renderOffline(){renderSlots(offlineRows,readOffline(),"offline");}
  const cancel=document.createElement("button");cancel.type="button";cancel.textContent="Отмена";cancel.onclick=closeSlotForm;by("c3character").append(cancel);
  // Keep the engine's existing launch button as an internal trigger only.
  // The player must enter through an explicit online or new offline slot.
  play.hidden=true;
  play.style.setProperty("display","none","important");
  play.setAttribute("aria-hidden","true");
  play.tabIndex=-1;
  play.addEventListener("click",event=>{
    if((active&&character?.id)||offlineRow?.id)return;
    event.preventDefault();
    event.stopImmediatePropagation();
    msg("Выбери персонажа в одном из слотов.");
  },true);
  async function refresh(){''')
edit('    character=null;if(!session)return;', '''    if(active||offlineRow)return;\n    character=null;onlineAllowed=false;slotBox.hidden=true;closeSlotForm();
    offlineAccount=session?.user?.id||"device";renderOffline();
    if(!session)return;''')
edit('''    character=await rpc("c3_my_character");
    by("c3gm").hidden=!(await rpc("c3_is_gm"));
    by("c3character").hidden=!!character;
    if(character?.banned){msg("Персонаж заблокирован.");return;}
    by("c3enter").hidden=!character;
    msg(character?character.name+" · "+character.race+" · "+character.discipline:"Создай персонажа.");''','''    onlineAllowed=true;
    slotRows=await slotApi("list");
    by("c3gm").hidden=!(await rpc("c3_is_gm"));
    slotBox.hidden=false;renderSlots(slotBox,slotRows,"online");
    msg("Выбери персонажа · "+slotRows.length+"/3");''')
edit('''    await rpc("c3_create_character",{p_name:by("c3name").value.trim(),p_race:by("c3race").value,p_discipline:by("c3discipline").value,p_gender:by("c3gender").value,p_appearance:Number(by("c3appearance").value)});await refresh();''','''    if(!formMode)throw Error("Выбери слот");
    const mode=formMode;
    const data={name:by("c3name").value.trim(),race:by("c3race").value,discipline:by("c3discipline").value,gender:by("c3gender").value,appearance:Number(by("c3appearance").value),slot:mode.slot};
    if(!/^[\\p{L}\\p{N}_-]{3,24}$/u.test(data.name))throw Error("Имя: 3–24 буквы, цифры, _ или -");
    if(mode.scope==="online"){
      if(!onlineAllowed)throw Error("Аккаунт не одобрен");
      await slotApi(mode.mode==="edit"?"edit":"create",mode.row?{...data,id:mode.row.id}:data);
      await refresh();
    }else{
      const rows=readOffline();
      if(rows.some(x=>x.name.toLowerCase()===data.name.toLowerCase()&&x.id!==mode.row?.id))throw Error("Имя уже занято");
      if(mode.mode==="edit"){
        const row=rows.find(x=>x.id===mode.row?.id);if(!row)throw Error("Персонаж не найден");
        Object.assign(row,{name:data.name,gender:data.gender,appearance:data.appearance});
      }else{
        if(rows.length>=3||rows.some(x=>x.slot===mode.slot))throw Error("Слот уже занят");
        rows.push({...data,id:crypto.randomUUID(),progress:{},region:"field",x:-5,z:1.7});
      }
      writeOffline(rows);closeSlotForm();renderOffline();msg("Офлайн персонаж сохранён");
    }''')
# Use the new explicit-identity RPC for every gameplay operation, including pagehide.
for name in ["c3_save","c3_world_tick","c3_social","c3_raid","c3_leave"]:
    s=s.replace('rpc("'+name+'"','selectedRpc("'+name+'"')
# Prevent late old save from retrying forever on revision conflict.
s=s.replace('if(e.message.includes("unavailable")){blocked=true;', 'if(/unavailable|Save conflict/i.test(e.message)){blocked=true;')
edit('character:()=>active?JSON.stringify(character):""','character:()=>active?JSON.stringify(character):(offlineRow?JSON.stringify(offlineRow):"")')
edit('''save:(progress,region,x,z)=>{if(active&&!blocked){try{pendingSave={p_progress:JSON.parse(progress),p_region:region,p_x:x,p_z:z};void flush();}catch(e){report("Ошибка формата сохранения");}}},''','''save:(progress,region,x,z)=>{if(active&&!blocked){try{pendingSave={p_progress:JSON.parse(progress),p_region:region,p_x:x,p_z:z};void flush();}catch(e){report("Ошибка формата сохранения");}}else if(offlineRow){try{const rows=readOffline();const row=rows.find(r=>r.id===offlineRow.id);if(!row)throw Error("Offline slot removed");Object.assign(row,{progress:JSON.parse(progress),region,x,z});writeOffline(rows);offlineRow=row;offlineSaveError="";return true;}catch(e){offlineSaveError=e.message;console.error(e);return false;}}return true;},''')
edit('    if(!ack?.ok)throw Error(ack?.message||"Игра не подтвердила сохранение.");','    if(!ack?.ok)throw Error(ack?.message||"Игра не подтвердила сохранение.");\n    if(offlineRow&&offlineSaveError)throw Error("Локальное сохранение: "+offlineSaveError);')
# Expand current GM screen using new server-authorized commands, not client-side role flags.
start=s.index('  by("c3gm").onclick=guarded(async()=>{')
end=s.index('  const banner=',start)
s=s[:start]+'''  by("c3gm").onclick=guarded(async()=>{
    const admin=(action,payload={})=>rawRpc("c3_gm_0205",{p_action:action,p_payload:payload});
    const rows=await admin("list"),box=by("c3admin");box.hidden=false;box.replaceChildren();
    const title=document.createElement("h4");title.textContent="GM · онлайн "+rows.filter(r=>r.online).length+" · персонажей "+rows.filter(r=>!r.deleted_at).length;box.append(title);
    const search=document.createElement("input");search.placeholder="Поиск имени / расы";
    const filter=document.createElement("select");for(const [id,label]of [["all","Все"],["online","Онлайн"],["offline","Офлайн"],["banned","Заблокированные"],["deleted","Удалённые"]]){const o=document.createElement("option");o.value=id;o.textContent=label;filter.append(o);}
    const table=document.createElement("div");box.append(search,filter,makeButton("Журнал GM",async()=>{const pre=document.createElement("pre");pre.textContent=JSON.stringify(await admin("audit"),null,2);box.append(pre);}),table);
    const render=()=>{
      table.replaceChildren();
      for(const r of rows){
        if(![r.name,r.race,r.discipline].join(" ").toLowerCase().includes(search.value.toLowerCase()))continue;
        if(filter.value==="online"&&!r.online||filter.value==="offline"&&(r.online||r.deleted_at)||filter.value==="banned"&&!r.banned||filter.value==="deleted"&&!r.deleted_at)continue;
        const line=document.createElement("article"),heading=document.createElement("div"),actions=document.createElement("div");actions.className="gm-actions";
        heading.textContent=r.name+" · "+r.race+" · слот "+r.slot+" · XP "+(r.progress?.total_xp??1)+" · адена "+(r.progress?.adena??0)+" · "+(r.deleted_at?"Удалён":r.online?"ONLINE":"offline");
        line.append(heading,actions);
        const action=(label,cmd,args={})=>{actions.append(makeButton(label,async()=>{if(!confirm(label+" — "+r.name+"?"))return;await admin(cmd,{id:r.id,...args});by("c3gm").click();}));};
        actions.append(makeButton("Данные",()=>{const pre=document.createElement("pre");pre.textContent=JSON.stringify({region:r.region,x:r.x,z:r.z,progress:r.progress},null,2);line.append(pre);}));
        if(r.deleted_at){action("Восстановить","restore");}
        else{
          action(r.banned?"Разбан":"Бан","ban",{banned:!r.banned});
          if(!r.online){
            action("В стартовую точку","home");
            actions.append(makeButton("Переименовать",async()=>{const name=prompt("Новое имя",r.name);if(!name)return;await admin("rename",{id:r.id,name});by("c3gm").click();}));
            for(const [label,cmd]of [["Выдать XP","grant_xp"],["Выдать адену","grant_adena"]])actions.append(makeButton(label,async()=>{const amount=Number(prompt(label+" (1–1000000)"));if(!Number.isInteger(amount)||amount<1||amount>1000000)return;if(!confirm(label+" "+amount+" для "+r.name+"?"))return;await admin(cmd,{id:r.id,amount});by("c3gm").click();}));
          }
        }
        table.append(line);
      }
    };
    search.oninput=render;filter.onchange=render;render();
  });
''' +s[end:]
# Offline slot list is usable even if CDN authentication initialization fails.
edit('  import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.49.4/+esm")','  renderOffline();\n  import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.49.4/+esm")')
p.write_text(s,encoding="utf-8")
print("C3 slots 0205: browser integration ready")
