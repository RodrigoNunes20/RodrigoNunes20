"use strict";
const $ = selector => document.querySelector(selector);
const node = (tag, text, className) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  return el;
};
const formatDate = n => n == null ? "—" : new Date(n*1000).toLocaleString("pt-BR");
const formData = form => Object.fromEntries(new FormData(form));
let selectedId = null;
async function api(path, data) {
  const response = await fetch("/api/" + path, data ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)
  } : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.erro || "Falha de comunicação");
  return result;
}
function message(text="", error=false) {
  $("#message").textContent = text;
  $("#message").classList.toggle("error", error);
}
async function act(fn) {
  try { await fn(); } catch (err) { message(err.message, true); }
}
async function refresh() {
  const params = new URLSearchParams(formData($("#filters")));
  const [m, tickets, assets, movements] = await Promise.all([
    api("metrics"),api("tickets?"+params),api("assets"),api("movements")]);
  $("#metrics").replaceChildren(...[
    ["Chamados",m.total],["Pendentes",m.pending],["Vencidos",m.overdue],
    ["Resolvidos",m.resolved],["Dentro do SLA",m.sla==null?"—":m.sla+"%"]
  ].map(([label,value])=>{
    const div=node("div",null,"metric"+(label==="Vencidos"&&value?" warn":""));
    div.append(node("small",label),node("b",value)); return div;
  }));
  const select=$("#createTicket [name=asset]");
  const previous=select.value;
  select.replaceChildren(...assets.map(a=>new Option(a.code+" · "+a.team,a.code)));
  if(assets.some(a=>a.code===previous)) select.value=previous;
  $("#rows").replaceChildren(...tickets.map(t=>{
    const tr=node("tr"), title=node("td");
    title.append(node("b","#"+t.id+" "+t.title),node("small",t.asset+" · "+t.category));
    const priority=node("td"); priority.append(node("span",t.priority,"pill"));
    const state=node("td",t.overdue?"Vencido":t.state,t.overdue?"overdue":"");
    const detail=node("td"), button=node("button","Abrir");
    button.type="button";button.onclick=()=>act(()=>showDetail(t.id));
    detail.append(button);
    tr.append(title,priority,node("td",formatDate(t.deadline)),state,node("td",t.owner||"—"),detail);
    return tr;
  }));
  if(!tickets.length){
    const row=node("tr"), cell=node("td","Nenhum chamado encontrado.");cell.colSpan=6;row.append(cell);$("#rows").append(row);
  }
  $("#assetList").replaceChildren(...assets.map(a=>{
    const box=node("div",null,"asset"), info=node("div");
    info.append(node("b",a.code+" · "+a.kind),node("p",a.team+" · "+a.pending+" pendentes"));
    const form=node("form");
    for(const [name,label] of [["team","Novo setor"],["actor","Responsável"]]){
      const l=node("label",label),input=node("input");input.name=name;input.required=true;input.maxLength=160;l.append(input);form.append(l);
    }
    form.append(node("button","Transferir"));
    form.onsubmit=e=>{e.preventDefault();act(async()=>{await api("assets/"+encodeURIComponent(a.code)+"/move",formData(form));await refresh();message("Movimentação registrada.");});};
    box.append(info,form);return box;
  }));
  $("#movements").replaceChildren(...movements.map(m=>node("p",m.asset+" · "+m.previous+" → "+m.next+" · "+m.actor+" · "+formatDate(m.at))));
  if(!movements.length)$("#movements").append(node("p","Sem movimentações registradas."));
  if(selectedId!==null)await showDetail(selectedId,false);
}
async function showDetail(id, scroll=true) {
  const t=await api("tickets/"+id), detail=$("#detail");selectedId=id;
  const close=node("button","Fechar detalhes");close.onclick=()=>{selectedId=null;detail.hidden=true;};
  detail.replaceChildren(node("h2","#"+t.id+" · "+t.title),node("p",t.state+" · "+t.requester+" · "+t.priority),node("p",t.description),close,node("h3","Histórico"));
  for(const e of t.events){
    const event=node("div",null,"event");event.append(node("b",e.action+" · "+e.actor),node("p",e.note),node("small",formatDate(e.at)));detail.append(event);
  }
  if(t.state!=="Resolvido"){
    const form=node("form"),action=node("select");
    action.name="action";
    const choices=t.state==="Aberto"?[["assume","Assumir"],["note","Adicionar nota"]]:[["note","Adicionar nota"],["resolve","Resolver"]];
    action.replaceChildren(...choices.map(([value,label])=>new Option(label,value)));
    const label=node("label","Ação");label.append(action);form.append(label);
    for(const [name,caption] of [["actor","Técnico"],["note","Registro da ação / solução"]]){
      const l=node("label",caption), input=node(name==="note"?"textarea":"input");input.name=name;input.required=true;input.maxLength=name==="note"?2000:160;if(name==="actor")input.value=t.owner||"";l.append(input);form.append(l);
    }
    form.append(node("button","Salvar registro","primary"));
    form.onsubmit=e=>{e.preventDefault();act(async()=>{await api("tickets/"+id+"/events",formData(form));await refresh();message("Histórico atualizado.");});};
    detail.append(form);
  }
  detail.hidden=false;
  if(scroll)detail.scrollIntoView({behavior:"smooth",block:"start"});
}
for(const [selector,path] of [["#createTicket","tickets"],["#createAsset","assets"]]){
  $(selector).onsubmit=e=>{e.preventDefault();const form=e.currentTarget;act(async()=>{await api(path,formData(form));form.reset();await refresh();message("Registro criado.");});};
}
$("#filters").onsubmit=e=>{e.preventDefault();act(refresh);};
for(const [button,showAssets] of [["#showTickets",false],["#showAssets",true]]){
  $(button).onclick=()=>{$("#tickets").hidden=showAssets;$("#assets").hidden=!showAssets;$("#showTickets").classList.toggle("current",!showAssets);$("#showAssets").classList.toggle("current",showAssets);};
}
act(refresh);
