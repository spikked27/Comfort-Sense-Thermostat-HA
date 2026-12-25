/* Comfort Sense dashboard cards. MIT. Packaged and versioned with the integration. */
(() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const number = v => v === null || v === undefined || v === '' || ['unknown','unavailable'].includes(v) ? null : Number.isFinite(Number(v)) ? Number(v) : null;
  const icon = name => '<ha-icon icon="mdi:' + name + '"></ha-icon>';
  const names = {comfort:'Comfort',away:'Away',sleep:'Sleep',boost:'Boost',vacation:'Vacation',manual:'Manual'};
  const preheatColor='#c5a1ff';
  const presetIcons = {comfort:'sofa-outline',away:'home-export-outline',sleep:'weather-night',boost:'fire',vacation:'palm-tree'};
  const learningLabels = {'solar-gain':'Solar gain',pid:'PID confidence',solar:'Solar confidence',outdoor:'Outdoor confidence'};
  const tuningLabels = {learning:'Learning',early_tuning:'Early tuning',validated:'Validated',establishing:'Establishing',
    refining:'Refining',fine_tuning:'Fine tuning',manual:'Manual',mixed:'Mixed',paused:'Paused',no_active_room:'No active room'};
  const roomColors = ['#6ff5df','#c5abff','#ffd28b','#83bfff','#ffa0cf','#b6e777','#d1dfed','#ffad80'];
  const CSS = [
    ':host{display:block;color:#edf1f0;background:#000;--cs-accent:#f1a071;--cs-teal:#7bd5c8;--cs-muted:#91999c;--cs-edge:#252a2d;font-family:var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif)}',
    '*{box-sizing:border-box}ha-card{background:#000;color:inherit;border:0;border-radius:0;box-shadow:none;overflow:visible}button,select{font:inherit;color:inherit}button{cursor:pointer;-webkit-tap-highlight-color:transparent;touch-action:manipulation}button:focus-visible,select:focus-visible{outline:2px solid var(--cs-teal);outline-offset:3px}button:disabled{opacity:.4;cursor:default}ha-icon{--mdc-icon-size:20px;display:inline-flex;flex:none}button{border:1px solid var(--cs-edge);background:#101315}button:hover{background:#1b2023}button[aria-selected=true]{background:#252b2e;color:#fff;border-color:#4f5b60}.wrap{max-width:1240px;margin:auto;padding:18px 22px 24px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:16px}.identity{display:flex;align-items:center;gap:10px}.identity img{width:36px;height:36px;object-fit:contain}.identity h1{margin:0;font-size:25px;font-weight:550;letter-spacing:-.7px}.metrics{display:flex;gap:8px}.metric{display:flex;align-items:center;gap:7px;background:#0e1112;border:1px solid #202528;border-radius:14px;padding:9px 11px;font-size:13px;white-space:nowrap}.metric small{color:var(--cs-muted);font-size:11px}.metric b{font-weight:500}.metric ha-icon{--mdc-icon-size:17px;color:var(--cs-muted)}.metric.running ha-icon,.metric.running b{color:var(--cs-accent)}.navigation{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:16px}.tabs,.range,.zone-tabs{display:flex;gap:4px;background:#0e1112;padding:4px;border-radius:13px}.tabs button,.range button,.zone-tabs button{min-height:38px;border-radius:10px;border-color:transparent;background:transparent;padding:7px 15px;color:var(--cs-muted);font-size:13px}.tabs button[aria-selected=true],.range button[aria-selected=true],.zone-tabs button[aria-selected=true]{background:#272d30;color:#fff}.range button{padding:7px 10px;min-width:42px}.zones,.history-zones,.cooling-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.zone{background:#0c0f10;border:1px solid var(--cs-edge);border-radius:23px;padding:20px;min-width:0}.zone-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:15px}.zone-title{display:flex;align-items:center;gap:9px;font-size:20px;font-weight:550;letter-spacing:-.3px}.zone-title ha-icon{color:var(--cs-muted)}.status{display:flex;align-items:center;gap:6px;margin-left:auto;font-size:12px;color:#a5adb0}.status:before{content:"";width:6px;height:6px;border-radius:50%;background:#626d71}.status.heating{color:var(--cs-accent)}.status.heating:before{background:var(--cs-accent)}.status.offline{color:#e4bb72}.power{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;padding:0}.power.on{color:var(--cs-accent);background:#231a15;border-color:#513626}.temperatures{display:grid;grid-template-columns:minmax(0,1fr) minmax(160px,.78fr);align-items:center;gap:14px}.eyebrow{font-size:11px;letter-spacing:1.2px;text-transform:uppercase;color:var(--cs-muted);margin-bottom:5px}.reading{font-size:68px;line-height:1.08;letter-spacing:-3px;font-weight:350;font-variant-numeric:tabular-nums}.reading .decimal{font-size:.55em;letter-spacing:-1px}.reading .unit{font-size:21px;color:#b7bfc0;vertical-align:top;line-height:2.1;letter-spacing:0;margin-left:4px}.following{font-size:13px;color:#bcc6c6;min-height:32px;margin-top:9px;display:flex;align-items:center;gap:6px}.following ha-icon{--mdc-icon-size:16px;color:var(--cs-teal)}.following span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.target-box{background:#131719;border:1px solid #2c3438;border-radius:18px;padding:12px;text-align:center}.target{display:flex;align-items:center;justify-content:center;gap:6px}.target button{width:44px;height:48px;border-radius:12px;font-size:28px;font-weight:300;flex:none}.target-value{border:0;background:transparent!important;font-size:39px!important;width:auto!important;min-width:65px;letter-spacing:-1px;white-space:nowrap;font-variant-numeric:tabular-nums}.target-label{font-size:11px;color:#a5adb0;margin-bottom:6px}.hold{font-size:11px;color:var(--cs-accent);min-height:14px;margin-top:4px}.presets{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin-top:16px}.presets button{height:42px;border-radius:12px;font-size:12px;padding:0 3px;color:#9aa5a8}.presets button.active{color:#f5c29d;border-color:#765237;background:#251c16}.presets button ha-icon{--mdc-icon-size:16px;margin-right:4px}.source-demand{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:15px;align-items:center;margin-top:16px}.source{display:flex;align-items:center;gap:7px;color:#a7b3b7;min-width:0}.source ha-icon{--mdc-icon-size:17px}.source select{width:100%;height:38px;background:#14191b;border:1px solid #30393d;border-radius:10px;padding:0 8px;font-size:12px;min-width:0;cursor:pointer;color:#d0d8da;color-scheme:dark}.demand-label{display:flex;justify-content:space-between;font-size:11px;color:#9eaaae;margin-bottom:7px}.demand-label b{color:#cfd6d8;font-weight:500}.track{height:4px;background:#283034;border-radius:9px;overflow:hidden}.track i{display:block;height:100%;background:var(--cs-accent);border-radius:9px;transition:width .3s}.rooms{margin-top:15px;display:grid;gap:7px}.room{display:grid;grid-template-columns:minmax(85px,1fr) 66px 86px;gap:10px;align-items:center;padding:7px 0;font-size:12px}.room-name{display:flex;align-items:center;gap:6px;color:#a8b2b5;white-space:nowrap}.room.selected .room-name{color:#e6eeee}.presence{width:5px;height:5px;border-radius:50%;background:#495155}.presence.occupied{background:var(--cs-teal);box-shadow:0 0 0 3px #17302c}.room-temp{text-align:right;color:#e0e7e8;font-variant-numeric:tabular-nums}.room-temp.offline{color:#d1ab70;font-size:10px}.room-score{display:flex;align-items:center;gap:7px;color:#9da9ac;font-size:10px;font-variant-numeric:tabular-nums}.room-score .track{flex:1;height:3px}.room-score i{background:var(--cs-teal)}.room-score span{width:28px;text-align:right}.chart-block{margin-top:16px;border-top:1px solid #22292c;padding-top:13px}.chart-title{display:flex;align-items:center;justify-content:space-between;color:#a9b4b7;font-size:11px;margin-bottom:5px}.legend{display:flex;align-items:center;gap:11px;font-size:10px;color:#a3adb0}.legend span{display:flex;align-items:center;gap:4px}.legend i{display:inline-block;width:11px;height:2px;background:var(--cs-teal)}.legend i.target-key{background:#d5a779}.graph{height:132px;min-width:0;overflow:hidden}.graph svg{width:100%;height:100%;display:block;overflow:visible}.graph text{fill:#839095;font:10px Roboto,Arial,sans-serif}.empty{height:100%;display:grid;place-items:center;color:#7e8b90;font-size:12px}.footer{display:flex;align-items:center;justify-content:space-between;padding:14px 2px 0;gap:12px;color:#839095;font-size:11px}.footer a{color:#aab5b9;text-decoration:none;display:flex;align-items:center;gap:5px;min-height:32px}.footer a ha-icon{--mdc-icon-size:15px}.notice{color:#e7bd80;font-size:12px;min-height:0;margin-top:8px}.notice:empty{display:none}[hidden]{display:none!important}.history-panel,.cooling-panel{margin-top:0}.history-card{background:#0c0f10;border:1px solid var(--cs-edge);border-radius:20px;padding:18px;min-width:0}.history-card h2,.runtime h2{font-size:16px;font-weight:500;margin:0 0 12px}.history-card .graph{height:150px}.history-card .chart-block:first-of-type{margin-top:0;border-top:0}.history-card .room-chart{height:135px}.runtime{background:#0c0f10;border:1px solid var(--cs-edge);border-radius:20px;padding:18px;margin-top:16px}.runtime-bars{height:100px;display:grid;grid-template-columns:repeat(7,1fr);gap:16px;align-items:end}.runtime-day{height:100%;display:flex;align-items:center;justify-content:end;flex-direction:column;gap:4px;color:#8f9da1;font-size:10px}.runtime-day i{display:block;width:100%;max-width:64px;min-height:2px;background:#5c9994;border-radius:5px 5px 0 0}.runtime-day.current i{background:var(--cs-teal)}.runtime-day b{font-weight:400;color:#d0dada;font-size:11px}.cooling-card{border:1px solid var(--cs-edge);background:#0c0f10;border-radius:20px;padding:22px}.cooling-card h2{font-size:20px;font-weight:500;margin:0 0 6px}.cooling-card .ac-state{color:var(--cs-muted);font-size:13px;margin-bottom:20px}.cooling-card .ac-buttons{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.cooling-card .ac-buttons button{height:48px;border-radius:12px;font-size:12px}.cooling-card .ac-buttons button.active{background:#15302f;color:#a0e5db;border-color:#376963}.zone-tabs{display:none}.subtle{color:#7e8d92}.wall .wrap{max-width:620px;padding:12px}.wall .top{margin-bottom:10px;gap:8px}.wall .identity h1{font-size:20px}.wall .identity img{width:28px;height:28px}.wall .metrics{gap:5px}.wall .metric{padding:7px 8px;gap:5px;font-size:11px;border-radius:10px}.wall .metric small{display:none}.wall .metric.runtime-metric{display:none}.wall .identity{gap:6px}.wall .navigation{margin-bottom:10px;gap:6px}.wall .tabs button{padding:6px 10px;min-height:36px;font-size:11px}.wall .range button{padding:6px;min-height:36px;min-width:33px;font-size:11px}.wall .zone-tabs{display:flex;margin-bottom:10px}.wall .zone-tabs button{flex:1;min-height:40px;font-size:13px}.wall .zones,.wall .history-zones,.wall .cooling-grid{grid-template-columns:1fr;gap:10px}.wall .zone{border-radius:19px;padding:16px}.wall .zone-head{margin-bottom:12px}.wall .zone-title{font-size:17px}.wall .reading{font-size:62px}.wall .temperatures{grid-template-columns:minmax(0,1fr) minmax(150px,1fr);gap:10px}.wall .following{font-size:12px;margin-top:6px;min-height:26px}.wall .target-box{padding:10px 7px}.wall .target button{width:36px;height:44px}.wall .target-value{font-size:35px!important;min-width:58px}.wall .presets{margin-top:13px;gap:5px}.wall .presets button{height:40px;font-size:11px}.wall .presets button ha-icon{display:none}.wall .source-demand{margin-top:12px;gap:10px}.wall .rooms{margin-top:9px;gap:2px}.wall .room{padding:5px 0;grid-template-columns:minmax(75px,1fr) 55px 80px;font-size:11px}.wall .chart-block{margin-top:10px;padding-top:10px}.wall .graph{height:112px}.wall .footer{font-size:10px;padding-top:5px}.wall .history-card{padding:14px}.wall .history-card .graph{height:135px}.wall .cooling-card{padding:18px}.summary .wrap{padding:0}.summary .top,.summary .navigation,.summary .zone-tabs,.summary .footer,.summary .history-panel,.summary .cooling-panel,.summary .chart-block,.summary .rooms,.summary .source-demand{display:none}.summary .zones{grid-template-columns:1fr;gap:10px}.summary .zone{padding:16px;border-radius:20px}.summary .zone-head{margin-bottom:10px}.summary .reading{font-size:47px}.summary .reading .unit{font-size:17px}.summary .following{font-size:11px;min-height:20px}.summary .zone-title{font-size:16px}.summary .target button{width:35px;height:40px}.summary .target-value{font-size:31px!important;min-width:54px}.summary .temperatures{grid-template-columns:minmax(0,1fr) minmax(150px,.9fr);gap:8px}.summary .target-box{padding:9px 6px}.summary .presets{margin-top:10px}.summary .presets button{height:36px;font-size:11px}.summary .presets button ha-icon{display:none}.summary .hold{font-size:10px}',
    ':host{container-type:inline-size}.following span{white-space:normal;line-height:1.3}.room-legend{display:flex;gap:14px;margin:-3px 0 12px}.room-legend span{display:flex;gap:5px;align-items:center;font-size:11px;color:#a8b5b9}.room-legend i{width:7px;height:7px;display:inline-block;border-radius:50%}.target{display:grid;grid-template-columns:36px minmax(0,1fr) 36px;gap:4px}.target button{width:100%}.target .target-value{width:100%!important;min-width:0!important;font-size:34px!important}.tablet .wrap{padding:14px 18px 12px}.tablet .top{margin-bottom:12px}.tablet .metric{padding:7px 10px}.tablet .navigation{margin-bottom:12px}.tablet .tabs button,.tablet .range button{min-height:34px}.tablet .zone{padding:16px}.tablet .zone-head{margin-bottom:10px}.tablet .temperatures{grid-template-columns:minmax(0,1fr) minmax(170px,.85fr)}.tablet .reading{font-size:62px}.tablet .eyebrow{font-size:10px;line-height:1.2}.tablet .following{min-height:24px;font-size:12px;margin-top:6px}.tablet .target-box{padding:9px}.tablet .target-label,.tablet .hold{line-height:1.2}.tablet .presets{margin-top:12px}.tablet .presets button{height:38px}.tablet .source-demand{margin-top:12px}.tablet .source select{height:34px}.tablet .rooms{margin-top:10px;gap:4px}.tablet .room{padding:5px 0;line-height:1.2}.tablet .chart-block{margin-top:12px;padding-top:10px}.tablet .chart-title{line-height:1.2}.tablet .graph{height:112px}.tablet .footer{padding-top:6px}.tablet .footer a{min-height:28px}.wall .overview-panel .chart-block{display:none}.wall .temperatures{grid-template-columns:minmax(0,1fr) 170px}.wall .reading{font-size:54px}.wall .reading .unit{font-size:16px}.wall .target .target-value{font-size:32px!important}.wall .zone-head{margin-bottom:8px}.wall .following{min-height:24px}.wall .room{line-height:1.2;padding:5px 0}.wall .footer a{min-height:26px}',
    '@media(max-width:850px){.wrap{padding:16px}.top{gap:8px}.metric{font-size:12px;padding:8px}.metric small{display:none}.zone{padding:16px}.temperatures{grid-template-columns:minmax(0,1fr) minmax(140px,.9fr);gap:8px}.reading{font-size:57px}.target button{width:36px}.target-value{font-size:34px!important;min-width:58px}.target-box{padding:10px 6px}.presets button{font-size:11px}.presets button ha-icon{display:none}}',
    '@media(max-width:650px){.tablet .zones,.tablet .history-zones,.tablet .cooling-grid{grid-template-columns:1fr}.tablet .runtime-metric{display:none}.tablet .identity h1{font-size:21px}.tablet .metric{font-size:11px}.tablet .tabs button{padding:7px 11px}.tablet .range button{min-width:32px;padding:7px}.tablet .wrap{padding:12px}.tablet .reading{font-size:62px}}',
    '@media(max-width:350px){.wall .wrap{padding:8px}.wall .metric.power-metric{display:none}.wall .zone{padding:12px}.wall .temperatures{grid-template-columns:minmax(0,1fr) 145px}.wall .reading{font-size:53px}.wall .target button{width:32px}.wall .target-value{min-width:55px;font-size:32px!important}.wall .tabs button{padding:6px 8px}.wall .range button{padding:5px;min-width:29px}}',
    '.target .target-value{padding:0!important}.wall .tabs{flex:1}.wall .tabs button{flex:1}.tablet .rooms{min-height:56px}.summary .target .target-value{font-size:29px!important}.summary .top{display:flex;margin:0 0 8px;padding:0 3px}.summary .identity{gap:6px}.summary .identity img{width:22px;height:22px}.summary .identity h1{font-size:15px;letter-spacing:0}.summary .metrics{display:none}@container(max-width:850px){.tablet .reading{font-size:53px}.tablet .reading .unit{font-size:16px}.tablet .temperatures{grid-template-columns:minmax(0,1fr) 165px}.tablet .target-box{padding:8px 6px}.tablet .target .target-value{font-size:31px!important}}@container(max-width:690px){.tablet .zones,.tablet .history-zones,.tablet .cooling-grid{grid-template-columns:1fr}}@container(max-width:330px){.summary .temperatures{grid-template-columns:1fr}.summary .temperatures>div:first-child{display:flex;align-items:center;justify-content:space-between;gap:6px}.summary .eyebrow{display:none}.summary .following{max-width:110px}.summary .target-box{margin-top:6px}.summary .reading{font-size:42px}}'
    , ':host{--cs-teal:#6ff5df}.graph{position:relative;touch-action:pan-y pinch-zoom;cursor:crosshair;isolation:isolate}.graph:focus-visible{outline:2px solid #6ff5df;outline-offset:4px;border-radius:4px}.graph svg{shape-rendering:geometricPrecision}.graph text{fill:#9eafb6;font-size:11px}.legend i{background:#6ff5df;height:3px}.legend i.target-key{background:#ffd08a;height:2px}.graph-tooltip{position:absolute;z-index:4;top:4px;min-width:168px;max-width:calc(100% - 8px);max-height:calc(100% - 8px);overflow:auto;background:#07100f;border:1px solid #53726d;border-radius:10px;padding:8px 10px;color:#f2f8f7;box-shadow:0 4px 16px #0009;cursor:default;line-height:1.25;font-size:11px;pointer-events:auto}.graph-tooltip.pinned{border-color:#6ff5df}.graph-tooltip-head{display:flex;align-items:center;gap:8px;justify-content:space-between;font-size:10px;color:#bdcece;white-space:nowrap;margin-bottom:5px}.graph-tooltip button{border:0;background:transparent;width:26px;height:24px;padding:0;font-size:20px;line-height:1;color:#cad9d8;border-radius:5px}.graph-tooltip-row{display:flex;align-items:center;justify-content:space-between;gap:14px;min-height:20px}.graph-tooltip-row span{display:flex;align-items:center;gap:6px}.graph-tooltip-row i{width:7px;height:7px;border-radius:50%;display:inline-block;flex:none}.graph-tooltip-row b{font-weight:550;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap}.graph-tooltip-row.heat-row{margin-top:3px;padding-top:4px;border-top:1px solid #253532;color:#aebcbd}.graph-tooltip-row.heat-row b{font-size:11px}.graph .chart-cursor{stroke:#c7d8d5;stroke-width:1;stroke-dasharray:3 3;pointer-events:none}.graph .chart-marker{fill:#07100f;stroke-width:2;pointer-events:none}.runtime-day{padding:0;border:0;background:transparent;border-radius:5px;min-width:0}.runtime-day:hover{background:#16201f}.runtime-day[aria-pressed=true]{background:#1a2926;outline:1px solid #48796e}.runtime .chart-title{flex-wrap:wrap;gap:6px}'
    , '.graph-tooltip{padding:6px 10px}.graph-tooltip-row{min-height:18px}'
    , '.legend i{height:2px}.legend i.target-key{height:1.5px}.legend i.furnace-key,.room-legend i.furnace-key{width:10px;height:8px;border-radius:2px;background:#ff9b52}.heat-row.on b{color:#ffb47c}.heat-row.on i{background:#ff9b52}'
    , '.room-legend{flex-wrap:wrap;gap:8px 14px}.chart-title{flex-wrap:wrap;gap:6px}.room-name{min-width:0;overflow:hidden}.room-name span{overflow:hidden;text-overflow:ellipsis}'
    , '.target-label{display:flex;align-items:center;justify-content:center;gap:4px;min-height:14px}.target-label ha-icon{--mdc-icon-size:14px}.target-box.alarm-active{border-color:#416c64;background:#111e1c}.target-box.alarm-active .target-label,.target-box.alarm-active .hold{color:var(--cs-teal)}.target-box .hold{overflow-wrap:anywhere}'
    , '.info{font:inherit;letter-spacing:inherit;color:inherit;cursor:pointer;text-align:inherit}.zone .info,.top .info,.footer .info,.room-legend .info,.legend .info,.graph-tooltip .info{background:transparent;border:0;min-height:0;width:auto;height:auto;padding:0;border-radius:5px}.info:hover{filter:brightness(1.2)}.info:focus-visible{outline:2px solid var(--cs-teal);outline-offset:4px}.zone .reading{font-size:72px;line-height:1;font-weight:300;letter-spacing:-3px;display:block}.zone .following{display:flex;min-height:30px;text-align:left}.zone .demand-label{display:flex;width:100%}.zone .room-name{text-align:left}.zone .room-temp{width:100%;text-align:right}.zone .room-score{width:100%;display:flex;min-height:28px}.room-legend button,.legend button{display:inline-flex;align-items:center;gap:4px;font-size:inherit}.graph-tooltip button.graph-tooltip-row{width:100%;display:flex;justify-content:space-between;padding:3px 0;font-size:11px;gap:16px}.top .metric{display:flex;min-height:36px;padding:9px 12px;background:#101719;border:1px solid #263034;border-radius:12px}.zone .status{padding:5px 8px;font-size:11px}.footer .info{font-size:11px;color:#98a4a8}.wall .zone .reading{font-size:62px}.summary .zone .reading{font-size:47px}.summary .zone .following{min-height:24px}ha-card{background:#000;box-shadow:none;border:0} [data-catalog-status]{padding:10px;color:#a8b7bc;font-size:13px}[data-catalog-status]:empty{display:none}@media(max-width:350px){.wall .zone .reading{font-size:50px}.zone .room{grid-template-columns:minmax(70px,1fr) 55px 72px;gap:6px}.top .metric{padding:6px 8px}}'
    , '.summary .temperatures{grid-template-columns:minmax(0,1fr) 164px}.summary .target{gap:2px}.summary .target button{width:30px;height:40px}.summary .target .target-value{font-size:28px!important;min-width:76px}.summary .target-box{padding:9px 4px}@media(max-width:330px){.summary .zone{padding:12px}.summary .reading{font-size:42px}.summary .temperatures{grid-template-columns:minmax(0,1fr) 158px}}'
    , '.zone button.tuning{margin-top:12px;min-height:28px;color:#9aadaf;font-size:11px}.summary .tuning{display:none}'
    , '.zone{container-type:inline-size}@media(max-width:650px){.tablet .top{flex-wrap:wrap;row-gap:10px}.tablet .identity{flex:1 1 100%}}@container(max-width:365px){:host .zone .temperatures{grid-template-columns:minmax(0,1fr) 164px;gap:8px}:host .zone .reading{font-size:48px}:host .zone .target{gap:2px}:host .zone .target button{width:30px}:host .zone .target .target-value{font-size:28px!important;min-width:76px}:host .zone .target-box{padding:9px 4px}}@container(max-width:280px){:host .zone .temperatures{grid-template-columns:minmax(0,1fr) 150px}:host .zone .reading{font-size:43px}:host .zone .target button{width:28px}:host .zone .target .target-value{font-size:27px!important;min-width:72px}}'
    , '.zone button.alarm-preview{display:flex;align-items:center;gap:9px;width:100%;padding:10px 12px;margin-top:12px;border:1px solid #29413e;border-radius:12px;background:#101d1b;color:#b8dbd5;text-align:left;min-height:49px}.alarm-preview ha-icon{--mdc-icon-size:18px;flex:none}.alarm-preview span{min-width:0}.alarm-preview strong,.alarm-preview small{display:block}.alarm-preview strong{font-size:12px;font-weight:500}.alarm-preview small{font-size:10px;line-height:1.5;color:#96b5b0;overflow-wrap:anywhere}.zone .alarm-preview.active{border-color:#478c7d}.zone .alarm-preview.paused{background:#1c1813;border-color:#50402d;color:#e0c39a}.alarm-preview.paused small{color:#baa587}.summary .zone button.alarm-preview{padding:8px 10px;margin-top:10px}.summary .alarm-preview small{font-size:10px}'
    , '.zone button.occupancy-setting{display:block;width:100%;min-height:28px;margin-top:10px;padding:0;text-align:right;color:#9aadaf;font-size:10px}.summary .zone button.occupancy-setting{display:none}.room.below-minimum .room-score{opacity:.55}'
    , ':host{container-type:inline-size}.temperatures{grid-template-columns:minmax(0,1fr) minmax(184px,.9fr)}.target{display:grid;grid-template-columns:36px minmax(72px,1fr) 36px;gap:4px}.target button{width:36px;height:44px}.target .target-value{width:100%!important;min-width:0;font-size:32px!important;letter-spacing:-.8px}.target-box{min-width:0;padding:10px}.zone-title{min-width:0;font-size:clamp(16px,3.8cqi,20px);text-align:left}.zone-title span{overflow-wrap:anywhere}.zone .status{flex:none;white-space:nowrap}.zone-head{gap:8px}.single{border:1px solid var(--cs-edge);border-radius:22px;overflow:hidden}.single .wrap{max-width:none;padding:18px}.single .top,.single .footer,.single .zone-tabs{display:none!important}.single .zones,.single .history-zones{grid-template-columns:minmax(0,1fr)}.single .zone,.single .history-card{padding:0;border:0;background:transparent}.single .navigation{margin:16px 0 0;gap:8px;flex-wrap:wrap}.single .tabs{flex:1}.single .tabs button{flex:1;padding:7px 12px}.single .range{margin-left:auto}.single .zone-title img{width:26px;height:26px;flex:none}.single .history-card h2{font-size:18px}.single.summary .navigation{display:none}.single.wall .zone{border-radius:0}.single .zone-title{flex:1}.single .zone-head .power{width:40px;height:40px;flex:none}.single .chart-block{margin-top:16px}.single .room{min-height:36px}.single .occupancy-setting{text-align:left}.single .target-box{background:#101416}.single .zone .reading{font-size:clamp(48px,12cqi,68px)}@container(max-width:360px){.temperatures{grid-template-columns:1fr;gap:10px}.temperatures>div:first-child{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.temperatures .eyebrow{display:none}.zone .following{max-width:145px;min-height:24px;margin:0}.target-box{width:100%}.target{grid-template-columns:44px minmax(72px,1fr) 44px}.target button{width:44px}.presets{gap:4px}.presets button ha-icon{display:none}.source-demand{gap:10px}.single .wrap{padding:14px}.zone .room{grid-template-columns:minmax(70px,1fr) 52px 68px;gap:6px}.single .navigation{margin-top:12px}}'
    , ':host{display:flex;flex-direction:column;min-width:0}ha-card{width:100%;flex:1;display:flex;flex-direction:column}.wrap{width:100%}.tablet .zone{display:flex;flex-direction:column}.tablet .rooms{flex:1;align-content:start;grid-auto-rows:min-content}.single.tablet .wrap{display:flex;flex-direction:column;flex:1;margin:0}.single.tablet .overview-panel,.single.tablet .zones{display:flex;flex-direction:column;flex:1}.single.tablet .zone{flex:1}.learning-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:14px}.zone .learning-cell.info{display:flex;align-items:flex-start;flex-direction:column;gap:5px;background:#0c1112;border:1px solid #243031;border-radius:12px;padding:10px 11px;min-height:64px;text-align:left;width:100%;line-height:1.3}.learning-cell small{color:#9baaaa;font-size:11px}.learning-cell strong{font-size:13px;font-weight:500;overflow-wrap:anywhere;color:#d2e9e3}.learning-cell[data-confidence=Learning] strong{color:#dfc197}.wall .learning-grid,.summary .learning-grid,.tablet .tuning{display:none}.tabbed .zone-tabs{display:flex;margin-bottom:14px}.tabbed .zone-tabs button{flex:1;min-height:42px}.tabbed .zones,.tabbed .history-zones{grid-template-columns:minmax(0,1fr)}.tabbed .top{display:flex;justify-content:center}.tabbed .top .identity h1{display:none}.tabbed .metrics{flex-wrap:wrap;justify-content:center}.tabbed .wrap{max-width:780px}.tabbed .zone{border:0;padding:0;background:#000}.tabbed .room{min-height:34px}.hub-summary .presets{display:none}.hub-summary .zone{border:0;background:#000;padding:0}.hub-summary.single{border:1px solid var(--cs-edge);border-radius:20px}.hub-summary.single .wrap{padding:16px}.hub-summary .zone-title{font-size:16px}.hub-summary .reading{font-size:clamp(48px,14cqi,68px)!important}.hub-summary .temperatures{gap:18px;grid-template-columns:minmax(0,1fr) minmax(145px,.8fr)}.hub-summary .target-box{padding:12px 8px}.hub-summary .following{font-size:13px;min-height:28px}.hub-summary .expand-card{display:flex;align-items:center;justify-content:space-between;width:100%;min-height:36px;margin-top:12px;padding:0 4px;font-size:12px;color:#a9bfbc;background:transparent;border:0}.hub-summary .expand-card ha-icon{--mdc-icon-size:17px}@container(max-width:360px){.hub-summary .temperatures{grid-template-columns:1fr;gap:8px}.learning-grid{gap:6px}.zone .learning-cell.info{padding:9px;min-height:65px}}'
    , '.learning-disclosure{margin-top:12px;border:1px solid #263235;border-radius:12px}.learning-disclosure>summary{cursor:pointer;padding:10px 12px;color:#adbec0;font-size:12px;font-weight:650}.learning-disclosure>summary:hover{color:#e9f4f4}.learning-disclosure .learning-grid{margin:0;padding:0 10px 10px}'
    , '.presets.has-vacation{grid-template-columns:repeat(5,minmax(0,1fr))}.presets.has-vacation button ha-icon{display:none}.presets.has-vacation button{font-size:11px}@container(max-width:310px){.presets.has-vacation{grid-template-columns:repeat(3,minmax(0,1fr))}}'
    , '.legend{flex-wrap:wrap;row-gap:4px}.legend i.target-key{background:repeating-linear-gradient(90deg,#ffd08a 0 5px,transparent 5px 8px)}.legend i.preheat-key{background:'+preheatColor+';position:relative}.legend i.preheat-key:before{content:"";position:absolute;top:-2px;left:0;width:6px;height:6px;background:'+preheatColor+';transform:rotate(45deg)}.legend [data-preheat-key]{color:'+preheatColor+'}.legend [data-preheat-key][hidden]{display:none}.chart-block{container-type:inline-size}@container(max-width:365px){.chart-title:has([data-preheat-key]:not([hidden]))>span{display:none}.chart-title .legend{width:100%;justify-content:space-between;column-gap:5px}}'
    , '.graph-tooltip.preheating{padding:4px 8px}.graph-tooltip.preheating .graph-tooltip-head{margin:0}.graph-tooltip.preheating button.graph-tooltip-row{padding:1px 0;min-height:17px;gap:8px}.graph-tooltip.preheating .heat-row{margin-top:1px}.graph-tooltip .preheat-row{color:'+preheatColor+'}'
  ].join('\n');

  const layouts = {full:'tablet',medium:'wall',compact:'summary'};
  class ComfortSenseDashboard extends HTMLElement {
    static defaultLayout='full';
    static getConfigElement() { return document.createElement('comfort-sense-card-editor'); }
    static getStubConfig() { return {type:'custom:comfort-sense-card',layout:this.defaultLayout}; }

    constructor() {
      super(); this.attachShadow({mode:'open'}); this._tab='overview'; this._zone=0; this._hours=6;
      this._history={}; this._historyLast=0; this._historyRange=0; this._historyBusy=false; this._runtime=[]; this._lastRefs=[];
      this._graphModels=new WeakMap(); this._graphSelections=new WeakMap(); this._graphBound=new WeakSet();
      this._roomCatalog=new Map();
      this._setpoints=new Map();
    }
    setConfig(config) {
      const layout=config.layout||({tablet:'full',wall:'medium',summary:'compact'}[config.variant])||this.constructor.defaultLayout;
      if(!layouts[layout])throw new Error('Choose Full, Medium or Compact');
      const selected=config.entities||(config.entity?[config.entity]:config.zones?.map(z=>z.entity));
      if(selected&&(!Array.isArray(selected)||selected.some(id=>!/^climate\.[a-z0-9_]+$/.test(id))))throw new Error('Select Comfort Sense thermostats');
      this._options={...config,layout};
      this._config={...config,expand_on_tap:layout==='compact'&&!!config.expand_on_tap,single:selected?.length===1,cooling:(config.cooling||[]).map(a=>typeof a==='string'?{entity:a,name:a}:a),layout,variant:layouts[layout],title:config.title||'Comfort Sense',zones:(config.zones||[]).map(z=>({...z}))};
      this._roomCatalog=new Map();this._syncRooms(false);
      this._restoreView();
      this._history={};this._historyLast=0;this._historyRange=0;this._lastRefs=[];
      this._build();
      if(this._hass){this._update(true);this._fetchHistory();this._queueCatalog();}
    }
    set hass(hass) {
      this._hass=hass;if(!this._config)return;
      const signature=JSON.stringify(this._config.zones.map(z=>{
        const a=this._state(z.entity)?.attributes||{};
        return [z.entity,Object.keys(a.rooms||{}),Object.entries(a.room_protection||{}).map(([id,r])=>[id,r.name])];
      }));
      if(!this._catalogAt||signature!==this._metadataSignature||this._entitiesRef!==hass.entities){
        this._metadataSignature=signature;this._entitiesRef=hass.entities;this._queueCatalog();
      }
      const changed=this._syncRooms();this._update();
      if(changed)this._drawAll();
      if(changed||!this._historyLast)this._fetchHistory();
      if(this._tab==='history'&&!this._runtimeFetched)this._fetchRuntime();
    }
    _queueCatalog() {
      if(this._catalogTimer||this._catalogBusy||!this._hass?.callWS)return;
      this._catalogTimer=setTimeout(()=>{this._catalogTimer=null;this._loadCatalog();},100);
    }
    async _loadCatalog() {
      if(this._catalogBusy||!this._hass?.callWS)return;
      this._catalogBusy=true;
      try{
        const data=await this._hass.callWS({type:'comfort_sense/dashboard'});
        if(!Array.isArray(data.thermostats))throw new Error('Invalid thermostat catalog');
        const selected=this._options.entities||(this._options.entity?[this._options.entity]:this._options.zones?.map(z=>z.entity));
        const zones=(selected?.length?selected.map(id=>data.thermostats.find(z=>z.entity===id)).filter(Boolean):data.thermostats)
          .map(z=>({...this._options.zones?.find(old=>old.entity===z.entity),...z,configured:true}));
        const previous=this._config.zones;
        const topology=previous.map(z=>z.entity).join(',')!==zones.map(z=>z.entity).join(',');
        const selectedEntity=previous[this._zone]?.entity;
        const view=this._captureView();
        this._config.zones=zones;
        for(const id of this._setpoints.keys())if(!zones.some(z=>z.entity===id))this._clearSetpoint(id);
        this._zone=Math.max(0,zones.findIndex(z=>z.entity===(selectedEntity||this._options.initial_entity)));
        this._catalogAt=Date.now();this._catalogError=false;
        for(const id of this._roomCatalog.keys())if(!zones.some(z=>z.entity===id))this._roomCatalog.delete(id);
        this._syncRooms(!topology);
        if(topology){this._build();this._restoreInteraction(view);}
        zones.forEach((z,i)=>{
          this._text('[data-zone-title="'+i+'"]',z.name);
          this._text('[data-history-title="'+i+'"]',z.name);
          this._text('[data-zone-tab="'+i+'"]',z.name);
        });
        this._update(true);this._drawAll();this._fetchHistory();
        this._text('[data-catalog-status]',zones.length?'':'No Comfort Sense thermostats selected');
      }catch(error){
        if(!this._catalogError)console.warn('Comfort Sense discovery unavailable',error);
        this._catalogError=true;
        if(!this._config.zones.length)this._text('[data-catalog-status]','Waiting for Comfort Sense. Restart HA after installing the integration update.');
      }finally{this._catalogBusy=false;}
    }
    _captureView() {
      const node=this.shadowRoot.activeElement;
      const data=node?.dataset;
      const zoneIndex=Number(data?.index??data?.source??data?.chart?.split('-')[0]??node?.closest('[data-zone]')?.dataset.zone);
      return {focus:data?{...data,zoneEntity:this._config.zones[zoneIndex]?.entity}:null,
        learning:this._all('[data-learning-zone][open]').map(n=>this._config.zones[Number(n.dataset.learningZone)]?.entity),
        graphs:this._all('[data-chart]').map(n=>({entity:this._config.zones[Number(n.dataset.chart.split('-')[0])]?.entity,
          kind:n.dataset.chart.split('-').slice(1).join('-'),selection:{...this._graphSelections.get(n)}}))};
    }
    _restoreInteraction(view) {
      this._all('[data-learning-zone]').forEach(node=>{
        node.open=view.learning.includes(this._config.zones[Number(node.dataset.learningZone)]?.entity);
      });
      for(const saved of view.graphs){
        const index=this._config.zones.findIndex(z=>z.entity===saved.entity);
        const node=this._query('[data-chart="'+index+'-'+saved.kind+'"]');
        if(node&&Object.hasOwn(saved.selection,'time'))this._graphSelections.set(node,saved.selection);
      }
      const f=view.focus;if(!f)return;
      const index=this._config.zones.findIndex(z=>z.entity===f.zoneEntity);
      let selector=f.chart?'[data-chart="'+index+'-'+f.chart.split('-').slice(1).join('-')+'"]':
        f.learning?'[data-learning="'+index+'-'+f.learning.slice(f.learning.indexOf('-')+1)+'"]':
        f.learningToggle!==undefined?'[data-learning-toggle="'+index+'"]':
        f.source!==undefined?'[data-source="'+index+'"]':f.action?'[data-action="'+f.action+'"][data-index="'+index+'"]':
        f.entity?'[data-entity="'+window.CSS.escape(f.entity)+'"]':null;
      if(selector)this._query(selector)?.focus({preventScroll:true});
    }
    getCardSize() { return this._config?.variant==='summary'?4:this._config?.variant==='wall'?9:12; }
    getGridOptions() { return {columns:12,rows:'auto',min_columns:6}; }
    connectedCallback() {
      clearInterval(this._catalogPoll);this._catalogPoll=setInterval(()=>this._loadCatalog(),30000);this._queueCatalog();
      this._clock=setInterval(()=>this._update(true),60000);
      this._poll=setInterval(()=>{if(!document.hidden)this._fetchHistory();},120000);
      this._resize=new ResizeObserver(()=>this._drawAll()); this._resize.observe(this);
      this._fetchHistory();
    }
    disconnectedCallback() { clearInterval(this._clock);clearInterval(this._poll);clearInterval(this._catalogPoll);clearTimeout(this._catalogTimer);this._catalogTimer=null;this._resize?.disconnect(); }
    _state(id) { return this._hass?.states[id]; }
    _value(id) { return number(this._state(id)?.state); }
    _unit(zone) { return this._state(zone.entity)?.attributes.temperature_unit || this._hass?.config?.unit_system?.temperature || '°C'; }
    _fmt(value,decimal=true) { return value===null ? '—' : value.toFixed(decimal?1:0); }
    _time(value) { return new Date(value).toLocaleTimeString(this._hass?.locale?.language || 'en-US',{hour:'numeric',minute:'2-digit',timeZone:this._hass?.config?.time_zone}); }
    _duration(value) { const minutes=Math.round((value||0)*60);return value===null?'—':Math.floor(minutes/60)+'h '+String(minutes%60).padStart(2,'0')+'m'; }
    _alarmContext(state,now=Date.now()) {
      const a=state?.attributes||{};
      if(state?.state!=='heat'||['manual','away','boost','vacation'].includes(a.preset_mode))return null;
      const until=a.manual_hold_until;
      if(until&&(typeof until==='number'?until*1000:Date.parse(until))>now)return null;
      // Room schedule rows contain the plans selected by Comfort Sense after arbitration.
      // An upcoming alarm or one displaced by another schedule is not an active target.
      const plan=Object.values(a.rooms||{}).map(r=>r?.schedule).find(p=>p?.active===true&&p.binding_id==='morning_alarm');
      if(!plan)return null;
      const start=number(plan.start??plan.deadline),end=number(plan.end);
      if(start===null||end===null||end<=start||now>=end*1000)return null;
      const preheat=now<start*1000;
      return {label:preheat?'Alarm preheat':'Alarm comfort',
        detail:(preheat?'Ready by ':'Until ')+this._time((preheat?start:end)*1000)};
    }
    _morningPreview(state,now=Date.now()) {
      if(!state||['unknown','unavailable'].includes(state.state))return null;
      const a=state.attributes||{};
      const plan=a.morning_plan||a.schedules?.find(p=>p.binding_id==='morning_alarm');
      if(a.preset_mode==='vacation'||!plan||plan.binding_id!=='morning_alarm')return null;
      const start=number(plan.start),end=number(plan.end);
      if(start===null||end===null||end<=start||now>=end*1000||start*1000-now>86400000)return null;
      const unit=a.temperature_unit||this._hass?.config?.unit_system?.temperature||'°C';
      const target=this._convertTemperature(number(plan.target),a.controller_temperature_unit||'°C',unit);
      if(target===null)return null;
      const source={Average:'Average of all rooms',Auto:'Occupied rooms'}[plan.source]||a.room_protection?.[plan.source]?.name||plan.source_name||'Selected room';
      const goal=source+' · '+String(Number(target.toFixed(1)))+unit;
      const when=new Intl.DateTimeFormat(this._hass?.locale?.language||'en-US',{weekday:'short',hour:'numeric',minute:'2-digit',timeZone:this._hass?.config?.time_zone}).format(new Date(start*1000));
      const pauses={off:'Heating is off',shadow:'Shadow mode · no heater control',manual_hold:'Paused by manual hold',away:'Paused while Away',boost:'Paused by Boost',overridden:'Another schedule has priority',unavailable:'Waiting for temperature'};
      let status=plan.status;
      if(state.state==='off')status='off';
      else if(a.shadow_mode)status='shadow';
      else if(a.preset_mode==='manual'||a.manual_hold_until&&(typeof a.manual_hold_until==='number'?a.manual_hold_until*1000:Date.parse(a.manual_hold_until))>now)status='manual_hold';
      else if(['away','boost'].includes(a.preset_mode))status=a.preset_mode;
      const active=this._alarmContext(state,now);
      if(status==='waiting_for_sensors')return {title:'Alarm · '+when,detail:goal+' · Waiting for '+(plan.waiting_for?.join(', ')||'temperature sensors'),status};
      if(pauses[status])return {title:'Alarm · '+when,detail:goal+' · '+pauses[status],status};
      if(active)return {title:active.label,detail:goal+' · '+active.detail,status:'active'};
      if(plan.active===true)return {title:'Alarm · '+when,detail:goal+' · Another schedule has priority',status:'overridden'};
      let detail=plan.preheat_enabled===false?'Target changes at alarm':plan.heat_needed===false?'At target now':null;
      const estimated=number(plan.estimated_start);
      if(!detail&&estimated!==null)detail=(estimated*1000>now?'Starts ≈ ':'Start due ≈ ')+this._time(estimated*1000);
      if(!detail)detail='Start estimate pending';
      if(plan.preheat_enabled!==false&&plan.reachable===false&&status!=='unavailable')detail+=' · Target may be late';
      return {title:'Alarm · '+when,detail:goal+' · '+detail,status:status||'scheduled'};
    }
    _query(selector) { return this.shadowRoot.querySelector(selector); }
    _all(selector) { return [...this.shadowRoot.querySelectorAll(selector)]; }
    _text(selector,value) { const node=this._query(selector); if(node && node.textContent!==String(value))node.textContent=String(value); }
    _rooms(zone) { return this._roomCatalog.get(zone.entity)??zone.rooms??[]; }
    _syncRooms(render=true) {
      let changed=false;
      for(const [index,zone] of this._config.zones.entries()){
        const state=this._state(zone.entity),a=state?.attributes;
        // Missing startup attributes do not mean that configured rooms were removed.
        if(!zone.configured&&(!state||['unknown','unavailable'].includes(state.state)||!a?.rooms||typeof a.rooms!=='object'||Array.isArray(a.rooms)))continue;
        const prior=zone.configured?(this._roomCatalog.get(zone.entity)||[]):this._rooms(zone);
        const rooms=zone.configured?zone.rooms:Object.entries(a.rooms).filter(([id,data])=>!id.startsWith('_')&&data&&typeof data==='object').map(([id,data],i)=>({
          id,name:a.room_protection?.[id]?.name||data.name||prior.find(r=>r.id===id)?.name||'Room '+(i+1),dynamic:true
        }));
        // Comfort Sense requires a room; an empty map is its initialization state.
        if(!rooms.length)continue;
        if(JSON.stringify(prior)===JSON.stringify(rooms))continue;
        this._roomCatalog.set(zone.entity,rooms);changed=true;
        if(render){
          const list=this._query('[data-zone="'+index+'"] .rooms');
          if(list){
            const focused=this.shadowRoot.activeElement;
            const existing=new Map([...list.children].map(n=>[n.dataset.roomId,n]));
            rooms.forEach((room,j)=>{
              let node=existing.get(room.id);
              if(!node){const template=document.createElement('template');template.innerHTML=this._roomMarkup(room,index,j);node=template.content.firstElementChild;}
              node.dataset.room=index+'-'+j;node.dataset.roomId=room.id;
              node.querySelector('.room-temp').dataset.entity=room.temperature||zone.entity;
              node.querySelector('.room-score').dataset.entity=room.occupancy||zone.entity;
              const title=node.querySelector('.room-name span');title.textContent=room.name;title.title=room.name;
              node.querySelector('.room-name').dataset.entity=room.temperature||zone.entity;
              for(const button of node.querySelectorAll('.room-name,.room-temp'))button.setAttribute('aria-label',room.name+' temperature');
              node.querySelector('.room-score').setAttribute('aria-label',room.name+' occupancy');
              for(const child of node.querySelectorAll('[data-presence],[data-room-temp],[data-room-score],[data-room-bar]')){
                for(const key of ['presence','roomTemp','roomScore','roomBar'])if(Object.hasOwn(child.dataset,key))child.dataset[key]=index+'-'+j;
              }
              list.append(node);existing.delete(room.id);
            });
            for(const node of existing.values())node.remove();
            if(focused?.isConnected&&this.shadowRoot.activeElement!==focused)focused.focus({preventScroll:true});
          }
          const legend=this._query('[data-room-legend="'+index+'"]');
          if(legend)legend.innerHTML=this._roomLegend(zone);
        }
      }
      return changed;
    }
    _roomMarkup(room,index,j) {
      const key=index+'-'+j,zone=this._config.zones[index];
      const temp=esc(room.temperature||zone?.entity||''),occupancy=esc(room.occupancy||zone?.entity||'');
      return '<div class="room" data-room="'+key+'" data-room-id="'+esc(room.id)+'"><button class="room-name info" data-entity="'+temp+'" aria-label="'+esc(room.name)+' temperature"><i class="presence" data-presence="'+key+'"></i><span title="'+esc(room.name)+'">'+esc(room.name)+'</span></button><button class="room-temp info" data-entity="'+temp+'" data-room-temp="'+key+'" aria-label="'+esc(room.name)+' temperature">—</button><button class="room-score info" data-entity="'+occupancy+'" aria-label="'+esc(room.name)+' occupancy"><span class="track"><i data-room-bar="'+key+'" style="width:0"></i></span><span data-room-score="'+key+'">—</span></button></div>';
    }
    _roomLegend(zone) {
      return this._rooms(zone).map((r,j)=>'<button class="info" data-entity="'+esc(r.temperature||zone.entity)+'"><i style="background:'+roomColors[j%roomColors.length]+'"></i>'+esc(r.name)+'</button>').join('')+this._heatLegend(zone);
    }
    _convertTemperature(value,from,to) {
      if(value===null)return null;
      return from===to?value:from==='°C'&&to==='°F'?value*1.8+32:from==='°F'&&to==='°C'?(value-32)/1.8:value;
    }
    _roomReading(zone,room) {
      if(!room.dynamic)return {temperature:this._value(room.temperature),occupancy:this._value(room.occupancy),occupied:this._state(room.presence)?.state==='on'};
      const state=this._state(zone.entity),a=state?.attributes||{},data=!state||['unknown','unavailable'].includes(state.state)?null:a.rooms?.[room.id];
      const score=number(data?.occupancy);
      return {temperature:this._convertTemperature(number(data?.temperature),a.controller_temperature_unit||'°C',this._unit(zone)),
        occupancy:score===null?null:score*100,occupied:data?.occupied===true};
    }
    _zoneMarkup(z,i) {
      const key=String(i);
      return '<section class="zone" data-zone="'+key+'"><header class="zone-head"><button class="zone-title info" data-entity="'+esc(z.entity)+'">'+icon(z.icon || 'home-thermometer-outline')+'<span data-zone-title="'+key+'">'+esc(z.name)+'</span></button><button class="status info" data-entity="'+esc(z.relay||z.entity)+'" data-status="'+key+'">Idle</button><button class="power" data-action="power" data-index="'+key+'" aria-label="Heating power">'+icon('power')+'</button></header>'+
        '<div class="temperatures"><div><div class="eyebrow">Room</div><button class="reading info" data-entity="'+esc(z.entity)+'" aria-label="'+esc(z.name)+' thermostat" data-reading="'+key+'">—</button><button class="following info" data-entity="'+esc(z.active_room||z.entity)+'">'+icon('crosshairs-gps')+'<span data-following="'+key+'">—</span></button></div><div class="target-box" data-target-box="'+key+'"><div class="target-label"><ha-icon icon="mdi:alarm" data-alarm-icon="'+key+'" hidden></ha-icon><span data-target-label="'+key+'">Set to</span></div><div class="target"><button data-action="minus" data-index="'+key+'" aria-label="'+esc(z.name)+' lower temperature">−</button><button class="target-value" data-action="more" data-index="'+key+'" aria-label="'+esc(z.name)+' thermostat" data-target="'+key+'">—</button><button data-action="plus" data-index="'+key+'" aria-label="'+esc(z.name)+' raise temperature">+</button></div><div class="hold" data-hold="'+key+'">Comfort</div></div></div>'+
        '<div class="presets">'+Object.entries(presetIcons).map(([preset,glyph])=>
          '<button data-action="preset" data-index="'+key+'" data-preset="'+preset+'" aria-label="'+esc(z.name)+' '+names[preset]+' preset"'+(preset==='vacation'?' hidden':'')+'>'+icon(glyph)+names[preset]+'</button>').join('')+'</div>'+
        '<button class="alarm-preview info" data-alarm-preview="'+key+'" data-entity="'+esc(z.ready_by||z.entity)+'" hidden>'+icon('alarm')+'<span><strong data-alarm-preview-title="'+key+'"></strong><small data-alarm-preview-detail="'+key+'"></small></span></button>'+
        '<div class="source-demand"><label class="source">'+icon('home-search-outline')+'<select data-source="'+key+'" aria-label="'+esc(z.name)+' room source"></select></label><div><button class="demand-label info" data-entity="'+esc(z.demand||z.entity)+'" title="Requested heater on-time; tap for details"><span>Heat demand</span><b data-demand="'+key+'">—</b></button><div class="track"><i data-duty="'+key+'" style="width:0"></i></div></div></div>'+
        '<button class="occupancy-setting info" data-occupancy-setting="'+key+'" data-entity="'+esc(z.minimum_occupancy||z.entity)+'" hidden></button>'+
        '<div class="rooms">'+this._rooms(z).map((r,j)=>this._roomMarkup(r,i,j)).join('')+'</div>'+
        '<button class="tuning info" data-tuning="'+key+'" hidden></button>'+
        (this._config.variant==='tablet'?'<details class="learning-disclosure" data-learning-zone="'+key+'">'+
          '<summary data-learning-toggle="'+key+'">Learning &amp; compensation</summary>'+
          '<div class="learning-grid">'+Object.entries(learningLabels).map(([id,label])=>'<button class="learning-cell info" aria-haspopup="dialog" data-learning="'+key+'-'+id+'"><small>'+label+'</small><strong>—</strong></button>').join('')+'</div></details>':'')+
        (this._config.expand_on_tap?'<button class="expand-card" data-action="expand" data-index="'+key+'">Full thermostat controls'+icon('arrow-expand')+'</button>':'')+
        '<div class="chart-block">'+this._temperatureHeading(z,'Temperature')+'<div class="graph" data-chart="'+key+'-temperature"></div></div></section>';
    }
    _temperatureHeading(zone,label) {
      return '<div class="chart-title"><span>'+label+'</span><div class="legend"><span><i></i>Room</span><span><i class="target-key"></i>Target</span>'+
        '<button class="info" data-preheat-key data-entity="'+esc(zone.ready_by||zone.entity)+'" hidden><i class="preheat-key"></i>Preheat</button>'+
        this._heatLegend(zone)+'</div></div>';
    }
    _heatLegend(zone) {
      return this._config.furnace||zone.relay?'<button class="info" data-entity="'+esc(this._config.furnace||zone.relay||zone.entity)+'"><i class="furnace-key"></i>'+(this._config.furnace?'Furnace on':'Heat call')+'</button>':'';
    }
    _build() {
      if (!this._config) return;
      const c=this._config;
      this.shadowRoot.innerHTML='<style>'+CSS+'</style><ha-card class="'+esc(c.variant)+(c.single?' single':'')+(c.zone_tabs?' tabbed':'')+(c.expand_on_tap?' hub-summary':'')+'"><div class="wrap">'+
        '<header class="top"><div class="identity"><img src="/comfort_sense_static/icon.png" alt="Comfort Sense"><h1>'+esc(c.title)+'</h1></div><div class="metrics"><button class="metric info" data-global-more="outdoor">'+icon('thermometer')+'<span><small>Outside </small><b data-outdoor>—</b></span></button><button class="metric power-metric info" data-global-more="furnace" data-furnace-chip>'+icon('fire')+'<span><small>Furnace </small><b data-furnace>Idle</b></span></button><button class="metric runtime-metric info" data-global-more="runtime">'+icon('timer-outline')+'<span><small>Today </small><b data-runtime>—</b></span></button></div></header>'+
        '<div class="navigation"><nav class="tabs" aria-label="Climate pages">'+[['overview','Heating'],['history','History'],['cooling','Cooling']].map(([id,title])=>'<button data-tab="'+id+'" aria-selected="'+(id===this._tab)+'">'+title+'</button>').join('')+'</nav><div class="range" aria-label="History range">'+[6,12,24].map(h=>'<button data-range="'+h+'" aria-selected="'+(h===this._hours)+'">'+h+'h</button>').join('')+'</div></div>'+
        '<nav class="zone-tabs" aria-label="Heating zone">'+c.zones.map((z,i)=>'<button data-zone-tab="'+i+'" aria-selected="'+(i===this._zone)+'">'+esc(z.name)+'</button>').join('')+'</nav>'+
        '<div class="overview-panel"><div class="zones">'+c.zones.map((z,i)=>this._zoneMarkup(z,i)).join('')+'</div></div>'+
        '<div class="history-panel" hidden><div class="history-zones">'+c.zones.map((z,i)=>'<section class="history-card" data-history-zone="'+i+'"><h2 data-history-title="'+i+'">'+esc(z.name)+'</h2><div class="chart-block"><div class="chart-title">Room temperatures</div><div class="graph room-chart" data-chart="'+i+'-rooms"></div></div><div class="chart-block"><div class="chart-title"><span>Occupancy</span><span class="subtle" data-reaction="'+i+'">Last '+this._reactionMinutes(i)+' min · %</span></div><div class="graph" data-chart="'+i+'-occupancy"></div></div></section>').join('')+'</div><section class="runtime"><div class="chart-title"><h2>Furnace runtime</h2><span>7 days</span></div><div class="runtime-bars" data-runtime-bars></div></section></div>'+
        '<div class="cooling-panel" hidden><div class="cooling-grid">'+(c.cooling||[]).map((a,i)=>'<section class="cooling-card"><h2 data-ac-title="'+i+'">'+esc(a.name)+'</h2><div class="ac-state" data-ac-state="'+i+'">—</div><div class="target"><button data-action="ac-minus" data-ac="'+i+'" aria-label="'+esc(a.name)+' lower temperature">−</button><button class="target-value" data-action="ac-more" data-ac="'+i+'" data-ac-target="'+i+'">—</button><button data-action="ac-plus" data-ac="'+i+'" aria-label="'+esc(a.name)+' raise temperature">+</button></div><div class="ac-buttons">'+[['off','Off'],['cool','Cool'],['fan_only','Fan'],['dry','Dry']].map(([mode,label])=>'<button data-action="ac-mode" data-ac="'+i+'" data-mode="'+mode+'">'+label+'</button>').join('')+'</div></section>').join('')+'</div></div>'+
        '<div data-catalog-status role="status"></div><div class="notice" role="status" aria-live="polite"></div><footer class="footer"><button class="info" data-global-more="power" data-footer>—</button><a href="/comfort-sense">'+icon('tune-variant')+'Settings</a></footer></div></ha-card>';
      this.shadowRoot.addEventListener('click',this._clickHandler ||= event=>this._click(event));
      this.shadowRoot.addEventListener('change',this._changeHandler ||= event=>this._change(event));
      for(const target of this._all('[data-target]'))target.setAttribute('aria-live','polite');
      if(c.single){
        const wrap=this._query('.wrap'),navigation=this._query('.navigation');
        wrap.insertBefore(navigation,this._query('[data-catalog-status]'));
        this._text('[data-tab="overview"]','Controls');
        const settings=this._query('.footer a');settings.className='card-settings';settings.setAttribute('aria-label','Comfort Sense settings');navigation.append(settings);
        for(const title of this._all('.zone-title')){
          const logo=document.createElement('img');logo.src='/comfort_sense_static/icon.png';logo.alt='Comfort Sense';
          title.querySelector('ha-icon')?.replaceWith(logo);
        }
      }
      c.zones.forEach((z,i)=>{
        const history=this._query('[data-history-zone="'+i+'"]'),legend=document.createElement('div');
        legend.className='room-legend';legend.dataset.roomLegend=String(i);
        legend.innerHTML=this._roomLegend(z);
        history.querySelector('h2').after(legend);
        if(c.variant==='wall'){
          const target=document.createElement('div');target.className='chart-block';
          target.innerHTML=this._temperatureHeading(z,'Room & target')+'<div class="graph" data-chart="'+i+'-target-history"></div>';
          legend.after(target);
        }
      });
      if(!c.cooling?.length){this._query('[data-tab="cooling"]').hidden=true;if(this._tab==='cooling')this._tab='overview';}
      this._showPage();
    }
    _reactionMinutes(index=0) { const a=this._state(this._config?.zones?.[index]?.entity)?.attributes||{}; return number(a.occupancy_window_minutes)||{fast:10,medium:30,slow:60}[a.reaction_time]||30; }
    _viewKey() { return 'comfort-sense-dashboard:'+this._config.variant+':'+this._config.zones.map(z=>z.entity).join(','); }
    _restoreView() {
      try {
        const saved=JSON.parse(sessionStorage.getItem(this._viewKey())||'null');
        if(saved&&['overview','history','cooling'].includes(saved.tab))this._tab=saved.tab;
        if(saved&&Number.isInteger(saved.zone)&&saved.zone>=0&&saved.zone<this._config.zones.length)this._zone=saved.zone;
        if(saved&&[6,12,24].includes(saved.hours))this._hours=saved.hours;
      } catch {}
    }
    _rememberView() {
      try {sessionStorage.setItem(this._viewKey(),JSON.stringify({tab:this._tab,zone:this._zone,hours:this._hours}));}catch {}
    }
    _showPage() {
      if(this._config.variant==='summary')this._tab='overview';
      for(const id of ['overview','history','cooling']) { const el=this._query('.'+id+'-panel');if(el)el.hidden=id!==this._tab; }
      this._all('[data-tab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab===this._tab)));
      this._all('[data-range]').forEach(b=>b.setAttribute('aria-selected',String(Number(b.dataset.range)===this._hours)));
      this._all('[data-zone-tab]').forEach(b=>b.setAttribute('aria-selected',String(Number(b.dataset.zoneTab)===this._zone)));
      const wall=this._config.variant==='wall'||this._config.zone_tabs;
      this._all('[data-zone]').forEach(el=>el.hidden=wall&&Number(el.dataset.zone)!==this._zone);
      this._all('[data-history-zone]').forEach(el=>el.hidden=wall&&Number(el.dataset.historyZone)!==this._zone);
      const ztabs=this._query('.zone-tabs'); if(ztabs)ztabs.hidden=this._tab==='cooling';
      const range=this._query('.range');if(range)range.hidden=this._tab==='cooling'||this._config.variant==='wall'&&this._tab==='overview';
      this._rememberView();
      this._drawAll();
      if(this._tab==='history')this._fetchRuntime();
    }
    _relevant() {
      const c=this._config;
      return [c.outdoor,c.furnace,c.runtime,c.power,...c.zones.flatMap(z=>[z.entity,z.source,z.relay,z.outdoor,z.active_room,z.demand,z.tuning,z.minimum_occupancy,...this._rooms(z).flatMap(r=>[r.temperature,r.occupancy,r.presence])]),...(c.cooling||[]).map(a=>a.entity)].filter(Boolean);
    }
    _learning(zone,state) {
      const unavailable=!state||['unknown','unavailable'].includes(state.state);
      const a=state?.attributes||{},t=this._state(zone.tuning),d=t?.attributes||{},solar=a.solar_gain||{};
      const active=Object.values(d.controllers||{}).filter(r=>r.selected);
      const pid=tuningLabels[t?.state]||'Unavailable';
      const pidDetail=active.map(r=>r.name+': '+(r.fit_explanation||r.next_step||r.last_fit_result||'Collecting observations')).join('\n');
      const out=a.outdoor_compensation||{};
      const outdoor=out.status==='Learned'?'Validated':out.status==='Partly learned'?'Partial':/Manual/.test(out.status)?'Manual':/unavailable/i.test(out.status)?'Unavailable':/No outdoor/.test(out.status)?'No sensor':'Learning';
      const legacyActive=Object.entries(a.rooms||{}).filter(([id,r])=>id==='_average'?r.active:r.weight>0);
      const legacyValidated=legacyActive.length&&legacyActive.every(([,r])=>r.model?.solar_rate>0);
      const solarConfidence=!solar.enabled?'Off':solar.training_confidence||(legacyValidated?'Validated':'Learning');
      const raw=number(solar.gain_c_per_hour);
      // An Average has its own model. Never average individual room gains as a substitute.
      const gain=raw===null?(!solar.enabled||!legacyValidated?0:null):raw;
      const rate=gain===null?'Pending update':'+'+(gain*(this._unit(zone)==='°F'?1.8:1)).toFixed(1)+this._unit(zone)+'/h';
      return {
        pid:{value:pid,detail:d.learning_paused_reason||pidDetail||'Collecting and validating observations. Confidence is a training stage, not an accuracy percentage.'},
        outdoor:{value:outdoor,detail:(out.status||'Waiting for outdoor learning')+' · '+(out.applied_duty_percent??0)+'% feedforward demand'},
        solar:{value:solarConfidence,detail:(solar.rooms||[]).map(r=>r.name+': '+r.status).join('\n')||solar.status||'Solar gain is disabled'},
        'solar-gain':{value:solar.enabled?rate:'Off',detail:'Estimated sunlight warming rate for the active controller; not watts. '+(solar.status||'')},
        unavailable
      };
    }
    _updateLearning(zone,index,state) {
      const data=this._learning(zone,state);
      for(const id of ['pid','outdoor','solar','solar-gain']){
        const node=this._query('[data-learning="'+index+'-'+id+'"]');if(!node)continue;
        node.querySelector('strong').textContent=data.unavailable?'Unavailable':data[id].value;
        node.title=data.unavailable?'Waiting for the thermostat':data[id].detail;
        node.dataset.confidence=data.unavailable?'Unavailable':data[id].value;
      }
    }
    _update(force=false) {
      if(!this._hass||!this._config||!this.shadowRoot.firstChild||!this._config.zones.length)return;
      const refs=this._relevant().map(id=>this._state(id));
      if(!force&&refs.length===this._lastRefs.length&&refs.every((v,i)=>v===this._lastRefs[i]))return;
      this._lastRefs=refs;
      const unit=this._unit(this._config.zones[0]);
      const climateAttributes=this._state(this._config.zones[0].entity)?.attributes||{};
      const outside=Object.hasOwn(climateAttributes,'outdoor_temperature')?this._convertTemperature(number(climateAttributes.outdoor_temperature),climateAttributes.outdoor_temperature_unit||'°C',unit):this._value(this._config.outdoor);
      this._text('[data-outdoor]',this._fmt(outside,false)+unit);
      const furnaceState=this._state(this._config.furnace)?.state;
      const running=furnaceState==='on';
      this._text('[data-furnace]',running?'Running':furnaceState==='off'?'Idle':'Offline'); this._query('[data-furnace-chip]')?.classList.toggle('running',running);
      this._text('[data-runtime]',this._duration(this._value(this._config.runtime)));
      this._text('[data-footer]','Today '+this._duration(this._value(this._config.runtime))+' · Furnace '+this._fmt(this._value(this._config.power),false)+' W');
      for(const name of ['outdoor','furnace','runtime','power']){
        const node=this._query('[data-global-more="'+name+'"]');if(!node)continue;
        const entity=this._config[name]||(name==='outdoor'?this._config.zones[0]?.outdoor:null);
        node.hidden=!entity;node.dataset.entity=entity||'';
      }
      this._config.zones.forEach((z,i)=>{
        const state=this._state(z.entity),a=state?.attributes||{},valid=state&&!['unavailable','unknown'].includes(state.state);
        this._updateLearning(z,i,state);
        for(const [selector,entity] of [['.zone-title',z.entity],['.reading',z.entity],['.following',z.active_room||z.entity],['.status',z.relay||z.entity],['.demand-label',z.demand||z.entity]]){
          const node=this._query('[data-zone="'+i+'"] '+selector);if(node)node.dataset.entity=entity;
        }
        const tuning=this._query('[data-tuning="'+i+'"]'),learned=this._state(z.tuning);
        if(tuning){tuning.hidden=!learned;tuning.dataset.entity=z.tuning||z.entity;tuning.textContent='PID tuning · '+(learned?.state||'Unavailable');}
        const preview=this._morningPreview(state),previewNode=this._query('[data-alarm-preview="'+i+'"]');
        if(previewNode){previewNode.hidden=!preview;previewNode.dataset.entity=z.ready_by||z.entity;previewNode.classList.toggle('active',preview?.status==='active');previewNode.classList.toggle('paused',['off','shadow','manual_hold','away','boost','overridden','unavailable'].includes(preview?.status));}
        this._text('[data-alarm-preview-title="'+i+'"]',preview?.title||'');
        this._text('[data-alarm-preview-detail="'+i+'"]',preview?.detail||'');
        const minimum=number(a.minimum_occupancy_minutes)??this._value(z.minimum_occupancy),occupancySetting=this._query('[data-occupancy-setting="'+i+'"]');
        if(occupancySetting){occupancySetting.hidden=minimum===null;occupancySetting.dataset.entity=z.minimum_occupancy||z.entity;occupancySetting.textContent='Auto minimum · '+minimum+' min in '+this._reactionMinutes(i)+' min';}
        this._text('[data-reaction="'+i+'"]','Last '+this._reactionMinutes(i)+' min · %'+(minimum===null?'':' · '+minimum+' min minimum'));
        const pending=this._pendingSetpoint(z);
        const measured=valid?number(a.current_temperature):null,target=pending?.target??(valid?number(a.temperature):null),u=this._unit(z);
        const reading=this._query('[data-reading="'+i+'"]');
        const parts=this._fmt(measured).split('.');
        const markup=esc(parts[0])+(parts[1]?'<span class="decimal">.'+esc(parts[1])+'</span>':'')+'<span class="unit">'+esc(u)+'</span>';
        if(reading.innerHTML!==markup)reading.innerHTML=markup;
        this._text('[data-target="'+i+'"]',target===null?'—':String(Number(target.toFixed(1)))+'°');
        this._text('[data-following="'+i+'"]',valid?(a.active_room||'No room reading'):'Unavailable');
        const status=this._query('[data-status="'+i+'"]'),heating=a.observed_relay_on===true;
        status.textContent=!valid?'Offline':state.state==='off'?'Off':measured===null?'Sensor offline':a.shadow_mode?'Shadow':a.observed_relay_on==null?'Relay offline':heating?'Heating':'Idle';
        status.classList.toggle('heating',heating); status.classList.toggle('offline',!valid||measured===null);
        const power=this._query('[data-action="power"][data-index="'+i+'"]');
        power.classList.toggle('on',valid&&state.state==='heat'); power.disabled=!valid;
        power.setAttribute('aria-label','Turn '+z.name.toLowerCase()+' heating '+(state?.state==='heat'?'off':'on'));
        const autoAway=valid&&a.target_origin==='Away · home presence';
        const shownPreset=autoAway?'away':a.preset_mode;
        const vacation=this._query('[data-index="'+i+'"][data-preset="vacation"]');
        if(vacation){
          vacation.hidden=!a.preset_modes?.includes('vacation');
          vacation.parentElement.classList.toggle('has-vacation',!vacation.hidden);
        }
        this._all('[data-action="preset"][data-index="'+i+'"]').forEach(b=>{b.classList.toggle('active',b.dataset.preset===shownPreset);b.setAttribute('aria-pressed',String(b.dataset.preset===shownPreset));b.disabled=!valid;});
        const until=a.manual_hold_until;
        const hold=until? 'Hold · '+this._time(typeof until==='number'?until*1000:until):autoAway?'Auto Away':names[shownPreset] || '';
        const alarm=pending?null:this._alarmContext(state);
        this._text('[data-hold="'+i+'"]',pending?'':alarm?.detail||hold);
        this._text('[data-target-label="'+i+'"]',pending?'Setting…':alarm?.label||'Set to');
        this._query('[data-target-box="'+i+'"]')?.classList.toggle('alarm-active',!!alarm);
        const alarmIcon=this._query('[data-alarm-icon="'+i+'"]');if(alarmIcon)alarmIcon.hidden=!alarm;
        this._all('[data-action="minus"][data-index="'+i+'"],[data-action="plus"][data-index="'+i+'"]').forEach(b=>b.disabled=!valid||target===null);
        const select=this._query('[data-source="'+i+'"]'),source=this._state(z.source),options=source?.attributes.options||[];
        if(this.shadowRoot.activeElement!==select) {
          const signature=JSON.stringify(options);
          if(select.dataset.options!==signature){select.innerHTML=options.map(o=>'<option value="'+esc(o)+'">'+esc(o)+'</option>').join('');select.dataset.options=signature;}
          select.value=source?.state||'';
        }
        select.disabled=!options.length;
        const duty=valid?number(a.requested_duty_percent):null;
        this._text('[data-demand="'+i+'"]',duty===null?'—':Math.round(duty)+'%');
        this._query('[data-duty="'+i+'"]').style.width=Math.max(0,Math.min(100,duty||0))+'%';
        this._rooms(z).forEach((r,j)=>{
          const data=this._roomReading(z,r),key=i+'-'+j,t=data.temperature,score=data.occupancy,node=this._query('[data-room="'+key+'"]');
          const room=a.rooms?.[r.id];
          node.classList.toggle('selected',(room?.weight||0)>0);
          node.classList.toggle('below-minimum',room?.occupancy_eligible===false&&score>0);
          node.querySelector('.room-score').title=room?.occupancy_eligible===false?'Below the minimum occupied time for Auto':'Occupied share of the recent history window';
          this._query('[data-presence="'+key+'"]').classList.toggle('occupied',data.occupied);
          const temp=this._query('[data-room-temp="'+key+'"]');
          temp.textContent=t===null?'Offline':this._fmt(t)+'°';temp.classList.toggle('offline',t===null);
          this._text('[data-room-score="'+key+'"]',score===null?'—':Math.round(score)+'%');
          this._query('[data-room-bar="'+key+'"]').style.width=Math.max(0,Math.min(100,score||0))+'%';
        });
      });
      (this._config.cooling||[]).forEach((a,i)=>{
        const s=this._state(a.entity),ok=s&&!['unknown','unavailable'].includes(s.state);
        this._text('[data-ac-title="'+i+'"]',s?.attributes.friendly_name||a.name||a.entity);
        this._text('[data-ac-state="'+i+'"]',ok?((names[s.state]||s.state.replaceAll('_',' '))+' · '+this._fmt(number(s.attributes.current_temperature))+'°'):'Offline');
        this._text('[data-ac-target="'+i+'"]',ok&&number(s.attributes.temperature)!==null?String(Number(s.attributes.temperature))+'°':'—');
        this._all('[data-ac="'+i+'"]').forEach(b=>{b.disabled=!ok;b.classList.toggle('active',b.dataset.mode===s?.state);});
        const target=this._query('[data-ac-target="'+i+'"]');
        target.setAttribute('aria-label',a.name+' thermostat');
        target.parentElement.hidden=!ok||number(s.attributes.temperature)===null;
        this._all('[data-action="ac-mode"][data-ac="'+i+'"]').forEach(b=>{b.hidden=ok&&!s.attributes.hvac_modes?.includes(b.dataset.mode);});
      });
    }
    _clearSetpoint(id) {
      const pending=this._setpoints.get(id);
      if(!pending)return;
      clearTimeout(pending.timer);
      this._setpoints.delete(id);
    }
    _pendingSetpoint(zone) {
      const id=zone.entity,pending=this._setpoints.get(id);
      if(!pending)return;
      const state=this._state(id),actual=number(state?.attributes.temperature);
      // Old snapshots and intermediate replies can arrive between taps. A different
      // target, mode or unit from elsewhere supersedes any unsent adjustment.
      if(state?.state!==pending.mode||this._unit(zone)!==pending.unit||!pending.expected.has(actual)
          ||(actual===pending.target&&actual===pending.sent&&state!==pending.snapshot)){
        this._clearSetpoint(id);
        return;
      }
      return pending;
    }
    async _stepSetpoint(zone,direction) {
      const id=zone.entity,state=this._state(id),reported=number(state?.attributes.temperature);
      if(reported===null||['unknown','unavailable'].includes(state.state))return;
      const unit=this._unit(zone),a=state.attributes;
      const pending=this._pendingSetpoint(zone)||{
        target:reported,unit,mode:state.state,expected:new Set([reported])
      };
      const next=pending.target+direction*(unit==='°F'?1:.5);
      const target=Math.round(Math.min(number(a.max_temp)??Infinity,Math.max(number(a.min_temp)??-Infinity,next))*10)/10;
      if(target===pending.target)return;
      pending.target=target;
      this._setpoints.set(id,pending);
      this._text('.notice','');
      this._update(true);
      // Send the first tap immediately. While HA is processing it, keep only
      // the latest desired temperature for this thermostat.
      if(pending.busy)return;
      pending.busy=true;
      const fail=message=>{
        if(this._setpoints.get(id)!==pending)return;
        this._clearSetpoint(id);
        this._text('.notice',message);
        this._update(true);
      };
      try{
        do{
          pending.sent=pending.target;
          pending.snapshot=this._state(id);
          pending.expected.add(pending.sent);
          clearTimeout(pending.timer);
          pending.timer=setTimeout(()=>fail('Temperature unconfirmed. Check the current setting.'),10000);
          await this._hass.callService('climate','set_temperature',{entity_id:id,temperature:pending.sent});
        }while(this._pendingSetpoint(zone)===pending&&pending.sent!==pending.target);
      }catch(error){
        fail('Couldn’t set temperature. Try again.');
        console.error('Comfort Sense temperature update failed',error);
      }finally{
        pending.busy=false;
        this._update(true);
      }
    }
    async _service(domain,action,data,node) {
      if(!this._hass)return;
      if(domain==='climate'&&this._setpoints.has(data.entity_id)){
        this._clearSetpoint(data.entity_id);
        this._update(true);
      }
      const previous=node?.disabled;if(node)node.disabled=true;
      this._text('.notice','');
      try { await this._hass.callService(domain,action,data); }
      catch(error) { this._text('.notice','Couldn’t update. Try again.');console.error('Comfort Sense dashboard action failed',error); }
      finally { if(node)node.disabled=previous;this._update(true); }
    }
    _more(entityId) { this.dispatchEvent(new CustomEvent('hass-more-info',{bubbles:true,composed:true,detail:{entityId}})); }
    _openFull(index=0) {
      const {entity,entities,zones,variant,layout,card_mod,expand_on_tap,...shared}=this._options;
      this.dispatchEvent(new CustomEvent('show-dialog',{bubbles:true,composed:true,detail:{
        dialogTag:'comfort-sense-card-dialog',dialogImport:()=>Promise.resolve(),
        dialogParams:{config:{...shared,layout:'full',zone_tabs:true,initial_entity:this._config.zones[index]?.entity},hass:this._hass}
      }}));
    }
    async _click(event) {
      if(this._config.expand_on_tap){
        const action=event.target.closest('[data-action]');
        const zone=event.target.closest('[data-zone]');
        if(zone&&(!event.target.closest('button,select,a')||event.target.closest('.reading,.zone-title,.following')||action?.dataset.action==='expand')){
          this._openFull(Number(zone.dataset.zone));return;
        }
      }
      const learning=event.target.closest('[data-learning]')?.dataset.learning;
      if (learning) {
        const [, index, kind] = /^(\d+)-(.+)$/.exec(learning);
        const zone = this._config.zones[Number(index)];
        this.dispatchEvent(new CustomEvent('show-dialog', {bubbles:true, composed:true, detail:{
          dialogTag:'comfort-sense-learning-dialog', dialogImport:()=>Promise.resolve(),
          dialogParams:{zone, kind, hass:this._hass}
        }}));
        return;
      }
      const info=event.target.closest('[data-entity]');if(info?.dataset.entity){this._more(info.dataset.entity);return;}
      const b=event.target.closest('button');if(!b||b.disabled)return;
      if(b.dataset.runtimeDay!==undefined){this._selectRuntimeDay(Number(b.dataset.runtimeDay));if(this._config.runtime)this._more(this._config.runtime);return;}
      if(b.dataset.tab){this._tab=b.dataset.tab;this._showPage();return;}
      if(b.dataset.zoneTab!==undefined){this._zone=Number(b.dataset.zoneTab);this._showPage();return;}
      if(b.dataset.range){this._hours=Number(b.dataset.range);this._showPage();this._fetchHistory();return;}
      const action=b.dataset.action;if(!action)return;
      const z=this._config.zones[Number(b.dataset.index)];
      if(action==='more'){this._more(z.entity);return;}
      if(action==='power'){await this._service('climate','set_hvac_mode',{entity_id:z.entity,hvac_mode:this._state(z.entity).state==='heat'?'off':'heat'},b);return;}
      if(action==='preset'){await this._service('climate','set_preset_mode',{entity_id:z.entity,preset_mode:b.dataset.preset},b);return;}
      if(action==='plus'||action==='minus'){
        return this._stepSetpoint(z,action==='plus'?1:-1);
      }
      if(action.startsWith('ac-')){
        const ac=this._config.cooling[Number(b.dataset.ac)],s=this._state(ac.entity);
        if(action==='ac-more'){this._more(ac.entity);return;}
        if(action==='ac-mode'){await this._service('climate','set_hvac_mode',{entity_id:ac.entity,hvac_mode:b.dataset.mode},b);return;}
        const current=number(s?.attributes.temperature);if(current===null)return;
        const step=(s.attributes.temperature_unit||'°F')==='°F'?1:.5;
        const temperature=Math.round(Math.min(number(s.attributes.max_temp)??35,Math.max(number(s.attributes.min_temp)??5,current+(action==='ac-plus'?step:-step)))*10)/10;
        await this._service('climate','set_temperature',{entity_id:ac.entity,temperature},b);
      }
    }
    async _change(event) {
      const select=event.target.closest('[data-source]');if(!select)return;
      const zone=this._config.zones[Number(select.dataset.source)];
      await this._service('select','select_option',{entity_id:zone.source,option:select.value},select);
    }
    _historyIds() {
      return [...new Set([this._config.furnace,...this._config.zones.flatMap(z=>[z.entity,z.relay,...this._rooms(z).flatMap(r=>[r.temperature,r.occupancy])])].filter(Boolean))];
    }
    _mergeHistory(previous,rows,start) {
      const ordered=[...new Map(previous.concat(rows).map(r=>[r.time,r])).values()].sort((a,b)=>a.time-b.time);
      const first=ordered.findIndex(r=>r.time>=start);
      // Carry the last known state into the visible window, even after long idle periods.
      return first<0?ordered.slice(-1):ordered.slice(Math.max(0,first-1));
    }
    async _fetchHistory() {
      if(!this._hass||!this._config||this._config.variant==='summary'||!this._config.zones.length)return;
      if(this._historyBusy){this._historyQueued=true;return;}
      this._historyBusy=true;
      const hours=this._hours,end=Date.now()/1000,reset=this._historyRange!==hours;
      const start=reset||!this._historyLast?end-hours*3600:this._historyLast-3;
      try {
        const result=await this._hass.callWS({type:'history/history_during_period',start_time:new Date(start*1000).toISOString(),end_time:new Date(end*1000).toISOString(),entity_ids:this._historyIds(),minimal_response:false,no_attributes:false,significant_changes_only:true});
        if(reset)this._history={};
        for(const [id,rows] of Object.entries(result)){
          const previous=this._history[id]||[];
          const thin=rows.map(r=>this._thinHistoryRow(r));
          this._history[id]=this._mergeHistory(previous,thin,end-hours*3600);
        }
        this._historyLast=end;this._historyRange=hours;this._drawAll();
      } catch(error) {
        this._all('.graph').forEach(g=>{if(!g.firstChild)g.innerHTML='<div class="empty">History unavailable</div>';});
        console.warn('Comfort Sense history unavailable',error);
      } finally {this._historyBusy=false;if(this._historyQueued||this._hours!==hours){this._historyQueued=false;this._fetchHistory();}}
    }
    _series(id,attribute) {
      const rows=this._history[id]||[];
      return rows.map(r=>[r.time,attribute?number(r[attribute]):number(r.state)]);
    }
    _thinHistoryRow(row) {
      const a=row.a||row.attributes||{};
      const time=row.lu??Date.parse(row.last_updated||row.last_changed)/1000,state=row.s??row.state;
      const available=state!=='unknown'&&state!=='unavailable';
      // Only room schedules selected by the controller drove the recorded target.
      // Top-level plans can include pending or displaced alarms and schedules.
      let preheat=null;
      if(state==='heat'&&!['manual','away','boost','vacation'].includes(a.preset_mode)){
        const plan=Object.values(a.rooms||{}).map(r=>r?.schedule)
          .filter(p=>p?.active===true&&p.phase==='preheat'&&number(p.start??p.deadline)>time)
          .sort((p,q)=>(p.start??p.deadline)-(q.start??q.deadline))[0];
        if(plan)preheat={alarm:plan.binding_id==='morning_alarm',deadline:number(plan.start??plan.deadline)};
        else if(a.control_reason==='Schedule preheat'&&!a.rooms)preheat={alarm:null,deadline:null};
      }
      return {time,state,preset:a.preset_mode,preheat,
        temperature:available?number(a.current_temperature):null,target:available?number(a.temperature):null,room_unit:a.controller_temperature_unit||'°C',
        rooms:a.rooms?Object.fromEntries(Object.entries(a.rooms).filter(([id,data])=>!id.startsWith('_')&&data&&typeof data==='object')
          .map(([id,data])=>[id,{temperature:number(data.temperature),occupancy:number(data.occupancy)}])):null};
    }
    _temperatureSeries(zone) {
      const rows=this._history[zone.entity]||[],unit=this._unit(zone);
      const target=[],warmup=[];
      let prior=null,previous=null;
      for(const row of rows){
        const {time,preheat,preset}=row;
        // Do not extend an early start beyond its deadline if the next sample is late.
        const deadline=previous?.preheat?.deadline;
        if(deadline&&deadline<time){warmup.push([deadline,null]);prior=null;}
        if(!preheat)prior=row.state==='heat'?row.target:null;
        else if(!preset||previous?.preset!==preset||row.target===null)prior=null;
        target.push([time,preheat?prior:row.target,!!preheat]);
        warmup.push([time,preheat?row.target:null,preheat]);
        previous=row;
      }
      const until=previous?.preheat?.deadline;
      if(until&&until<=Date.now()/1000){warmup.push([until,null]);target.push([until,null]);}
      const base={entityId:zone.entity,unit,step:true};
      const series=[
        {...base,points:this._series(zone.entity,'temperature'),name:'Room',color:'#6ff5df'},
        {...base,points:target,name:'Target',color:'#ffd08a',dash:true,target:true}];
      if(warmup.some(p=>p[1]!==null))series.push({...base,entityId:zone.ready_by||zone.entity,
        name:'Preheat',points:warmup,color:preheatColor,preheat:true});
      return series;
    }
    _roomSeries(zone,room,metric) {
      if(!room.dynamic)return this._series(room[metric]);
      return (this._history[zone.entity]||[]).map(row=>{
        const value=['unknown','unavailable'].includes(row.state)?null:number(row.rooms?.[room.id]?.[metric]);
        return [row.time,value===null?null:metric==='occupancy'?value*100:this._convertTemperature(value,row.room_unit||'°C',this._unit(zone))];
      });
    }
    _graphSample(points,time) {
      let low=0,high=points.length;
      while(low<high){const middle=(low+high)>>>1;if(points[middle][0]<=time)low=middle+1;else high=middle;}
      return low?points[low-1]:null;
    }
    _graphNearest(times,time) {
      if(!times.length)return null;
      let low=0,high=times.length;
      while(low<high){const middle=(low+high)>>>1;if(times[middle]<time)low=middle+1;else high=middle;}
      if(!low)return times[0];if(low===times.length)return times[times.length-1];
      return time-times[low-1]<=times[low]-time?times[low-1]:times[low];
    }
    _graphDetails(model,time) {
      return model.series.flatMap(s=>{
        const sample=this._graphSample(s.points,time),value=sample?.[1]??null;
        const prior=s.target&&sample?.[2];
        if((s.preheat||prior)&&value===null)return [];
        let name=prior?'Prior target':s.name;
        if(s.preheat){
          const plan=sample[2];
          if(plan.deadline)name=(plan.alarm?'Alarm':'Schedule')+' preheat by '+this._time(plan.deadline*1000);
        }
        return {name,color:s.color,value,preheat:s.preheat,entityId:s.entityId,recordedAt:sample?.[0]??null,
          text:value===null?'—':String(Number(value.toFixed(s.unit==='%'?1:2)))+s.unit};
      });
    }
    _graphStamp(time) {
      return new Intl.DateTimeFormat(this._hass?.locale?.language||'en-US',{
        month:'short',day:'numeric',hour:'numeric',minute:'2-digit',second:'2-digit',
        timeZone:this._hass?.config?.time_zone}).format(new Date(time*1000));
    }
    _clearGraph(node) {
      const state=this._graphSelections.get(node);if(!state)return;
      state.time=null;state.pinned=false;state.dragging=false;
      this._paintGraphSelection(node);
    }
    _selectGraph(node,time,pinned=false) {
      const model=this._graphModels.get(node),state=this._graphSelections.get(node);
      if(!model||!state)return;
      state.time=this._graphNearest(model.times,Math.max(model.start,Math.min(model.end,time)));
      state.pinned=pinned;
      this._paintGraphSelection(node);
    }
    _paintGraphSelection(node) {
      const model=this._graphModels.get(node),state=this._graphSelections.get(node);
      if(!model||!state)return;
      const cursor=node.querySelector('[data-chart-cursor]'),tip=node.querySelector('.graph-tooltip');
      if(!cursor||!tip)return;
      if(state.time===null){cursor.style.display='none';tip.hidden=true;return;}
      const x=model.x(state.time),rows=this._graphDetails(model,state.time);
      cursor.style.display='';cursor.innerHTML='<line class="chart-cursor" x1="'+x+'" x2="'+x+'" y1="'+model.top+'" y2="'+(model.top+model.h)+'"/>'+
        rows.filter(r=>r.value!==null).map(r=>'<circle class="chart-marker" cx="'+x+'" cy="'+model.y(r.value)+'" r="4" stroke="'+r.color+'"/>').join('');
      const heat=model.activity?this._graphSample(model.activity.points,state.time):null;
      const heatText=heat?.[1]===1?'On':heat?.[1]===0?'Off':'Unknown';
      tip.innerHTML='<div class="graph-tooltip-head"><time>'+esc(this._graphStamp(state.time))+'</time><button data-chart-clear aria-label="Clear graph selection" title="Clear selection">×</button></div>'+
        rows.map(r=>'<button class="graph-tooltip-row info'+(r.preheat?' preheat-row':'')+'" data-entity="'+esc(r.entityId||'')+'"><span><i style="background:'+r.color+'"></i>'+esc(r.name)+'</span><b>'+esc(r.text)+'</b></button>').join('')+
        (model.activity?'<button class="graph-tooltip-row info heat-row '+(heatText==='On'?'on':'')+'" data-entity="'+esc(model.activity.entityId)+'"><span><i></i>'+esc(model.activity.name)+'</span><b>'+heatText+'</b></button>':'');
      tip.hidden=false;tip.classList.toggle('pinned',state.pinned);
      tip.classList.toggle('preheating',rows.some(r=>r.preheat));
      const tipWidth=tip.offsetWidth||190;
      tip.style.left=Math.max(4,Math.min(model.width-tipWidth-4,x+12+tipWidth>model.width?x-tipWidth-12:x+12))+'px';
      node.setAttribute('aria-valuenow',String(state.time));
      node.setAttribute('aria-valuetext',this._graphStamp(state.time)+', '+rows.map(r=>r.name+' '+r.text).join(', ')+(model.activity?', '+model.activity.name+' '+heatText:''));
    }
    _bindGraph(node) {
      if(this._graphBound.has(node))return;
      this._graphBound.add(node);
      const pointerTime=event=>{
        const model=this._graphModels.get(node),box=node.getBoundingClientRect();
        return model.start+(event.clientX-box.left-model.left)/model.w*(model.end-model.start);
      };
      node.addEventListener('pointermove',event=>{
        const state=this._graphSelections.get(node);
        if(!state||!this._graphModels.has(node)||event.target.closest('.graph-tooltip'))return;
        if(state.dragging||!state.pinned&&event.pointerType!=='touch')this._selectGraph(node,pointerTime(event),state.pinned);
      });
      node.addEventListener('pointerdown',event=>{
        const state=this._graphSelections.get(node);
        if(!state||!this._graphModels.has(node)||event.target.closest('.graph-tooltip')||event.button!==0)return;
        this._selectGraph(node,pointerTime(event),true);state.dragging=true;
        node.focus({preventScroll:true});node.setPointerCapture?.(event.pointerId);
      });
      const finish=()=>{const state=this._graphSelections.get(node);if(state)state.dragging=false;};
      node.addEventListener('pointerup',finish);node.addEventListener('pointercancel',finish);
      node.addEventListener('pointerleave',()=>{
        const state=this._graphSelections.get(node);if(state&&!state.pinned)this._clearGraph(node);
      });
      node.addEventListener('click',event=>{
        if(!event.target.closest('[data-chart-clear]'))return;
        event.stopPropagation();this._clearGraph(node);
        const state=this._graphSelections.get(node);if(state)state.suppressFocus=true;
        node.focus({preventScroll:true});if(state)state.suppressFocus=false;
      });
      node.addEventListener('focus',()=>{
        const state=this._graphSelections.get(node),model=this._graphModels.get(node);
        if(state&&model&&state.time===null&&!state.suppressFocus)this._selectGraph(node,model.end,false);
      });
      node.addEventListener('blur',()=>{const state=this._graphSelections.get(node);if(state&&!state.pinned)this._clearGraph(node);});
      node.addEventListener('keydown',event=>{
        const model=this._graphModels.get(node),state=this._graphSelections.get(node);if(!model||!state)return;
        if(event.key==='Escape'){event.preventDefault();event.stopPropagation();this._clearGraph(node);return;}
        if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
        event.preventDefault();event.stopPropagation();
        let index=model.times.indexOf(this._graphNearest(model.times,state.time??model.end));
        if(event.key==='Home')index=0;else if(event.key==='End')index=model.times.length-1;else index+=event.key==='ArrowLeft'?-1:1;
        this._selectGraph(node,model.times[Math.max(0,Math.min(model.times.length-1,index))],true);
      });
    }
    _chart(node,series,occupancy=false,relay,furnace) {
      if(!node||node.closest('[hidden]'))return;
      const width=Math.max(40,node.clientWidth||400),height=node.clientHeight||132;
      const left=30,right=7,top=10,bottom=21,w=width-left-right,h=height-top-bottom,end=Date.now()/1000,start=end-this._hours*3600;
      const key=node.previousElementSibling?.querySelector('[data-preheat-key]');
      if(key)key.hidden=!series.some(s=>s.preheat&&s.points.some(([t,v],i,points)=>v!==null&&t<end&&(points[i+1]?.[0]??end)>start));
      const values=series.flatMap(s=>s.points.filter(p=>p[1]!==null).map(p=>p[1]));
      if(!values.length){this._graphModels.delete(node);node.innerHTML='<div class="empty">No history yet</div>';node.tabIndex=-1;node.removeAttribute('role');return;}
      let min=occupancy?0:Math.floor((Math.min(...values)-.5)*2)/2,max=occupancy?100:Math.ceil((Math.max(...values)+.5)*2)/2;
      if(max-min<3){const middle=(max+min)/2;min=middle-1.5;max=middle+1.5;}
      const x=t=>left+Math.max(0,Math.min(1,(t-start)/(end-start)))*w,y=v=>top+h-(v-min)/(max-min)*h;
      let svg='<svg viewBox="0 0 '+width+' '+height+'" role="img" aria-label="'+(occupancy?'Occupancy':'Temperature')+' over '+this._hours+' hours">';
      const activityId=furnace||relay,activityRows=activityId?(this._history[activityId]||[]):[];
      if(activityId){
        activityRows.forEach((r,i)=>{if(r.state==='on'){
          const a=x(r.time),b=x(activityRows[i+1]?.time??end);
          if(b>a)svg+='<g class="furnace-run"><title>'+esc((furnace?'Furnace on':'Heat call')+' · '+this._graphStamp(Math.max(start,r.time))+' – '+this._graphStamp(Math.min(end,activityRows[i+1]?.time??end)))+'</title><rect x="'+a+'" y="'+top+'" width="'+(b-a)+'" height="'+h+'" fill="#ff9b52" opacity=".17"/><rect x="'+a+'" y="'+(top+1)+'" width="'+(b-a)+'" height="2" fill="#ff9b52" opacity=".9"/></g>';
        }});
      }
      for(let i=0;i<3;i++){
        const value=min+(max-min)*i/2,py=y(value);
        svg+='<line x1="'+left+'" y1="'+py+'" x2="'+(width-right)+'" y2="'+py+'" stroke="#314044" stroke-width="1" shape-rendering="crispEdges"/><text x="'+(left-6)+'" y="'+(py+3)+'" text-anchor="end">'+(occupancy?Math.round(value):Number(value.toFixed(1)))+'</text>';
      }
      series.forEach(s=>{
        let path='',markers='',connected=false,previous=null;
        for(const [time,value] of s.points){
          if(value===null){
            if(connected&&s.step)path+='H'+Math.round(x(time));
            connected=false;previous=null;continue;
          }
          const snap=v=>Math.round(v);
          const px=snap(x(time)),py=snap(y(value));
          if(s.preheat&&!connected&&time>start&&time<=end)
            markers+='<path class="preheat-start" fill="'+s.color+'" d="M'+px+','+(py-4)+'l4,4 -4,4 -4,-4Z"/>';
          if(!connected){path+='M'+px.toFixed(2)+','+py.toFixed(2);connected=true;}
          else path+=(s.step?'H'+px.toFixed(2)+'V'+py.toFixed(2):'L'+px.toFixed(2)+','+py.toFixed(2));
          previous=value;
        }
        if(connected&&previous!==null)path+='H'+x(end).toFixed(2);
        svg+='<path class="plot-line'+(s.preheat?' preheat-line':'')+'" d="'+path+'" fill="none" stroke="'+s.color+'" stroke-width="'+(s.dash?1.5:2)+'" stroke-linejoin="round" vector-effect="non-scaling-stroke"'+(s.step&&!s.dash?' shape-rendering="crispEdges"':'')+(s.dash?' stroke-dasharray="6 4"':'')+'/>'+markers;
      });
      for(let i=0;i<3;i++){
        const stamp=start+(end-start)*i/2;
        svg+='<text x="'+x(stamp)+'" y="'+(height-3)+'" text-anchor="'+(i===0?'start':i===2?'end':'middle')+'">'+esc(this._time(stamp*1000))+'</text>';
      }
      svg+='<g data-chart-cursor style="display:none"></g></svg>';
      node.innerHTML=svg+'<div class="graph-tooltip" hidden></div>';
      const times=[...new Set([start,...[...series.flatMap(s=>s.points.map(p=>p[0])),...activityRows.map(r=>r.time)].filter(t=>t>=start&&t<=end),end])].sort((a,b)=>a-b);
      this._graphModels.set(node,{series,times,start,end,width,left,w,h,top,x,y,
        activity:activityId?{entityId:activityId,name:furnace?'Furnace':'Heat call',points:activityRows.map(r=>[r.time,r.state==='on'?1:r.state==='off'?0:null])}:null});
      if(!this._graphSelections.has(node))this._graphSelections.set(node,{time:null,pinned:false,dragging:false});
      const selection=this._graphSelections.get(node);
      if(selection.time!==null&&(selection.time<start||selection.time>end)){selection.time=null;selection.pinned=false;selection.dragging=false;}
      node.tabIndex=0;node.setAttribute('role','slider');
      const zone=this._config.zones[Number(node.dataset.chart.split('-')[0])];
      node.setAttribute('aria-label',(zone?.name||'Room')+' '+(occupancy?'occupancy':'temperature')+' history');
      node.setAttribute('aria-description','Hover to inspect. Tap or click to keep values visible. Arrow keys select readings; Escape clears.');
      node.setAttribute('aria-valuemin',String(start));node.setAttribute('aria-valuemax',String(end));node.setAttribute('aria-valuenow',String(selection.time??end));
      this._bindGraph(node);this._paintGraphSelection(node);
    }
    _drawAll() {
      if(!this._config||!this._hass)return;
      this._config.zones.forEach((z,i)=>{
        const temperatures=this._temperatureSeries(z);
        this._chart(this._query('[data-chart="'+i+'-temperature"]'),temperatures,false,z.relay,this._config.furnace);
        this._chart(this._query('[data-chart="'+i+'-target-history"]'),temperatures,false,z.relay,this._config.furnace);
        this._chart(this._query('[data-chart="'+i+'-rooms"]'),this._rooms(z).map((r,j)=>({entityId:r.temperature||z.entity,points:this._roomSeries(z,r,'temperature'),name:r.name,unit:this._unit(z),color:roomColors[j%roomColors.length],step:true})),false,z.relay,this._config.furnace);
        this._chart(this._query('[data-chart="'+i+'-occupancy"]'),this._rooms(z).map((r,j)=>({entityId:r.occupancy||z.entity,points:this._roomSeries(z,r,'occupancy'),name:r.name,unit:'%',color:roomColors[j%roomColors.length],step:false})),true);
      });
    }
    _selectRuntimeDay(index) {
      const day=this._runtime[index];if(!day)return;
      this._runtimePicked=day.key;
      const label=day.date.toLocaleDateString(this._hass?.locale?.language||'en-US',{month:'short',day:'numeric',timeZone:this._hass?.config?.time_zone});
      const title=this._query('.runtime .chart-title>span');
      if(title)title.textContent=label+' · '+this._duration(day.value??null);
      this._all('[data-runtime-day]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.runtimeDay)===index)));
    }
    async _fetchRuntime() {
      if(!this._hass||!this._config.runtime||this._runtimeBusy||Date.now()-(this._runtimeFetched||0)<900000)return;
      this._runtimeBusy=true;
      try{
        const end=Date.now(),start=end-7*86400000;
        const history=await this._hass.callWS({type:'history/history_during_period',start_time:new Date(start).toISOString(),end_time:new Date(end).toISOString(),entity_ids:[this._config.runtime],minimal_response:true,no_attributes:true,significant_changes_only:true});
        const format=new Intl.DateTimeFormat('en-CA',{timeZone:this._hass.config.time_zone,year:'numeric',month:'2-digit',day:'2-digit'});
        const byDay={};
        for(const r of history[this._config.runtime]||[]){const value=number(r.s??r.state),time=(r.lu??Date.parse(r.last_updated||r.last_changed)/1000)*1000;if(value===null)continue;const day=format.format(new Date(time));byDay[day]=Math.max(byDay[day]||0,value);}
        const days=Array.from({length:7},(_,i)=>new Date(end-(6-i)*86400000)),maximum=Math.max(1,...Object.values(byDay));
        this._runtime=days.map(date=>({date,key:format.format(date),value:byDay[format.format(date)]??null}));
        this._query('[data-runtime-bars]').innerHTML=days.map((d,i)=>{const value=byDay[format.format(d)],known=value!==undefined;return '<button class="runtime-day '+(i===6?'current':'')+'" data-runtime-day="'+i+'" aria-pressed="false" aria-label="'+esc(d.toLocaleDateString(this._hass.locale?.language||'en-US',{month:'long',day:'numeric',timeZone:this._hass.config.time_zone})+', '+this._duration(value??null))+'" title="'+esc(this._duration(value??null))+'"><b>'+(known?value.toFixed(1)+'h':'—')+'</b><i style="height:'+(known?Math.max(2,value/maximum*65):2)+'px;opacity:'+(known?1:.2)+'"></i><span>'+esc(d.toLocaleDateString(this._hass.locale?.language||'en-US',{weekday:'short',timeZone:this._hass.config.time_zone}))+'</span></button>';}).join('');
        this._runtimeFetched=Date.now();
        const selected=this._runtime.findIndex(day=>day.key===this._runtimePicked);
        if(selected>=0)this._selectRuntimeDay(selected);
      }catch(error){this._query('[data-runtime-bars]').innerHTML='<div class="empty">History unavailable</div>';console.warn('Comfort Sense runtime history unavailable',error);}
      finally{this._runtimeBusy=false;}
    }
  }

  // HA owns the modal stack, Escape/back behavior and focus restoration. No
  // Browser Mod dependency, household broadcast, or nested native <dialog>.
  class ComfortSenseCardDialog extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});}
    set hass(value){this._hass=value;if(this._card)this.updateContent();}
    updateContent(){this._card.hass=this._hass;}
    createContent(params){
      const card=document.createElement('comfort-sense-full-card');
      card.setConfig(params.config);
      return card;
    }
    title(){return 'Comfort Sense';}
    closeLabel(){return 'Close thermostat';}
    // Card Mod observes HA dialog hosts through Lit's update interface. This
    // vanilla host delegates it to the actual HA dialog instead of patching HA.
    requestUpdate(){this.shadowRoot.querySelector('ha-dialog')?.requestUpdate?.();}
    get updateComplete(){return this.shadowRoot.querySelector('ha-dialog')?.updateComplete||Promise.resolve(true);}
    async showDialog(params){
      this._hass=params.hass||this._hass;
      const title=esc(this.title(params));
      this.shadowRoot.innerHTML='<style>:host{--ha-dialog-surface-background:#000;--ha-dialog-width-md:780px;--mdc-dialog-min-width:min(780px,95vw);--mdc-dialog-max-width:95vw;--dialog-content-padding:0;color:#edf1f0}ha-dialog{--ha-dialog-max-width:95vw}button[slot]{color:#d9e7e3;background:transparent;border:0;font-size:24px;min-width:40px;min-height:40px;position:relative;cursor:pointer}</style><ha-dialog header-title="'+title+'" heading="'+title+'" width="medium"><button slot="headerNavigationIcon" aria-label="'+esc(this.closeLabel())+'">×</button></ha-dialog>';
      const dialog=this.shadowRoot.querySelector('ha-dialog');
      this._card=this.createContent(params);
      this.updateContent();
      dialog.append(this._card);
      this.shadowRoot.querySelector('button').onclick=()=>this.closeDialog();
      dialog.addEventListener('closed',()=>{
        if(dialog===this.shadowRoot.querySelector('ha-dialog'))this.closeDialog();
      });
      // Attribute activation also survives lazy definition of HA's dialog.
      // A pre-upgrade own `open` property can otherwise hide its reactive setter.
      dialog.setAttribute('open','');
    }
    closeDialog(){
      if(!this._card)return true;
      this._card.remove();this._card=null;
      const dialog=this.shadowRoot.querySelector('ha-dialog');if(dialog)dialog.removeAttribute('open');
      this.dispatchEvent(new CustomEvent('dialog-closed',{bubbles:true,composed:true,detail:{dialog:this.localName}}));
      return true;
    }
  }
  if(!customElements.get('comfort-sense-card-dialog'))customElements.define('comfort-sense-card-dialog',ComfortSenseCardDialog);

  const displayNumber=(value,unit='',digits=1)=>{
    const parsed=number(value);
    return parsed===null?'—':String(Number(parsed.toFixed(digits)))+unit;
  };
  const diagnosticRows=rows=>'<dl>'+rows.map(([label,value])=>
    '<div><dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd></div>').join('')+'</dl>';
  const diagnosticSection=(title,rows,note='')=>'<section><h3>'+esc(title)+'</h3>'+
    diagnosticRows(rows)+(note?'<p>'+esc(note)+'</p>':'')+'</section>';

  class ComfortSenseLearningDialog extends ComfortSenseCardDialog {
    title({kind}){return learningLabels[kind]||'Learning details';}
    closeLabel(){return 'Close learning details';}
    createContent({zone,kind}){
      this.zone=zone;
      this.kind=kind;
      this.rendered='';
      const content=document.createElement('div');
      content.className='learning-details';
      const style=document.createElement('style');
      style.textContent=`
        .learning-details{padding:12px clamp(14px,4vw,24px) 24px;color:#edf1f0;font:14px/1.45 var(--primary-font-family,Roboto,Arial,sans-serif)}
        .learning-details h2{font-size:19px;margin:0 0 4px;font-weight:600}
        .learning-details h3{font-size:15px;margin:0 0 8px;font-weight:600;color:#cdeee7}
        .learning-details p{margin:6px 0;color:#b1c1c2;overflow-wrap:anywhere}
        .learning-details section{margin-top:12px;padding:12px 14px;border:1px solid #243031;border-radius:12px;background:#0c1112}
        .learning-details dl{margin:0}
        .learning-details dl div{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;padding:5px 0;border-bottom:1px solid #243031}
        .learning-details dl div:last-child{border:0}
        .learning-details dt{color:#adbcbd}
        .learning-details dd{margin:0;text-align:right;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
        .learning-details button[data-entity]{margin:8px 8px 0 0;min-height:38px;padding:6px 10px;border:1px solid #2e4542;border-radius:9px;color:#ace7db;background:#112120;font:inherit;cursor:pointer;overflow-wrap:anywhere;max-width:100%}
        .learning-details button:focus-visible{outline:2px solid #6ff5df;outline-offset:2px}
      `;
      this.shadowRoot.append(style);
      content.addEventListener('click',event=>{
        const entityId=event.target.closest('button[data-entity]')?.dataset.entity;
        if(entityId)this.dispatchEvent(new CustomEvent('hass-more-info',{bubbles:true,composed:true,detail:{entityId}}));
      });
      return content;
    }
    state(id){return this._hass?.states?.[id];}
    entityButton(id,label){
      const state=this.state(id);
      return state?'<button data-entity="'+esc(id)+'">'+esc(label||state.attributes.friendly_name||id)+'</button>':'';
    }
    time(value){
      const timestamp=typeof value==='number'?value*1000:Date.parse(value);
      if(!Number.isFinite(timestamp))return '—';
      return new Intl.DateTimeFormat(this._hass?.locale?.language||'en-US',{
        dateStyle:'medium',timeStyle:'short',timeZone:this._hass?.config?.time_zone
      }).format(timestamp);
    }
    pidDetails(tuning){
      const a=tuning?.attributes||{};
      const rows=Object.values(a.controllers||{}).sort((x,y)=>Number(y.selected)-Number(x.selected));
      const sections=rows.map(row=>{
        const adjust=row.automatic_adjustment||{};
        const evidence=[
          ['Status',tuningLabels[row.status]||'Learning'],
          ['Accepted model',row.model_applied?'Applied':row.last_validated?'Available':'Collecting'],
          ['Samples',displayNumber(row.sample_count,'',0)],
          ['Observation span',displayNumber(row.observation_span_hours,' h')],
          ['Heating transitions',displayNumber(row.heating_transitions,'',0)]
        ];
        if(row.last_validated)evidence.push(
          ['Last validated',this.time(row.last_validated)],
          ['Temperature-rate prediction error',displayNumber(row.prediction_rate_rmse,' '+row.prediction_rate_unit,2)],
          ['Model validation improvement',displayNumber(row.validation_improvement_percent,'%')]
        );
        if(adjust.stage)evidence.push(
          ['Automatic adjustment',tuningLabels[adjust.stage]||adjust.stage],
          ['Successful tracking',displayNumber(adjust.successful_tracking_hours,' h')]
        );
        return diagnosticSection(row.name+(row.selected?' · Active source':''),evidence,
          [row.last_fit_result,row.fit_explanation||row.next_step].filter(Boolean).join('. '));
      }).join('');
      return '<p>'+esc(a.learning_paused_reason||tuningLabels[tuning?.state]||'Tuning status unavailable')+
        '</p>'+sections+this.entityButton(this.zone.tuning,'PID tuning sensor');
    }
    outdoorDetails(climate,tuning,unit){
      const outdoor=climate.outdoor_compensation||{}, a=tuning?.attributes||{};
      let temperature=number(climate.outdoor_temperature);
      if(temperature!==null&&unit!==climate.outdoor_temperature_unit){
        if(unit==='°F')temperature=temperature*1.8+32;
        else if(unit==='K')temperature+=273.15;
      }
      const coefficient=number(outdoor.coefficient);
      const perDegree=coefficient===null?null:100*coefficient/(unit==='°F'?1.8:1);
      const rows=[
        ['Status',outdoor.status||'Waiting for a heat-loss model'],
        ['Outdoor temperature',displayNumber(temperature,unit)],
        ['Learned heat-loss coefficient',displayNumber(perDegree,' pp/'+unit,2)],
        ['Baseline before solar',displayNumber(climate.shadow_mode?null:outdoor.baseline_before_solar_percent,'%')],
        ['Baseline sent to PID',displayNumber(climate.shadow_mode?null:outdoor.applied_duty_percent,'%')],
        ['Requested heat',displayNumber(climate.requested_duty_percent,'%')]
      ];
      const active=Object.values(a.controllers||{}).filter(row=>row.selected);
      return diagnosticSection('Heat-loss compensation',rows,
        'The coefficient estimates how many percentage points of baseline demand each degree of indoor–outdoor difference adds. PID and room protection determine the final request.')+
        active.map(row=>diagnosticSection(row.name,[
          ['Heat-loss model',row.outdoor_model_validated?'Validated':'Learning'],
          ['Outdoor range observed',displayNumber(row.outdoor_temperature_range,' '+unit)],
          ['Last model fit',this.time(row.last_validated)]
        ],row.outdoor_model_validated?'':row.next_step)).join('')+
        this.entityButton(this.zone.outdoor||a.outdoor_sensor,'Outdoor temperature sensor');
    }
    solarDetails(climate,tuning,unit){
      const solar=climate.solar_gain;
      if(!solar)return '<p>Solar diagnostics are unavailable.</p>';
      if(!solar.enabled)return '<p>Solar gain is off for this thermostat.</p>';
      const models=tuning?.attributes?.controllers||{};
      const scale=unit==='°F'?1.8:1;
      const rate=value=>displayNumber(number(value)===null?null:value*scale,' '+unit+'/h',2);
      const learning=this.kind==='solar';
      const rows=[
        ['Estimated warming',rate(solar.gain_c_per_hour)],
        ['Baseline reduction',displayNumber(solar.baseline_reduction_percent,' percentage points',2)],
        ['Requested heat',displayNumber(climate.requested_duty_percent,'%')],
        ['Weather',solar.status||'Unavailable']
      ];
      let message='The baseline reduction is the amount credited to sunlight before PID and room protection.';
      if(number(solar.baseline_reduction_percent)===null)message='Baseline reduction will appear when the updated integration loads.';
      const overview=learning?diagnosticSection('Solar model',[
        ['Training',solar.training_confidence||'Learning'],
        ['Weather',solar.status||'Unavailable']
      ],'Comfort Sense compares predictions on held-back observations before crediting sunlight.'):
        diagnosticSection('Effect on heating',rows,message);
      return overview+
        (solar.rooms||[]).map(room=>{
          const state=this.state(room.sensor);
          const model=models[room.id];
          const blockers=(room.room_lights||[]).map(id=>this.state(id)).filter(light=>light&&light.state!=='off');
          const roomRows=[
            ['Status',room.status||'Unavailable'],
            ['Model',room.model_validated?'Validated':room.sensor?'Learning':'No light sensor'],
            ['Estimated warming',rate(room.gain_c_per_hour)]
          ];
          if(room.sensor)roomRows.push(
            ['Illuminance',displayNumber(state?.state,' lx',0)],
            ['Last HA light update',this.time(state?.last_reported||state?.last_updated)]
          );
          if(learning&&room.sensor)roomRows.push(
            ['Reporting',room.sensor_reporting==='on_change'?'Only when lux changes':'Regular updates'],
            ['Night baseline readings',displayNumber(room.night_baseline_samples,'',0)],
            ['Daylight training samples',displayNumber(model?.daylight_sample_count,'',0)]
          );
          if(room.status?.startsWith('Room lights on')&&blockers.length)roomRows.push(['Lights blocking observations',
            blockers.map(light=>light.attributes.friendly_name||light.entity_id).join(', ')]);
          if(learning&&room.model_validated)roomRows.push(['Validation improvement from sunlight',
            displayNumber(number(room.forecast_improvement)===null?null:100*room.forecast_improvement,'%')]);
          return diagnosticSection(room.name,roomRows,learning&&!room.model_validated?model?.last_fit_result:'')+
            this.entityButton(room.sensor,room.name+' light sensor');
        }).join('')+
        (learning&&solar.active_controller==='_average'?diagnosticSection('Average controller',[
          ['Daylight training samples',displayNumber(models._average?.daylight_sample_count,'',0)]
        ],models._average?.last_fit_result):'')+
        this.entityButton(solar.weather_entity,'Weather source');
    }
    updateContent(){
      const state=this.state(this.zone.entity),a=state?.attributes||{};
      const tuning=this.state(this.zone.tuning);
      const unit=a.temperature_unit||this._hass?.config?.unit_system?.temperature||'°C';
      const summary='<h2>'+esc(a.friendly_name||this.zone.name)+'</h2>';
      const unavailable=!state||['unknown','unavailable'].includes(state.state);
      const detail=unavailable?'<p>Waiting for the thermostat to become available.</p>':
        '<p>Following '+esc(a.active_room||'no active room')+'</p>'+
        (this.kind==='pid'?this.pidDetails(tuning):this.kind==='outdoor'?this.outdoorDetails(a,tuning,unit):this.solarDetails(a,tuning,unit));
      const markup=summary+detail;
      if(markup===this.rendered)return;
      const active=this.shadowRoot.activeElement;
      const entity=this._card.contains(active)?active.dataset.entity:null;
      this._card.innerHTML=markup;
      if(entity)[...this._card.querySelectorAll('[data-entity]')].find(b=>b.dataset.entity===entity)?.focus({preventScroll:true});
      this.rendered=markup;
    }
  }
  if(!customElements.get('comfort-sense-learning-dialog'))
    customElements.define('comfort-sense-learning-dialog',ComfortSenseLearningDialog);

  class ComfortSenseCardEditor extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});}
    setConfig(config){this._config={...config,layout:config.layout||({tablet:'full',wall:'medium',summary:'compact'}[config.variant])||'full'};this._render();}
    set hass(hass){this._hass=hass;this._render();}
    _render(){
      if(!this._config)return;
      if(!this.shadowRoot.firstChild){
        this.shadowRoot.innerHTML='<style>:host{display:block}p{color:var(--secondary-text-color);font-size:13px;margin:8px 0 18px}details{margin-top:16px}summary{cursor:pointer;padding:12px 0}</style><ha-form data-main></ha-form><p>Thermostats left empty: show all Comfort Sense zones. Rooms and sensors follow the integration.</p><details><summary>Optional equipment</summary><ha-form data-extra></ha-form></details>';
        this.shadowRoot.addEventListener('value-changed',event=>{
          event.stopPropagation();const next={...this._config,...event.detail.value};
          delete next.variant;
          // Selecting thermostats replaces the old household-only zone overrides.
          if(Object.hasOwn(event.detail.value,'entities')){delete next.zones;delete next.entity;}
          this._config=next;
          this.dispatchEvent(new CustomEvent('config-changed',{detail:{config:next},bubbles:true,composed:true}));
        });
      }
      const main=this.shadowRoot.querySelector('[data-main]'),extra=this.shadowRoot.querySelector('[data-extra]');
      const entity=(name,domain,multiple=false)=>({name,selector:{entity:{filter:{domain},multiple}}});
      main.schema=[{name:'layout',required:true,selector:{select:{mode:'dropdown',options:[{value:'full',label:'Full · controls, rooms and history'},{value:'medium',label:'Medium · one zone at a time'},{value:'compact',label:'Compact · quick controls'}]}}},
        {name:'entities',selector:{entity:{filter:{domain:'climate',integration:'comfort_sense'},multiple:true}}},{name:'title',selector:{text:{}}}];
      if(this._config.layout==='compact')main.schema.push({name:'expand_on_tap',selector:{boolean:{}}});
      if(this._config.layout==='full')main.schema.push({name:'zone_tabs',selector:{boolean:{}}});
      extra.schema=[entity('furnace',['binary_sensor','switch']),entity('runtime','sensor'),entity('power','sensor'),entity('cooling','climate',true)];
      const data={...this._config,entities:this._config.entities||this._config.zones?.map(z=>z.entity)||[],cooling:(this._config.cooling||[]).map(z=>typeof z==='string'?z:z.entity)};
      const labels={layout:'Card size',entities:'Thermostats',title:'Title',expand_on_tap:'Open Full card with all thermostat tabs when tapped',zone_tabs:'Show one thermostat at a time with tabs',furnace:'Actual furnace running sensor',runtime:'Daily furnace runtime (hours)',power:'Furnace power (W)',cooling:'Additional cooling thermostats'};
      for(const form of [main,extra]){form.hass=this._hass;form.data=data;form.computeLabel=s=>labels[s.name]||s.name;}
    }
  }
  if(!customElements.get('comfort-sense-card-editor'))customElements.define('comfort-sense-card-editor',ComfortSenseCardEditor);
  for(const name of ['comfort-sense-dashboard','comfort-sense-card'])if(!customElements.get(name))customElements.define(name,class extends ComfortSenseDashboard{});
  window.customCards=window.customCards||[];
  for(const [layout,description] of [['full','Controls, room readings and interactive history'],['medium','Touch-friendly controls with zone tabs'],['compact','Temperature, active room and quick controls']]){
    const type='comfort-sense-'+layout+'-card';
    if(!customElements.get(type))customElements.define(type,class extends ComfortSenseDashboard{
      static defaultLayout=layout;
      static getStubConfig(){return {type:'custom:'+type,layout};}
    });
    if(!window.customCards.some(card=>card.type===type))window.customCards.push({type,name:'Comfort Sense · '+layout[0].toUpperCase()+layout.slice(1),description,preview:true});
  }
})();
