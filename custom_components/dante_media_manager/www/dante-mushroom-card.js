class DanteMushroomCard extends HTMLElement {
  setConfig(config) {
    if (!config) throw Error("Missing configuration");
    this.config=config; this.render();
  }
  set hass(hass) { this._hass=hass; this.render(); }
  getCardSize(){return 2+Math.ceil((this.config?.channels?.length||2)/2);}
  connectedCallback(){this.render();}
  render(){
    if(!this.config||!this._hass)return;
    const c=this.config,h=this._hass, nl=h.language?.startsWith("nl");
    const tr=(a,b)=>nl?a:b;
    const state=id=>h.states[id];
    const num=id=>{const s=state(id)?.state;return s!==undefined&&s!==""&&Number.isFinite(Number(s))?Number(s):null;};
    const esc=v=>String(v??"").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
    const min=Number.isFinite(c.min)?c.min:-90,max=Number.isFinite(c.max)&&c.max>min?c.max:0;
    const pct=v=>Math.max(0,Math.min(100,(v-min)/(max-min)*100));
    const player=state(c.entity), online=state(c.connectivity)?.state;
    const source=player?.attributes?.source;
    const options=player?.attributes?.source_list||[];
    const vertical=c.orientation==="vertical";
    if(!this.shadowRoot)this.attachShadow({mode:"open"});
    const root=this.shadowRoot;
    const focused=root.activeElement?.tagName==="SELECT";
    if(focused||this.dragging)return;
    const addons=Array.isArray(c.addons)?c.addons:[];
    const locked=a=>{if(!a.lock?.enabled)return false;const v=this._hass.states[a.lock.entity]?.state;return !v||["unknown","unavailable"].includes(v)||!(a.lock.operator==="not_equal"?v!==a.lock.state:v===a.lock.state);};
    const hex=v=>/^#[0-9a-f]{6}$/i.test(v||"")?v:"";
    const stateColor=a=>{const sc=a.state_color;if(!sc?.enabled)return "";const v=state(sc.entity||a.entity)?.state;const rule=(sc.rules||[]).find(x=>x.state===v);return hex(rule?.color)||hex(sc.fallback);};
    const addonHTML=pos=>addons.map((a,i)=>{if((a.position||"bottom")!==pos)return "";const e=state(a.entity),domain=a.entity?.split(".")[0],at=e?.attributes||{},bad=!e||["unknown","unavailable"].includes(e.state),slider=["volume","slider"].includes(a.type),mp=domain==="media_player",lo=mp?0:Number(at.min),hi=mp?100:Number(at.max),step=mp?1:Number(at.step)||1,v=mp?Number(at.volume_level)*100:Number(e?.state),valid=!bad&&Number.isFinite(v)&&Number.isFinite(lo)&&Number.isFinite(hi)&&hi>lo&&(!mp||((at.supported_features||0)&4)),unit=mp?"%":at.unit_of_measurement||"",label=a.name||at.friendly_name||a.entity||"Add-on",icon=a.icon||(slider?"mdi:volume-high":"mdi:gesture-tap-button"),on=mp?at.is_volume_muted:e?.state==="on";const lock=locked(a),color=stateColor(a),targets=a.state_color?.targets||["icon","background","slider"];const title=a.show_name===false?"":`<span>${esc(label)}</span>`;let control="";if(slider){control=`<div class="touch-slider" data-addon="${i}" role="slider" tabindex="${valid&&!lock?0:-1}" aria-label="${esc(label)}" aria-disabled="${!valid||lock}" aria-valuemin="${lo}" aria-valuemax="${hi}" aria-valuenow="${valid?v:lo}" data-min="${lo}" data-max="${hi}" data-step="${step}" data-unit="${esc(unit)}" style="height:${Math.max(44,Math.min(96,Number(a.height)||56))}px"><div class="touch-fill" style="width:${valid?Math.max(0,Math.min(100,(v-lo)/(hi-lo)*100)):0}%;background:${color&&targets.includes("slider")?color:hex(a.color)||"var(--primary-color,#2196f3)"}"></div><span class="touch-value">${valid?(a.show_value===false?"":esc(Math.round(v*100)/100+" "+unit)):"—"}</span></div>`;}else if(a.type==="select"){control=`<select data-addon-select="${i}" ${bad||lock?"disabled":""}>${(at.options||[]).map(o=>`<option value="${esc(o)}" ${o===e.state?"selected":""}>${esc(o)}</option>`).join("")}</select>`;}else if(["sensor","status"].includes(a.type)){control=`<span class="addon-reading">${esc(bad?"—":e.state+" "+(at.unit_of_measurement||""))}</span>`;}else{const supported=!mp||a.type==="mute"&&((at.supported_features||0)&8);control=`<button class="addon-action ${on?"active":""}" data-addon-action="${i}" ${bad||!supported||lock?"disabled":""}><ha-icon icon="${esc(a.type==="mute"?(on?"mdi:volume-off":"mdi:volume-high"):icon)}"></ha-icon>${esc(a.type==="switch"||a.type==="mute"?(on?tr("Aan","On"):tr("Uit","Off")):tr("Activeren","Activate"))}</button>`;}return `<div class="addon ${lock?"locked":""}" style="${color&&targets.includes("icon")?"--addon-icon:"+color+";":""}${color&&targets.includes("background")?"--addon-bg:"+color+"26;":""}${color&&targets.includes("text")?"--addon-text:"+color+";":""}"><div class="addon-label"><ha-icon icon="${esc(icon)}"></ha-icon>${title}${lock&&a.lock.show_icon!==false?`<ha-icon class="lock-icon" icon="mdi:lock" title="${tr("Bediening vergrendeld","Controls locked")}"></ha-icon>`:""}</div>${control}</div>`;}).join("");
    root.innerHTML=`<style>
    :host{display:block} ha-card{padding:12px;box-sizing:border-box;border-radius:var(--ha-card-border-radius,12px);color:var(--primary-text-color)}
    .head{display:flex;align-items:center;gap:12px;margin-bottom:12px}.bubble{width:42px;height:42px;border-radius:50%;display:grid;place-items:center;background:rgba(33,150,243,.16);color:var(--info-color,#2196f3)}.title{font-weight:600;font-size:14px}.sub{font-size:12px;color:var(--secondary-text-color)}.status{margin-left:auto;font-size:12px;color:var(--secondary-text-color)}
    .meters{display:flex;flex-direction:column;gap:8px}.meter{display:flex;align-items:center;gap:8px;min-width:0}.label{min-width:30px;font-size:12px;color:var(--secondary-text-color)}.track{position:relative;flex:1;height:32px;border-radius:12px;background:var(--secondary-background-color,#333);overflow:hidden}.fill{position:absolute;inset:0 auto 0 0;border-radius:12px;transition:width .2s linear}.peak{position:absolute;top:5px;bottom:5px;width:3px;border-radius:2px;background:var(--primary-text-color);transform:translateX(-2px)}.value{position:absolute;inset:0;display:flex;align-items:center;padding:0 10px;font-size:12px;font-weight:600;color:var(--primary-text-color)}.dot{width:8px;height:8px;border-radius:50%;background:var(--disabled-text-color,#777)}.dot.on{background:#43a047}.dot.clip{background:#e53935}.source{display:flex;align-items:center;gap:8px;margin-top:12px}select{flex:1;min-width:0;background:var(--secondary-background-color);color:var(--primary-text-color);border:0;border-radius:12px;padding:10px;font:inherit}.vertical{flex-direction:row;justify-content:center;flex-wrap:wrap}.vertical .meter{flex-direction:column;flex:1;min-width:48px}.vertical .track{height:120px;width:36px;flex:none}.vertical .fill{inset:auto 0 0 0;width:100%!important}.vertical .peak{left:4px!important;right:4px;top:auto;width:auto;height:3px;transform:none}.vertical .value{position:static;padding:0;white-space:nowrap;font-size:11px}.addon .addon-label ha-icon,.addon .addon-action ha-icon{color:var(--addon-icon,var(--secondary-text-color))}.addon .addon-action,.addon .touch-slider,.addon select{background:var(--addon-bg,var(--secondary-background-color,#333))}.addon{color:var(--addon-text,var(--primary-text-color))}.addon .addon-action{color:var(--addon-text,var(--primary-text-color))}.addon .lock-icon{margin-left:auto}.addon.locked .touch-fill{background:var(--disabled-text-color,#777)!important}.addon.locked .touch-slider{opacity:.7}.addon{margin-top:12px;display:grid;gap:6px}.addon-label{display:flex;align-items:center;gap:8px;font-size:13px}.addon-label ha-icon{--mdc-icon-size:20px;color:var(--secondary-text-color)}.touch-slider{position:relative;overflow:hidden;border-radius:14px;background:var(--secondary-background-color,#333);touch-action:none;user-select:none;cursor:pointer}.touch-slider[aria-disabled=true]{opacity:.5;cursor:default}.touch-fill{position:absolute;inset:0 auto 0 0;border-radius:14px;opacity:.75}.touch-value{position:absolute;inset:0;display:flex;align-items:center;padding:0 16px;font-weight:600;pointer-events:none}.addon-action{min-height:48px;border:0;border-radius:12px;background:var(--secondary-background-color);color:var(--primary-text-color);display:flex;align-items:center;justify-content:center;gap:8px;font:inherit}.addon-action.active{color:var(--success-color,#43a047)}.addon-action:disabled{opacity:.5}.addon-reading{padding:10px;font-weight:600}.source-buttons{display:grid;gap:8px;margin-top:12px}.source-button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;min-height:58px;padding:8px 4px;border:0;border-radius:12px;background:var(--secondary-background-color,#333);color:var(--secondary-text-color);font:inherit;cursor:pointer;min-width:0}.source-button span{font-size:12px;overflow-wrap:anywhere}.source-button ha-icon{--mdc-icon-size:22px}.source-button.active{background:rgba(67,160,71,.20);color:var(--success-color,#43a047)}.source-button.off{background:rgba(229,57,53,.16);color:var(--error-color,#e53935)}.source-button:disabled{opacity:.5;cursor:default}.source-button:focus-visible{outline:2px solid var(--primary-color)}.compact .source-button{min-height:44px;flex-direction:row}.compact .head{margin-bottom:8px}.compact .track{height:24px}.compact .vertical .track{height:90px}
    </style><ha-card class="${c.compact?"compact":""}"><div class="head"><div class="bubble"><ha-icon icon="${esc(c.icon|| (player?"mdi:speaker":"mdi:music"))}"></ha-icon></div><div><div class="title">${esc(c.name||player?.attributes?.friendly_name||"Dante")}</div><div class="sub">${esc(source||c.subtitle||tr("Audiometering","Audio metering"))}</div></div><div class="status">${c.show_online===false?"":online==="on"?"● "+tr("Online","Online"):online==="off"?"○ Offline":""}</div></div>${addonHTML("top")}<div class="meters ${vertical?"vertical":""}">${(c.channels||[]).map(ch=>{
      const v=num(ch.level),p=num(ch.peak),sig=state(ch.signal)?.state,clip=state(ch.clipping)?.state;
      const color=c.auto_colors===false?"#43a047":clip==="on"||v>=-3&&v!==null?"#e53935":v!==null&&v>=-12?"#eab308":"#43a047";
      const val=v===null?(state(ch.level)?.state==="unknown"?"—":tr("N/b","N/A")):(state(ch.level)?.attributes?.estimated?"≈ ":"")+v.toFixed(1)+" dBFS";
      const value=c.show_value===false?"":`<span class="value">${esc(val)}</span>`;
      return `<div class="meter"><span class="label">${esc(ch.name_override||state(ch.level)?.attributes?.dante_channel_name||ch.name||ch.level)}</span><div class="track" role="meter" aria-label="${esc(ch.name_override||state(ch.level)?.attributes?.dante_channel_name||ch.name||ch.level)}" aria-valuemin="${min}" aria-valuemax="${max}" ${v===null?'aria-valuetext="Unavailable"':'aria-valuenow="'+Math.max(min,Math.min(max,v))+'"'}><div class="fill" style="background:${color};${vertical?"height":"width"}:${v===null?0:pct(v)}%"></div>${c.show_peak!==false&&p!==null?`<div class="peak" style="${vertical?"bottom":"left"}:${pct(p)}%"></div>`:""}${vertical?"":value}</div>${vertical?value:""}${c.show_signal!==false&&(ch.signal||ch.clipping)?`<span class="dot ${clip==="on"?"clip":sig==="on"?"on":""}" title="${esc(clip==="on"?"Clipping":sig==="on"?"Signal":sig==="off"?"No signal":"Unknown")}"></span>`:""}</div>`;
    }).join("")}</div>${addonHTML("middle")}${c.show_source!==false&&player&&options.length?(c.source_layout==="dropdown"?`<div class="source"><ha-icon icon="mdi:audio-input-xlr"></ha-icon><select aria-label="${tr("Bron","Source")}" ${["unavailable","unknown"].includes(player.state)?"disabled":""}><option value="" disabled ${options.includes(source)?"":"selected"}>${esc(source||tr("Kies bron","Select source"))}</option>${options.map(o=>`<option value="${esc(o)}" ${o===source?"selected":""}>${esc(o)}</option>`).join("")}</select></div>`: `<div class="source-buttons" style="grid-template-columns:repeat(${Math.min(3,options.length)},minmax(0,1fr))">${options.map((o,i)=>{
      const off=o==="Geen verbinding",active=o===source;
      const icon=off?"mdi:power":/mic|microfoon/i.test(o)?"mdi:microphone":/muziek|music/i.test(o)?"mdi:music":"mdi:audio-input-xlr";
      return `<button class="source-button ${active?(off?"off":"active"):""}" data-index="${i}" aria-pressed="${active}" title="${esc(o)}" ${this.busy||["unavailable","unknown"].includes(player.state)?"disabled":""}><ha-icon icon="${icon}"></ha-icon><span>${esc(off?tr("Uit","Off"):o)}</span></button>`;
    }).join("")}</div>`):""}${addonHTML("bottom")}</ha-card>`;
    const changeSource=async value=>{
      if(this.busy||!options.includes(value)||value===source)return;
      this.busy=true;
      root.querySelectorAll(".source-button,select").forEach(el=>el.disabled=true);
      try{await h.callService("media_player","select_source",{entity_id:c.entity,source:value});}
      catch(e){this.dispatchEvent(new CustomEvent("hass-notification",{detail:{message:String(e)},bubbles:true,composed:true}));}
      finally{this.busy=false;root.activeElement?.blur();this.render();}
    };
    const select=root.querySelector(".source select");
    if(select){select.addEventListener("change",()=>changeSource(select.value));select.addEventListener("blur",()=>this.render());}
    root.querySelectorAll(".source-button").forEach(btn=>btn.addEventListener("click",()=>changeSource(options[Number(btn.dataset.index)])));
    const call=async(a,service,data={})=>{if(locked(a))return;try{await this._hass.callService(a.entity.split(".")[0],service,{entity_id:a.entity,...data});}catch(e){this.dispatchEvent(new CustomEvent("hass-notification",{detail:{message:String(e)},bubbles:true,composed:true}));}};
    root.querySelectorAll(".touch-slider").forEach(el=>{
      if(el.getAttribute("aria-disabled")==="true")return;
      const a=addons[Number(el.dataset.addon)],lo=Number(el.dataset.min),hi=Number(el.dataset.max),step=Number(el.dataset.step);let v=Number(el.getAttribute("aria-valuenow"));
      const draw=n=>{v=Math.max(lo,Math.min(hi,Math.round((n-lo)/step)*step+lo));v=Number(v.toFixed(8));el.querySelector(".touch-fill").style.width=(v-lo)/(hi-lo)*100+"%";el.querySelector(".touch-value").textContent=a.show_value===false?"":v+" "+el.dataset.unit;el.setAttribute("aria-valuenow",v);};
      const move=e=>{const r=el.getBoundingClientRect();draw(lo+(e.clientX-r.left)/r.width*(hi-lo));};
      const commit=async()=>{try{await call(a,a.entity.startsWith("media_player.")?"volume_set":"set_value",a.entity.startsWith("media_player.")?{volume_level:v/100}:{value:v});}finally{this.dragging=false;this.render();}};
      el.onpointerdown=e=>{if(this.dragging||e.button!==0)return;this.dragging=true;el.setPointerCapture(e.pointerId);move(e);};
      el.onpointermove=e=>{if(el.hasPointerCapture(e.pointerId))move(e);};
      el.onpointerup=e=>{if(!el.hasPointerCapture(e.pointerId))return;move(e);el.releasePointerCapture(e.pointerId);commit();};
      el.onpointercancel=()=>{this.dragging=false;this.render();};
      el.onkeydown=e=>{if(this.dragging)return;const delta=["ArrowLeft","ArrowDown"].includes(e.key)?-step:["ArrowRight","ArrowUp"].includes(e.key)?step:0;if(delta||["Home","End"].includes(e.key)){e.preventDefault();this.dragging=true;draw(e.key==="Home"?lo:e.key==="End"?hi:v+delta);commit();}};
    });
    root.querySelectorAll("[data-addon-select]").forEach(el=>{el.onchange=()=>call(addons[Number(el.dataset.addonSelect)],"select_option",{option:el.value});el.onblur=()=>this.render();});
    root.querySelectorAll("[data-addon-action]").forEach(el=>el.onclick=async()=>{const a=addons[Number(el.dataset.addonAction)],d=a.entity.split(".")[0],e=this._hass.states[a.entity];el.disabled=true;await call(a,d==="media_player"?"volume_mute":a.type==="switch"||a.type==="mute"?"toggle":d==="button"||d==="input_button"?"press":"turn_on",d==="media_player"?{is_volume_muted:!e.attributes.is_volume_muted}:{});el.disabled=locked(a);});
  }
  static getConfigElement(){return document.createElement("dante-mushroom-card-editor");}
  static getStubConfig(){return {channels:[]};}
}
if(!customElements.get("dante-mushroom-card"))customElements.define("dante-mushroom-card",DanteMushroomCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="dante-mushroom-card"))window.customCards.push({type:"dante-mushroom-card",name:"Dante Mushroom Card",description:"Read-only Dante audio meters and receiver source selection",preview:false});

class DanteMushroomEditor extends HTMLElement {
  setConfig(c){const same=JSON.stringify(this.config)===JSON.stringify(c);this.config={...c};if(!same&&!this.committing&&!this.shadowRoot?.activeElement?.selector?.text)this.draw();}
  set hass(h){this._hass=h;if(!this.loaded)this.load();}
  connectedCallback(){this.draw();}
  async load(){
    this.loaded=true;
    try{
      const [entities,devices]=await Promise.all([this._hass.callWS({type:"config/entity_registry/list"}),this._hass.callWS({type:"config/device_registry/list"})]);
      this.entities=entities.filter(e=>e.platform==="dante_media_manager");
      this.devices=devices.filter(d=>this.entities.some(e=>e.device_id===d.id));
    }catch(e){this.error=String(e);}
    this.draw();
  }
  emit(p,redraw=true){this.config={...this.config,...p};this.committing=true;try{this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this.config},bubbles:true,composed:true}));}finally{this.committing=false;}if(redraw&&!this.textCommit)this.draw();}
  get device(){return this.config.device_id||this.entities?.find(e=>e.entity_id===this.config.entity||e.entity_id===this.config.channels?.[0]?.level)?.device_id||"";}
  choose(device,group){
    const es=(this.entities||[]).filter(e=>e.device_id===device);
    const states=this._hass.states;
    const player=es.find(e=>e.entity_id===group&&e.entity_id.startsWith("media_player."));
    const direction=group==="tx"?"tx":"rx";
    const indices=player?states[player.entity_id]?.attributes?.dante_rx_indices:null;
    const levels=es.filter(e=>!e.disabled_by&&e.entity_id.startsWith("sensor.")&&e.unique_id?.match(new RegExp("_meter_"+direction+"_\\d+_level$")));
    const channels=levels.filter(e=>!player||Array.isArray(indices)&&indices.map(Number).includes(Number(e.unique_id.match(/_(\d+)_level$/)[1]))).sort((a,b)=>Number(a.unique_id.match(/_(\d+)_level$/)[1])-Number(b.unique_id.match(/_(\d+)_level$/)[1])).map(e=>{
      const base=e.unique_id.slice(0,-5);
      const find=k=>es.find(x=>!x.disabled_by&&x.unique_id===base+k)?.entity_id;
      return {name:(e.original_name||e.name||e.entity_id).replace(/^(RX|TX) /i,"").replace(/ level$/i,""),level:e.entity_id,...Object.fromEntries(["peak","signal","clipping"].map(k=>[k,find(k)]).filter(x=>x[1]))};
    });
    const d=this.devices.find(x=>x.id===device);
    this.emit({device_id:device,group,entity:player?.entity_id||"",name:player?states[player.entity_id]?.attributes?.friendly_name||d?.name:d?.name_by_user||d?.name||"Dante",connectivity:es.find(e=>e.entity_id.startsWith("binary_sensor.")&&(e.unique_id?.endsWith("_online")||e.unique_id?.endsWith("_connectivity")))?.entity_id||"",channels,show_source:!!player});
  }
  draw(){
    if(!this.config||!this._hass)return;
    if(!this.shadowRoot)this.attachShadow({mode:"open"});
    const root=this.shadowRoot,c=this.config,nl=this._hass.language?.startsWith("nl"),t=(a,b)=>nl?a:b;
    const esc=v=>String(v??"").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
    const es=(this.entities||[]).filter(e=>e.device_id===this.device);
    const groups=[["rx",t("Alle RX-kanalen","All RX channels")],["tx",t("Alle TX-kanalen","All TX channels")],...es.filter(e=>e.entity_id.startsWith("media_player.")&&!e.disabled_by).map(e=>[e.entity_id,this._hass.states[e.entity_id]?.attributes?.friendly_name||e.entity_id])];
    const toggles=[["show_source",t("Bronselectie","Source selection")],["show_peak","Peak hold"],["show_value","dBFS"],["show_online",t("Online-status","Online status")],["show_signal",t("Signaalindicatie","Signal indicator")],["auto_colors",t("Automatische kleuren","Automatic colors")],["compact",t("Compacte weergave","Compact layout")]];
    this.expanded=this.expanded||new Set(["appearance"]);
    root.innerHTML='<style>:host{display:block;font-size:14px;color:var(--primary-text-color)}.fields{display:grid;gap:16px}ha-selector{display:block;width:100%;min-height:56px}details{border:1px solid var(--divider-color);border-radius:12px;overflow:hidden}summary{cursor:pointer;min-height:64px;box-sizing:border-box;padding:16px;display:flex;align-items:center;gap:12px;list-style:none}summary::-webkit-details-marker{display:none}summary .heading{flex:1;font-weight:500}summary small{display:block;font-weight:400;color:var(--secondary-text-color);margin-top:4px}details[open] .chevron{transform:rotate(180deg)}.section{padding:0 16px 16px;display:grid;gap:16px}.toggle{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:44px}.note{font-size:13px;color:var(--secondary-text-color);display:flex;align-items:center;gap:8px}.note.ready{color:var(--success-color,#43a047)}.range{display:grid;grid-template-columns:1fr 1fr;gap:12px}</style><div class="fields"></div>';
    const fields=root.querySelector(".fields");
    const selector=(parent,label,definition,value,change)=>{
      const el=document.createElement("ha-selector");
      el.hass=this._hass;el.selector=definition;el.label=label;el.value=value;
      if(definition.text){
        // Keep the native input mounted while typing, including config echoes from HA.
        el.addEventListener("value-changed",e=>{e.stopPropagation();this.textCommit=true;try{change(e.detail.value);}finally{this.textCommit=false;}});
        for(const event of ["keydown","keyup","keypress"])el.addEventListener(event,e=>e.stopPropagation());
      }else{
        el.addEventListener("value-changed",e=>{e.stopPropagation();change(e.detail.value);});
      }
      parent.append(el);return el;
    };
    const select=(parent,label,options,value,change,mode="dropdown")=>selector(parent,label,{select:{options:options.map(([value,label])=>({value,label})),mode}},value,change);
    const deviceOptions=(this.devices||[]).map(d=>[d.id,d.name_by_user||d.name||d.id]);
    // A native HA select is intentionally restricted to Dante registry devices.
    select(fields,t("Apparaat","Device"),deviceOptions,this.device,v=>{
      if(!v||v===this.device)return;
      const list=this.entities.filter(x=>x.device_id===v);
      this.choose(v,list.find(x=>x.entity_id.startsWith("media_player.")&&!x.disabled_by)?.entity_id||(list.some(x=>x.unique_id?.includes("_meter_rx_"))?"rx":"tx"));
    });
    select(fields,t("Kanaalgroep","Channel group"),this.device?groups:[],c.group||c.entity||"",v=>{if(this.device&&v&&v!==(c.group||c.entity))this.choose(this.device,v);});
    const note=document.createElement("div");note.className="note"+(c.channels?.length?" ready":"");
    const ni=document.createElement("ha-icon");ni.icon=c.channels?.length?"mdi:check-circle-outline":"mdi:information-outline";note.append(ni,document.createTextNode(this.error||(!this.entities?t("Apparaten laden…","Loading devices…"):(c.channels||[]).length+" "+t("kanalen gekoppeld","channels linked"))));fields.append(note);
    const section=(id,title,desc,icon)=>{
      const d=document.createElement("details");d.open=this.expanded.has(id);
      const summary=document.createElement("summary");summary.innerHTML='<ha-icon icon="'+icon+'"></ha-icon><span class="heading">'+esc(title)+'<small>'+esc(desc)+'</small></span><ha-icon class="chevron" icon="mdi:chevron-down"></ha-icon>';
      d.append(summary);const body=document.createElement("div");body.className="section";d.append(body);fields.append(d);
      d.addEventListener("toggle",()=>{if(d.open)this.expanded.add(id);else this.expanded.delete(id);});return body;
    };
    const appearance=section("appearance",t("Uiterlijk","Appearance"),t("Naam, icoon en oriëntatie","Name, icon and orientation"),"mdi:palette-outline");
    selector(appearance,t("Naam","Name"),{text:{}},c.name||"",v=>{if(v!==c.name)this.emit({name:v||""});});
    selector(appearance,t("Icoon","Icon"),{icon:{}},c.icon||"",v=>{if(v!==c.icon)this.emit({icon:v||""});});
    select(appearance,t("Weergave","Orientation"),[["horizontal",t("Horizontaal","Horizontal")],["vertical",t("Verticaal","Vertical")]],c.orientation||"horizontal",v=>{if(v&&v!==(c.orientation||"horizontal"))this.emit({orientation:v});},"list");
    const toggle=(parent,k)=>{
      const label=toggles.find(x=>x[0]===k)[1],row=document.createElement("label");row.className="toggle";
      const sw=document.createElement("ha-switch");sw.checked=k==="compact"?c[k]===true:c[k]!==false;sw.setAttribute("aria-label",label);
      sw.addEventListener("change",()=>{if(sw.checked!==(k==="compact"?c[k]===true:c[k]!==false))this.emit({[k]:sw.checked});});
      row.append(document.createTextNode(label),sw);parent.append(row);
    };
    toggle(appearance,"compact");
    const meters=section("meters",t("Audiometers","Audio meters"),t("Peak hold, dBFS, kleuren en bereik","Peak hold, dBFS, colors and range"),"mdi:audio-waveform");
    for(const k of ["show_peak","show_value","auto_colors"])toggle(meters,k);
    const range=document.createElement("div");range.className="range";meters.append(range);
    for(const k of ["min","max"])selector(range,k==="min"?"Min (dBFS)":"Max (dBFS)",{number:{min:-120,max:0,step:1,mode:"box"}},c[k]??(k==="min"?-90:0),v=>{if(v===undefined||v===null||v==="")return;const n=Number(v);if(Number.isFinite(n)&&(k==="min"?n<(c.max??0):n>(c.min??-90))&&n!==(c[k]??(k==="min"?-90:0)))this.emit({[k]:n});});
    const controls=section("controls",t("Bediening en status","Controls and status"),t("Bronselectie, online- en signaalstatus","Source selection, online and signal status"),"mdi:tune");
    for(const k of ["show_source","show_online","show_signal"])toggle(controls,k);
    select(controls,t("Bronselectie weergave","Source selection layout"),[["buttons",t("Knoppen","Buttons")],["dropdown",t("Dropdown","Dropdown")]],c.source_layout||"buttons",v=>{if(v&&v!==(c.source_layout||"buttons"))this.emit({source_layout:v});},"list");
    const extra=section("addons","Add-ons",t("Extra bediening en sensoren","Additional controls and sensors"),"mdi:puzzle-outline");
    const list=Array.isArray(c.addons)?c.addons:[];
    const types={volume:["number","input_number","media_player"],slider:["number","input_number"],switch:["switch","input_boolean"],mute:["switch","input_boolean","media_player"],button:["button","input_button"],sensor:["sensor"],status:["sensor","binary_sensor"],select:["select","input_select"],script:["script"],scene:["scene"]};
    const labels={volume:t("Volume slider","Volume slider"),slider:"Slider",switch:t("Schakelaar","Switch"),mute:"Mute",button:t("Knop","Button"),sensor:t("Sensorwaarde","Sensor value"),status:t("Statusindicator","Status indicator"),select:t("Bronselectie","Source selection"),script:"Script",scene:t("Scène","Scene")};
    const update=(i,p)=>this.emit({addons:(this.config.addons||[]).map((a,j)=>j===i?{...a,...p}:a)});
    const action=(parent,label,fn)=>{const b=document.createElement("button");b.textContent=label;b.style.cssText="min-height:44px;border:1px solid var(--divider-color);border-radius:8px;background:var(--secondary-background-color);color:var(--primary-text-color);padding:8px;cursor:pointer";b.onclick=fn;parent.append(b);};
    list.forEach((a,i)=>{
      const panel=document.createElement("div");panel.style.cssText="display:grid;gap:12px;border:1px solid var(--divider-color);border-radius:12px;padding:12px";extra.append(panel);
      const heading=document.createElement("strong");heading.textContent="Add-on "+(i+1);panel.append(heading);
      select(panel,"Type",Object.keys(types).map(k=>[k,labels[k]]),a.type||"volume",v=>{if(v&&v!==a.type)update(i,{type:v,entity:""});});
      selector(panel,t("Entiteit","Entity"),{entity:{filter:[{domain:types[a.type]||types.volume}]}},a.entity||"",v=>{if(v!==a.entity)update(i,{entity:v||""});});
      for(const k of ["name","icon"])selector(panel,k==="name"?t("Naam","Name"):t("Icoon","Icon"),k==="name"?{text:{}}:{icon:{}},a[k]||"",v=>{if(v!==(a[k]||""))update(i,{[k]:v||""});});
      select(panel,t("Positie","Position"),[["top",t("Boven meters","Above meters")],["middle",t("Onder meters","Below meters")],["bottom",t("Onder bronselectie","Below sources")]],a.position||"bottom",v=>{if(v&&v!==(a.position||"bottom"))update(i,{position:v});});
      for(const k of ["show_name","show_value"])selector(panel,k==="show_name"?t("Naam tonen","Show name"):t("Waarde tonen","Show value"),{boolean:{}},a[k]!==false,v=>{if(v!==(a[k]!==false))update(i,{[k]:v});});
      if(["volume","slider"].includes(a.type)){selector(panel,t("Hoogte (px)","Height (px)"),{number:{min:44,max:96,step:4,mode:"box"}},a.height||56,v=>{if(Number.isFinite(v)&&v!==(a.height||56))update(i,{height:v});});selector(panel,t("Kleur (hex)","Color (hex)"),{text:{}},a.color||"",v=>{if(v!==(a.color||""))update(i,{color:v||""});});}
      const lock=a.lock||{},sc=a.state_color||{};
      const patchLock=p=>update(i,{lock:{...this.config.addons[i].lock,...p}});
      const patchColor=p=>update(i,{state_color:{...this.config.addons[i].state_color,...p}});
      const subsection=(title)=>{const d=document.createElement("details");const key="addon-"+i+"-"+title;d.open=this.expanded.has(key);const sum=document.createElement("summary");sum.textContent=title;d.append(sum);const body=document.createElement("div");body.className="section";d.append(body);panel.append(d);d.addEventListener("toggle",()=>{if(d.open)this.expanded.add(key);else this.expanded.delete(key);});return body;};
      const statePicker=(parent,entity,value,fn)=>{const e=this._hass.states[entity],opts=e?.attributes?.options;if(Array.isArray(opts)&&opts.length)select(parent,t("Status","State"),opts.map(v=>[v,v]),value||"",fn);else selector(parent,t("Status","State"),{text:{}},value||"",fn);};
      const lp=subsection(t("Bedieningsvoorwaarden","Control conditions"));
      selector(lp,t("Conditionele vergrendeling","Conditional locking"),{boolean:{}},!!lock.enabled,v=>{if(v!==!!lock.enabled)patchLock({enabled:v});});
      if(lock.enabled){
        selector(lp,t("Statusentiteit","State entity"),{entity:{}},lock.entity||"",v=>{if(v!==(lock.entity||""))patchLock({entity:v||"",state:""});});
        select(lp,t("Bediening toegestaan als","Enable controls when"),[["equal",t("Is gelijk aan","Equals")],["not_equal",t("Is niet gelijk aan","Does not equal")]],lock.operator||"equal",v=>{if(v&&v!==(lock.operator||"equal"))patchLock({operator:v});});
        statePicker(lp,lock.entity,lock.state,v=>{if(v!==(lock.state||""))patchLock({state:v});});
        selector(lp,t("Sloticoon tonen","Show lock icon"),{boolean:{}},lock.show_icon!==false,v=>{if(v!==(lock.show_icon!==false))patchLock({show_icon:v});});
      }
      const cp=subsection("State color");
      selector(cp,"State color",{boolean:{}},!!sc.enabled,v=>{if(v!==!!sc.enabled)patchColor({enabled:v});});
      if(sc.enabled){
        selector(cp,t("Statusentiteit (optioneel)","State entity (optional)"),{entity:{}},sc.entity||"",v=>{if(v!==(sc.entity||""))patchColor({entity:v||""});});
        const colorField=(parent,label,value,fn)=>{const row=document.createElement("label");row.className="toggle";row.append(document.createTextNode(label));const input=document.createElement("input");input.type="color";input.value=/^#[0-9a-f]{6}$/i.test(value||"")?value:"#888888";input.onchange=()=>fn(input.value);row.append(input);parent.append(row);};
        colorField(cp,t("Standaardkleur","Fallback color"),sc.fallback,v=>patchColor({fallback:v}));
        const rules=sc.rules||[];
        rules.forEach((rule,j)=>{const box=document.createElement("div");box.style.cssText="display:grid;gap:8px;border:1px solid var(--divider-color);padding:10px;border-radius:8px";cp.append(box);const patch=p=>patchColor({rules:rules.map((x,k)=>k===j?{...x,...p}:x)});statePicker(box,sc.entity||a.entity,rule.state,v=>{if(v!==(rule.state||""))patch({state:v});});colorField(box,t("Kleur","Color"),rule.color,v=>patch({color:v}));action(box,t("Regel verwijderen","Remove rule"),()=>patchColor({rules:rules.filter((_,k)=>k!==j)}));});
        action(cp,t("+ Kleurregel toevoegen","+ Add color rule"),()=>patchColor({rules:[...rules,{state:"",color:"#43a047"}]}));
        selector(cp,t("Kleur toepassen op","Apply color to"),{select:{multiple:true,options:[{value:"icon",label:t("Icoon","Icon")},{value:"background",label:t("Achtergrond","Background")},{value:"text",label:t("Tekst","Text")},{value:"slider",label:"Slider"}]}},sc.targets||["icon","background","slider"],v=>{if(Array.isArray(v)&&JSON.stringify(v)!==JSON.stringify(sc.targets||["icon","background","slider"]))patchColor({targets:v});});
      }
      const row=document.createElement("div");row.style.cssText="display:flex;gap:8px;flex-wrap:wrap";panel.append(row);
      const reorder=j=>{const next=[...list];[next[i],next[j]]=[next[j],next[i]];this.emit({addons:next});};
      if(i>0)action(row,"↑",()=>reorder(i-1));if(i<list.length-1)action(row,"↓",()=>reorder(i+1));action(row,t("Verwijderen","Remove"),()=>this.emit({addons:list.filter((_,j)=>i!==j)}));
    });
    action(extra,t("+ Add-on toevoegen","+ Add add-on"),()=>{this.expanded.add("addons");this.emit({addons:[...list,{type:"volume",entity:"",position:"bottom"}]});});
  }
}
if(!customElements.get("dante-mushroom-card-editor"))customElements.define("dante-mushroom-card-editor",DanteMushroomEditor);
