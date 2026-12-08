class DanteMushroomCard extends HTMLElement {
  setConfig(config) {
    if (!Array.isArray(config.channels) || !config.channels.length) throw Error("Configure channels");
    this.config=config; this.render();
  }
  set hass(hass) { this._hass=hass; this.render(); }
  getCardSize(){return 2+Math.ceil((this.config?.channels.length||2)/2);}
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
    if(focused)return;
    root.innerHTML=`<style>
    :host{display:block} ha-card{padding:12px;box-sizing:border-box;border-radius:var(--ha-card-border-radius,12px);color:var(--primary-text-color)}
    .head{display:flex;align-items:center;gap:12px;margin-bottom:12px}.bubble{width:42px;height:42px;border-radius:50%;display:grid;place-items:center;background:rgba(33,150,243,.16);color:var(--info-color,#2196f3)}.title{font-weight:600;font-size:14px}.sub{font-size:12px;color:var(--secondary-text-color)}.status{margin-left:auto;font-size:12px;color:var(--secondary-text-color)}
    .meters{display:flex;flex-direction:column;gap:8px}.meter{display:flex;align-items:center;gap:8px;min-width:0}.label{min-width:30px;font-size:12px;color:var(--secondary-text-color)}.track{position:relative;flex:1;height:32px;border-radius:12px;background:var(--secondary-background-color,#333);overflow:hidden}.fill{position:absolute;inset:0 auto 0 0;border-radius:12px;transition:width .2s linear}.peak{position:absolute;top:5px;bottom:5px;width:3px;border-radius:2px;background:var(--primary-text-color);transform:translateX(-2px)}.value{position:absolute;inset:0;display:flex;align-items:center;padding:0 10px;font-size:12px;font-weight:600;color:var(--primary-text-color)}.dot{width:8px;height:8px;border-radius:50%;background:var(--disabled-text-color,#777)}.dot.on{background:#43a047}.dot.clip{background:#e53935}.source{display:flex;align-items:center;gap:8px;margin-top:12px}select{flex:1;min-width:0;background:var(--secondary-background-color);color:var(--primary-text-color);border:0;border-radius:12px;padding:10px;font:inherit}.vertical{flex-direction:row;justify-content:center;flex-wrap:wrap}.vertical .meter{flex-direction:column;flex:1;min-width:48px}.vertical .track{height:120px;width:36px;flex:none}.vertical .fill{inset:auto 0 0 0;width:100%!important}.vertical .peak{left:4px!important;right:4px;top:auto;width:auto;height:3px;transform:none}.vertical .value{position:static;padding:0;white-space:nowrap;font-size:11px}.compact .head{margin-bottom:8px}.compact .track{height:24px}.compact .vertical .track{height:90px}
    </style><ha-card class="${c.compact?"compact":""}"><div class="head"><div class="bubble"><ha-icon icon="${esc(c.icon|| (player?"mdi:speaker":"mdi:music"))}"></ha-icon></div><div><div class="title">${esc(c.name||player?.attributes?.friendly_name||"Dante")}</div><div class="sub">${esc(source||c.subtitle||tr("Audiometering","Audio metering"))}</div></div><div class="status">${online==="on"?"● "+tr("Online","Online"):online==="off"?"○ Offline":""}</div></div><div class="meters ${vertical?"vertical":""}">${c.channels.map(ch=>{
      const v=num(ch.level),p=num(ch.peak),sig=state(ch.signal)?.state,clip=state(ch.clipping)?.state;
      const color=clip==="on"||v>=-3&&v!==null?"#e53935":v!==null&&v>=-12?"#eab308":"#43a047";
      const val=v===null?(state(ch.level)?.state==="unknown"?"—":tr("N/b","N/A")):(state(ch.level)?.attributes?.estimated?"≈ ":"")+v.toFixed(1)+" dBFS";
      const value=c.show_value===false?"":`<span class="value">${esc(val)}</span>`;
      return `<div class="meter"><span class="label">${esc(ch.name||ch.level)}</span><div class="track" role="meter" aria-label="${esc(ch.name||ch.level)}" aria-valuemin="${min}" aria-valuemax="${max}" ${v===null?'aria-valuetext="Unavailable"':'aria-valuenow="'+Math.max(min,Math.min(max,v))+'"'}><div class="fill" style="background:${color};${vertical?"height":"width"}:${v===null?0:pct(v)}%"></div>${c.show_peak!==false&&p!==null?`<div class="peak" style="${vertical?"bottom":"left"}:${pct(p)}%"></div>`:""}${vertical?"":value}</div>${vertical?value:""}${ch.signal||ch.clipping?`<span class="dot ${clip==="on"?"clip":sig==="on"?"on":""}" title="${esc(clip==="on"?"Clipping":sig==="on"?"Signal":sig==="off"?"No signal":"Unknown")}"></span>`:""}</div>`;
    }).join("")}</div>${c.show_source!==false&&player&&options.length?`<div class="source"><ha-icon icon="mdi:audio-input-xlr"></ha-icon><select aria-label="${tr("Bron","Source")}" ${["unavailable","unknown"].includes(player.state)?"disabled":""}><option value="" disabled ${options.includes(source)?"":"selected"}>${esc(source||tr("Kies bron","Select source"))}</option>${options.map(o=>`<option value="${esc(o)}" ${o===source?"selected":""}>${esc(o)}</option>`).join("")}</select></div>`:""}</ha-card>`;
    const select=root.querySelector("select");
    if(select){select.addEventListener("change",async()=>{const value=select.value;select.disabled=true;try{await h.callService("media_player","select_source",{entity_id:c.entity,source:value});}catch(e){this.dispatchEvent(new CustomEvent("hass-notification",{detail:{message:String(e)},bubbles:true,composed:true}));}finally{select.disabled=false;select.blur();this.render();}});select.addEventListener("blur",()=>this.render());}
  }
  static getStubConfig(){return {name:"Dante",channels:[{name:"L",level:"sensor.example_level"},{name:"R",level:"sensor.example_level_2"}]};}
}
if(!customElements.get("dante-mushroom-card"))customElements.define("dante-mushroom-card",DanteMushroomCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="dante-mushroom-card"))window.customCards.push({type:"dante-mushroom-card",name:"Dante Mushroom Card",description:"Read-only Dante audio meters and receiver source selection",preview:false});
