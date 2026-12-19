"use strict";
const by = id => document.getElementById(id);
const ns = "http://www.w3.org/2000/svg";
function shape(tag, attrs) {
  const result = document.createElementNS(ns, tag);
  for (const [k,v] of Object.entries(attrs)) result.setAttribute(k,v);
  return result;
}
function draw(rows, alerts) {
  const svg = shape("svg", {viewBox:"0 0 600 180",role:"img","aria-label":"Coolant temperature over time, with a dotted 110 degrees Celsius threshold"});
  const t = rows.map(x => Date.parse(x.ts)), c = rows.map(x => x.coolant_c);
  const floor = Math.min(...c, 100)-5, ceil = Math.max(...c, 115)+5;
  const x = i => 35+(t[i]-t[0])*530/Math.max(1,t.at(-1)-t[0]), y = v => 155-(v-floor)*130/(ceil-floor);
  svg.append(shape("line",{x1:30,x2:570,y1:y(110),y2:y(110),stroke:"#f9c97e","stroke-dasharray":"4 5"}));
  svg.append(shape("polyline",{points:c.map((v,i)=>x(i)+","+y(v)).join(" "),fill:"none",stroke:"#79e5df","stroke-width":3}));
  rows.forEach((r,i)=>svg.append(shape("circle",{cx:x(i),cy:y(c[i]),r:alerts.has(r.event_id)?7:3,fill:alerts.has(r.event_id)?"#f9c97e":"#79e5df"})));
  by("chart").replaceChildren(svg);
}
function show(d) {
  for (const [n,label] of [[d.accepted,"Accepted"],[d.alerts.length,"Alerts"],[d.rejected,"Invalid"],[d.duplicate+d.conflict,"Repeated IDs"]]) {
    const box=document.createElement("div"), strong=document.createElement("strong");
    strong.textContent=n; box.append(strong,label); by("stats").append(box);
  }
  by("vehicle").replaceChildren(...[...new Set(d.events.map(e=>e.vehicle))].sort().map(v=>new Option(v,v)));
  function update() {
    const vehicle=by("vehicle").value, rows=d.events.filter(x=>x.vehicle===vehicle);
    const alerts=new Set(d.alerts.filter(x=>x.vehicle===vehicle).map(x=>x.event_id));
    by("status").textContent=rows.length+" observations · "+alerts.size+" alerts";
    by("rows").replaceChildren(...rows.map(x=>{
      const tr=document.createElement("tr");
      for(const v of [x.ts.slice(11,-1),x.coolant_c,x.rpm,alerts.has(x.event_id)?"Sustained high coolant":"—"]){
        const td=document.createElement("td");td.textContent=v;tr.append(td);
      }
      if(alerts.has(x.event_id))tr.className="alert";
      return tr;
    }));
    draw(rows,alerts);
  }
  by("vehicle").addEventListener("change", update); update();
}
fetch("snapshot.json").then(r=>{if(!r.ok)throw Error("snapshot unavailable");return r.json();}).then(show).catch(()=>{by("status").textContent="Snapshot unavailable. Open this demo over HTTP.";});
