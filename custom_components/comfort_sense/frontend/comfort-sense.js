/* Comfort Sense console. Local assets; all writes use HA's authenticated admin API. */
const escapeHTML = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const clone = (value) => JSON.parse(JSON.stringify(value));
const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
const tabs = [
  ["overview", "Overview", "view-dashboard-outline"],
  ["rooms", "Rooms", "floor-plan"],
  ["schedules", "Schedules", "calendar-outline"],
  ["settings", "Settings", "cog-outline"],
];
const settingsPages = [
  ["equipment", "Heating", "Heater, outdoor sensor, presence and other heat", "radiator"],
  ["advanced", "Presets", "Temperatures, Guest mode and holds", "thermometer"],
  ["solar", "Solar gain", "Weather forecast and room light sensors", "weather-sunny"],
];
const icon = (name) => `<ha-icon icon="mdi:${name}" aria-hidden="true"></ha-icon>`;
const css = `
:host{display:block;height:100%;overflow:auto;color:var(--primary-text-color,#20292e);background:var(--primary-background-color,#f5f7f8);font-family:var(--paper-font-body1_-_font-family,system-ui,sans-serif);--cs-accent:var(--primary-color,#147d80);--cs-line:var(--divider-color,#dce3e6);--cs-muted:var(--secondary-text-color,#647278);--cs-surface:var(--card-background-color,#fff);--cs-soft:var(--secondary-background-color,#eef3f4);--cs-error:var(--error-color,#bd4545);--cs-warn:var(--warning-color,#a66512);font-size:14px;line-height:1.5}
*{box-sizing:border-box}button,input,select{font:inherit}button,a,input,select{touch-action:manipulation}button,a{ -webkit-tap-highlight-color:transparent }button{cursor:pointer}button:disabled{cursor:default;opacity:.5}a{color:var(--cs-accent)}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--cs-accent);outline-offset:3px}header{position:sticky;top:0;z-index:12;background:var(--cs-surface);border-bottom:1px solid var(--cs-line)}.top{max-width:1240px;margin:auto;padding:16px 30px;display:flex;gap:14px;align-items:center}.logo{width:43px;height:43px;object-fit:contain;background:#fff;border-radius:9px;padding:4px}.brand{font-size:19px;font-weight:750;letter-spacing:-.6px}.sub,.muted{color:var(--cs-muted)}.sub{font-size:12px}.grow{flex:1}.top select{max-width:260px}.version{font-size:12px;letter-spacing:.04em}nav{display:flex;gap:22px;max-width:1240px;padding:0 30px;margin:auto;overflow-x:auto}nav button{white-space:nowrap;border:0;border-bottom:3px solid transparent;border-radius:0;background:transparent;color:var(--cs-muted);padding:14px 0;font-weight:650}nav button[aria-selected=true]{color:var(--cs-accent);border-color:var(--cs-accent)}main{max-width:1240px;margin:auto;padding:32px 30px 130px}.heading{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}h1{font-size:28px;font-weight:730;letter-spacing:-1px;margin:0 0 4px}h2{font-size:18px;margin:0;font-weight:700;letter-spacing:-.3px}h3{font-size:15px;margin:0 0 6px}.intro{margin:0;color:var(--cs-muted)}.grid{display:grid;gap:20px;grid-template-columns:repeat(2,minmax(0,1fr))}.grid.three{grid-template-columns:repeat(3,minmax(0,1fr))}.card{background:var(--cs-surface);border:1px solid var(--cs-line);border-radius:18px;padding:23px;min-width:0}.cardhead{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:20px}.cardhead h2{margin:0}.card p{margin:8px 0}.space{margin-top:24px}.pill{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:30px;font-size:12px;font-weight:650;background:var(--cs-soft);color:var(--cs-muted);white-space:nowrap}.pill.good{color:var(--cs-accent);background:color-mix(in srgb,var(--cs-accent) 12%,var(--cs-surface))}.pill.error{color:var(--cs-error);background:color-mix(in srgb,var(--cs-error) 10%,var(--cs-surface))}.pill.warning{color:var(--cs-warn);background:color-mix(in srgb,var(--cs-warn) 10%,var(--cs-surface))}.button{display:inline-flex;justify-content:center;align-items:center;gap:8px;border:1px solid var(--cs-line);background:var(--cs-surface);color:inherit;border-radius:10px;padding:10px 15px;min-height:43px;text-decoration:none;font-weight:650}.button.primary{background:var(--cs-accent);border-color:var(--cs-accent);color:var(--text-primary-color,#fff)}.button.quiet{background:transparent;border-color:transparent}.button.danger{color:var(--cs-error)}.row{display:flex;align-items:center;gap:12px}.wrap{flex-wrap:wrap}.between{justify-content:space-between}.metric{font-size:55px;line-height:1.15;font-weight:730;letter-spacing:-2.5px}.metric small{font-size:23px;letter-spacing:-.5px;color:var(--cs-muted);font-weight:500}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:22px 0}.label{font-size:12px;color:var(--cs-muted);font-weight:650;letter-spacing:.02em}.divider{height:1px;background:var(--cs-line);margin:20px 0}.issue{display:flex;gap:13px;align-items:flex-start;padding:15px 0;border-bottom:1px solid var(--cs-line)}.issue:last-child{border:0;padding-bottom:0}.issue:first-child{padding-top:0}.issue .symbol{flex-shrink:0;display:grid;place-items:center;border-radius:9px;width:30px;height:30px;color:var(--cs-accent);background:var(--cs-soft);font-weight:800}.issue.error .symbol{color:var(--cs-error);background:color-mix(in srgb,var(--cs-error) 10%,var(--cs-surface))}.issue.warning .symbol{color:var(--cs-warn)}.issue strong{display:block}.issue p{color:var(--cs-muted);font-size:13px;margin:3px 0}.issue button{margin-left:auto}.roomstat{display:flex;gap:18px;align-items:center;margin-top:20px}.roomtemp{font-size:30px;font-weight:700;letter-spacing:-1px}.track{height:5px;border-radius:10px;background:var(--cs-soft);overflow:hidden;margin-top:7px}.track span{height:100%;display:block;background:var(--cs-accent)}.full{grid-column:1/-1}.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.field{display:block;min-width:0}.field>span:first-child,.field>label:first-child{display:block;font-weight:650;margin-bottom:7px}.hint{display:block;font-size:12px;color:var(--cs-muted);margin-top:6px}.input,select{width:100%;padding:11px 12px;border:1px solid var(--cs-line);border-radius:10px;background:var(--cs-surface);color:inherit;min-height:44px}.input:invalid{border-color:var(--cs-error)}.toggle{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:12px 0}.toggle strong{display:block}.toggle input{appearance:none;width:42px;height:24px;flex:0 0 42px;border:0;border-radius:24px;background:var(--cs-muted);position:relative;cursor:pointer}.toggle input:before{content:"";position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:var(--cs-surface);transition:transform .15s}.toggle input:checked{background:var(--cs-accent)}.toggle input:checked:before{transform:translateX(18px)}.segments{display:flex;gap:8px}.segments button{flex:1;padding:13px 8px;border-radius:11px;border:1px solid var(--cs-line);background:var(--cs-surface);color:inherit}.segments button[aria-pressed=true]{border-color:var(--cs-accent);background:color-mix(in srgb,var(--cs-accent) 9%,var(--cs-surface));color:var(--cs-accent)}.segments strong,.segments small{display:block}.segments small{font-size:12px;margin-top:2px;color:var(--cs-muted)}details{margin-top:18px;border-top:1px solid var(--cs-line);padding-top:16px}summary{cursor:pointer;font-weight:650;color:var(--cs-muted)}details[open]>summary{margin-bottom:16px}.empty{text-align:center;padding:38px 16px;color:var(--cs-muted)}.empty h2{color:var(--primary-text-color)}.footer{position:fixed;bottom:0;left:0;right:0;z-index:15;border-top:1px solid var(--cs-line);background:var(--cs-surface);padding:14px 28px;display:flex;align-items:center;justify-content:flex-end;gap:12px}.footer .savehint{margin-right:auto}.errorbox{border-radius:10px;background:color-mix(in srgb,var(--cs-error) 10%,var(--cs-surface));color:var(--cs-error);padding:13px 16px;margin-bottom:20px}.toast{position:fixed;bottom:92px;right:25px;z-index:25;padding:13px 19px;background:var(--cs-accent);color:var(--text-primary-color,#fff);border-radius:12px}.review{position:fixed;inset:0;z-index:22;background:color-mix(in srgb,var(--primary-text-color) 32%,transparent);display:grid;place-items:center;padding:20px}.dialog{max-width:600px;width:100%;max-height:85vh;overflow:auto;background:var(--cs-surface);border-radius:20px;padding:26px;box-shadow:0 20px 80px #0003}.dialog ul{padding-left:22px}.dialog li{padding:5px}.mobilemenu{display:none}.plan{padding:12px 0;border-bottom:1px solid var(--cs-line)}.plan:last-child{border:0}.plan strong{display:block}.inlinewarn{font-size:13px;color:var(--cs-warn)}.legend{display:flex;gap:15px;font-size:12px;color:var(--cs-muted);margin-top:12px}.miniicon{width:38px;height:38px;border-radius:12px;background:var(--cs-soft);display:grid;place-items:center;color:var(--cs-accent);font-size:18px}.targetline{font-size:16px;color:var(--cs-muted)}.roomhead{display:flex;justify-content:space-between;gap:12px}.roomhead input{font-size:19px;font-weight:700;min-width:0}.schedulehead{display:flex;gap:10px;align-items:center;margin-bottom:20px}.schedulehead input{flex:1;min-width:0}.stepnumber{font-size:12px;color:var(--cs-accent);font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:7px}.state-note{font-size:12px;color:var(--cs-muted)}.preview{padding:14px;background:var(--cs-soft);border-radius:12px;margin-top:16px}.preview b{font-weight:700}.help-link{font-size:13px}.tabnotice{margin-bottom:20px;padding:12px 16px;border-radius:12px;background:var(--cs-soft)}.learned{color:var(--cs-accent)}.right{text-align:right}
@media(max-width:850px){.grid.three{grid-template-columns:1fr 1fr}.top{padding:12px 18px}nav{padding:0 18px;gap:20px}main{padding:24px 18px 130px}.version{display:none}.top select{max-width:200px}.mobilemenu{display:block}.brand{font-size:17px}}
@media(max-width:580px){.grid,.grid.three,.fields{grid-template-columns:1fr}.heading{align-items:flex-start}.card{padding:19px;border-radius:15px}.top{gap:9px}.top .sub{display:none}.top .logo{width:34px;height:34px}.top select{max-width:155px;font-size:13px;padding:8px}.brand{font-size:16px}.metric{font-size:46px}.footer{padding:12px 16px}.footer .savehint{font-size:12px;max-width:110px}.button{padding:9px 12px}.issue{gap:9px}.issue .button{font-size:12px;padding:7px}.heading h1{font-size:25px}.metrics{gap:10px}.dialog{padding:21px}.top .button{padding:7px}.legend{flex-wrap:wrap}}
@media(max-width:580px){.cardhead{flex-wrap:wrap}.cardhead h2{flex:1 1 210px}.cardhead .pill{white-space:normal}.brand{white-space:nowrap;font-size:15px}.top select{max-width:130px}.top .button{padding:4px;min-height:32px;min-width:32px}.top .logo{width:28px;height:28px}.footer>a{display:none}.footer .button{white-space:nowrap}.heading{flex-wrap:wrap}.heading>div{flex:1 1 230px}}
.pill.error{color:var(--primary-text-color,#20292e)}.inlinewarn{color:var(--primary-text-color,#20292e);border-inline-start:3px solid var(--cs-warn);padding-inline-start:10px}
:host{display:flex;flex-direction:column;overflow:hidden;height:100dvh}header{flex-shrink:0}main{flex:1;min-height:0;width:100%;overflow:auto;padding-bottom:35px}.footer{position:relative;flex-shrink:0;left:auto;right:auto;bottom:auto}
/* Task-first layout: status, required inputs, optional features, detailed tuning. */
main{max-width:1160px;padding:24px 24px 35px}.heading{margin-bottom:18px}h1{font-size:27px}.intro{font-size:13px}.card{padding:20px;border-radius:15px}.cardhead{margin-bottom:16px}.cardhead h2{font-size:17px}.status-banner{display:flex;align-items:center;gap:14px;padding:18px 20px;border:1px solid var(--cs-line);border-radius:15px;background:var(--cs-surface);margin-bottom:14px}.status-banner.error{border-inline-start:4px solid var(--cs-error)}.status-banner.good{border-inline-start:4px solid var(--cs-accent)}.status-banner.warning{border-inline-start:4px solid var(--cs-warn)}.status-banner h2{font-size:21px}.status-banner p{margin:4px 0 0;font-size:13px;color:var(--cs-muted)}.status-mark{width:32px;height:32px;display:grid;place-items:center;border-radius:10px;background:var(--cs-soft);font-weight:800;flex-shrink:0}.status-banner.error .status-mark{color:var(--cs-error)}.comfort-strip{display:grid;grid-template-columns:1fr 1fr 2fr;align-items:center;gap:18px;padding:18px 20px;background:var(--cs-surface);border:1px solid var(--cs-line);border-radius:15px;margin-bottom:14px}.comfort-strip .label{display:block;font-size:11px;letter-spacing:.06em}.comfort-strip strong{display:block;font-size:33px;line-height:1.2;letter-spacing:-1px;margin-top:4px}.comfort-strip strong small{font-size:17px;font-weight:500;color:var(--cs-muted);letter-spacing:0}.comfort-source b{font-size:18px;display:block;margin:3px 0}.comfort-source>span:last-child{font-size:12px}.readiness{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:18px}.readiness-item{background:var(--cs-surface);border:1px solid var(--cs-line);border-radius:12px;padding:12px 14px;text-align:left;color:inherit;min-width:0}.readiness-name{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px;color:var(--cs-muted);margin-bottom:5px}.readiness-item>strong{display:block;font-size:16px}.readiness-item>small{display:block;font-size:11px;color:var(--cs-muted);margin-top:4px}.readiness-dot{font-weight:800;color:var(--cs-muted)}.readiness-dot.good{color:var(--cs-accent)}.readiness-dot.error{color:var(--cs-error)}.section-heading{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:24px 0 12px}.section-heading h2{font-size:18px}.room-overview{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.compact-room{border:1px solid var(--cs-line);border-radius:13px;background:var(--cs-surface);padding:15px 17px}.compact-room.selected-room{border-color:var(--cs-accent)}.compact-room h3{margin:0;font-size:16px}.compact-room .row{flex-wrap:wrap;gap:8px}.compact-room .room-reading{font-size:28px;letter-spacing:-1px}.room-reading small{font-size:15px;color:var(--cs-muted);font-weight:500;margin-left:3px}.compact-room .muted{font-size:12px}.next-card{margin-top:16px}.next-card .cardhead{margin-bottom:10px}.next-card p{margin-bottom:0}.disclosure{margin-top:16px}.disclosure>summary{display:flex;align-items:center;gap:12px;color:inherit;list-style:none;min-height:30px}.disclosure>summary::-webkit-details-marker{display:none}.disclosure>summary::after{content:"⌄";margin-inline-start:auto;font-size:18px;color:var(--cs-muted)}.disclosure[open]>summary::after{content:"⌃"}.summary-value{font-size:12px;color:var(--cs-muted);font-weight:400}.detail-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.detail-grid strong{display:block;font-size:14px}.attention-list{background:var(--cs-surface);border:1px solid var(--cs-line);border-radius:12px;margin-bottom:16px;padding:0 16px}.attention-item{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid var(--cs-line)}.attention-item:last-child{border:0}.attention-item strong,.attention-item span{display:block}.attention-item strong{font-size:13px}.attention-item span{font-size:12px;color:var(--cs-muted);margin-top:3px}.attention-item .button{flex-shrink:0;font-size:12px}.page-summary{display:flex;align-items:center;gap:12px;margin-bottom:18px;color:var(--cs-muted);font-size:12px;flex-wrap:wrap}.room-editors{align-items:start}.room-snapshot{display:flex;align-items:center;justify-content:space-between;margin:-4px 0 16px;padding-bottom:12px;border-bottom:1px solid var(--cs-line);color:var(--cs-muted);font-size:12px}.room-snapshot>span:first-child{font-size:22px;color:var(--primary-text-color);font-weight:650}.field-head{display:flex;gap:10px;justify-content:space-between;align-items:center;margin-bottom:7px}.field-head>label{font-weight:650}.requirement{font-size:10px;font-weight:600;background:var(--cs-soft);color:var(--cs-muted);border-radius:5px;padding:3px 6px;white-space:nowrap}.input-status{display:block;font-size:12px;margin-top:7px;color:var(--cs-muted)}.input-status.good{color:var(--cs-accent)}.input-status.warning{color:var(--primary-text-color);font-weight:600}.room-options{padding-top:12px;margin-top:12px}.room-options summary{font-size:12px;font-weight:500}.room-editor details>summary{font-size:13px}.notice{background:var(--cs-soft);border-radius:10px;padding:12px 14px;margin:14px 0;font-size:13px}.notice>strong,.notice>span{display:block}.notice>span{font-size:12px;color:var(--cs-muted);margin-top:4px}.notice.warning{border-inline-start:3px solid var(--cs-warn)}.compact-copy,.routine-copy{font-size:14px;margin:0;color:var(--cs-muted)}.external-card{margin-top:16px}.external-card .plan span{display:block}.routine-summary .cardhead{margin-bottom:8px}.compact-empty{text-align:left;padding:16px;border:1px dashed var(--cs-line);border-radius:12px;background:var(--cs-surface);font-size:13px}.schedule-editors{align-items:start}.schedule-editor{margin-top:0}.alarm-card{margin-top:20px}.eyebrow{font-size:11px;display:block;color:var(--cs-muted);margin-bottom:4px}.mode-caption{font-size:12px;color:var(--cs-muted)}.preset-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.preset-tile{padding:14px;border-radius:11px;background:var(--cs-soft)}.preset-tile input{font-size:24px;font-weight:650}.preset-tile .field>span:first-child{font-size:12px;color:var(--cs-muted)}.footer{gap:12px}.footer .savehint{font-size:12px}details>summary{line-height:1.5}nav button{min-height:44px}
@media(max-width:850px){.readiness{grid-template-columns:repeat(2,minmax(0,1fr))}.status-banner{align-items:flex-start;flex-wrap:wrap}.status-banner>.button{margin-left:46px}.preset-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:580px){main{padding:18px 16px 25px}.heading h1{font-size:24px}.heading{gap:8px}.heading>div{flex-basis:210px}.card{padding:17px}.status-banner{padding:14px;gap:10px}.status-banner h2{font-size:19px}.status-banner>.grow{flex:1 1 calc(100% - 44px)}.status-banner>.button{margin-left:42px;font-size:12px;min-height:38px;padding:8px 12px}.comfort-strip{grid-template-columns:1fr 1fr;gap:10px;padding:14px 16px}.comfort-source{grid-column:1/-1;display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-top:10px;border-top:1px solid var(--cs-line)}.comfort-source b{font-size:14px;margin:0}.comfort-source .label{font-size:10px}.comfort-source>span:last-child{margin-left:auto;font-size:11px}.comfort-strip strong{font-size:29px}.readiness{gap:8px}.readiness-item{padding:10px 12px}.readiness-item strong{font-size:14px}.readiness-item small{font-size:10px}.section-heading{margin-top:20px}.section-heading>.muted{font-size:11px}.room-overview{grid-template-columns:1fr}.compact-room{padding:12px 14px}.attention-item{align-items:flex-start;flex-wrap:wrap;gap:5px}.attention-item .button{padding:3px 0;min-height:28px}.cardhead{gap:8px;flex-wrap:wrap}.cardhead h2{flex:initial}.summary-value{font-size:11px}.disclosure>summary{align-items:flex-start;flex-wrap:wrap;gap:5px}.disclosure>summary>span:first-child{flex:1 1 180px}.disclosure>summary>span.summary-value{flex:1 1 auto}.disclosure>summary::after{flex:0 0 15px}.disclosure>summary{min-height:35px}.detail-grid{grid-template-columns:1fr}.preset-grid{gap:10px}.preset-tile{padding:10px}.preset-tile input{font-size:22px}.top{padding:10px 16px}.top select{max-width:130px}nav{display:flex;gap:18px;padding:0 12px;overflow-x:auto;scrollbar-width:none}nav button{flex:none}nav button{font-size:11px;padding:12px 2px;letter-spacing:-.1px}.sub{display:none}}
.learning-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:12px}.learning-metrics strong{display:block}
/* Keep the phone layout readable with one navigation row and a save bar only during edits. */
.top{max-width:1120px;padding:12px 22px;gap:10px}
.logo{width:36px;height:36px;flex:none;padding:3px;border-radius:9px}
.brand{font-size:17px;letter-spacing:-.025em;white-space:nowrap}
.zone-select{min-width:0;max-width:235px}
.top select{padding:8px 32px 8px 11px;font-weight:650;text-overflow:ellipsis}
.primary-nav{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;max-width:1120px;overflow:visible;padding:0 22px}
.primary-nav button{display:flex;justify-content:center;align-items:center;gap:8px;font-size:14px;min-height:46px;padding:8px 4px;letter-spacing:0}
.primary-nav ha-icon{--mdc-icon-size:19px;display:inline-flex;width:19px;height:19px}
.primary-nav ha-icon:not(:defined){display:none}
main{max-width:none;width:100%;padding:24px 22px 34px;scrollbar-gutter:stable}
#content,.empty,.errorbox{max-width:1076px;margin-inline:auto}
.heading{margin-bottom:18px;min-height:35px}
.heading h1{font-size:29px;line-height:1.18;margin:0}
.heading .intro{margin-top:5px;font-size:14px}
.subnav{display:flex;gap:4px;margin-bottom:16px;align-items:center}
.subnav button{padding:5px 10px;min-height:42px;font-weight:600}
.subnav ha-icon{--mdc-icon-size:18px}
.start-grid{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(270px,1fr);gap:12px;align-items:start}
.start-aside,.settings-list,.room-list,.schedule-list{display:grid;gap:10px}
.now-card{padding:20px;margin:0;border-top:3px solid var(--cs-accent)}
.now-card.error{border-top-color:var(--cs-error)}
.now-card.warning{border-top-color:var(--cs-warn)}
.now-head,.now-following,.now-action{display:flex;justify-content:space-between;align-items:center;gap:10px}
.now-head h2{font-size:22px}
.now-action{align-items:flex-start;margin-top:12px}
.now-action .button{flex:none}
.now-action p{font-size:13px;color:var(--cs-muted);margin:4px 0}
.now-readings{display:grid;grid-template-columns:1fr 1fr;margin:15px 0 13px;gap:12px}
.now-reading span,.now-following span,.task-copy small{display:block;font-size:12px;color:var(--cs-muted)}
.now-reading strong{display:block;font-size:clamp(27px,4.7vw,42px);line-height:1.1;letter-spacing:-.04em}
.now-reading strong small{font-size:.52em;margin-left:2px;color:var(--cs-muted);font-weight:550}
.now-following{padding-top:12px;border-top:1px solid var(--cs-line);align-items:flex-start}
.now-following>div:last-child{text-align:right}
.now-following b{font-size:14px;overflow-wrap:anywhere}
.tap-row{width:100%;display:flex;align-items:center;gap:12px;padding:13px 15px;text-align:start;border:1px solid var(--cs-line);border-radius:13px;background:var(--cs-surface);color:inherit;min-height:56px}
.tap-row:hover{border-color:var(--cs-accent)}
.tap-row .task-copy{flex:1;min-width:0}
.tap-row strong{display:block;font-size:15px;line-height:1.3}
.tap-row small{margin-top:3px}
.tap-chevron{flex:none;font-size:23px;font-weight:500;line-height:1;color:var(--cs-muted)}
.task-icon{display:grid;place-items:center;width:35px;height:35px;flex:none;border-radius:10px;background:var(--cs-soft);color:var(--cs-accent)}
.task-icon ha-icon{--mdc-icon-size:19px}
.task-icon:has(ha-icon:not(:defined)){display:none}
.attention-list{margin:12px 0}
.small-panel{padding:14px 16px}
.small-panel .cardhead{margin-bottom:7px}
.small-panel .cardhead .button{min-height:40px;padding:4px 8px}
.scannable{padding:0;border:1px solid var(--cs-line);border-radius:13px;background:var(--cs-surface);margin:0}
.scannable>summary{display:grid;grid-template-columns:minmax(0,1fr) auto 16px;align-items:center;gap:9px;padding:13px 15px;min-height:55px}
.scannable>summary::after{margin:0}
.scannable>summary>span:first-child{min-width:0;overflow-wrap:anywhere;line-height:1.3}
.scannable>summary>span:first-child strong{display:block;font-size:15px}
.scannable[open]>summary{margin:0;border-bottom:1px solid var(--cs-line)}
.scannable .summary-value{grid-column:2;min-width:0;max-width:170px;text-align:end;white-space:normal;overflow-wrap:anywhere}
.scannable .summary-value.warning{color:var(--cs-warn);font-weight:650}
.fold-body{min-width:0;padding:16px}
.fold-body>:first-child{margin-top:0}
.room-editor .fold-body .space{margin-top:16px}
.room-editor .room-temperature{font-size:16px;font-weight:700;color:var(--primary-text-color)}
.primary-nav button[aria-selected=true]{background:color-mix(in srgb,var(--cs-accent) 8%,transparent)}
.connection-list{display:grid;gap:10px}
.learning-summary{padding:6px 15px}
.learning-summary-row{display:grid;grid-template-columns:minmax(105px,1fr) auto;gap:2px 12px;align-items:center;padding:10px 0}
.learning-summary-row+.learning-summary-row{border-top:1px solid var(--cs-line)}
.learning-summary-row small{grid-column:1/-1;color:var(--cs-muted)}
.learning-summary-row strong:last-of-type{text-align:end}
.tap-row+.tap-row{margin-top:5px}
.settings-list>.tap-row,.start-aside>.tap-row{margin:0;text-decoration:none}
.diagnostics{margin-top:12px}
.footer[hidden]{display:none}
.footer{padding:10px 20px max(10px,env(safe-area-inset-bottom));gap:8px}
.footer .button{min-height:44px;padding-inline:13px}
.footer .savehint{min-width:0}
.footer .savehint .error-message{display:block;color:var(--cs-error)}
.notice.warning{color:var(--primary-text-color)}
@media(max-width:680px){
  .top{padding:8px 12px;gap:6px}
  .top .mobilemenu{min-width:36px;min-height:44px;padding:0}
  .top .logo{width:31px;height:31px}
  .brand{font-size:15px}
  .zone-select{max-width:42%}
  .top select{padding-inline:8px 24px;font-size:16px}
  .primary-nav{padding-inline:8px;gap:2px}
  .primary-nav button{padding-inline:2px;min-height:45px;gap:5px;font-size:13px}
  .primary-nav ha-icon{--mdc-icon-size:15px;width:15px;height:15px}
  main{padding:15px 12px 24px;scrollbar-gutter:auto}
  .heading{margin-bottom:13px}
  .heading h1{font-size:24px}
  .heading .intro{font-size:13px}
  .heading .button{font-size:13px;padding:6px 10px}
  .start-grid{grid-template-columns:minmax(0,1fr)}
  .now-card{padding:15px}
  .now-head h2{font-size:19px}
  .now-readings{margin:11px 0}
  .now-action{flex-wrap:wrap}
  .now-action .button{width:100%}
  .scannable>summary{padding:11px 12px;gap:7px;min-height:53px}
  .scannable .summary-value{max-width:107px;font-size:12px}
  .fold-body{padding:13px}
  .input,select{font-size:16px}
  .footer{padding-inline:11px}
}
@media(max-width:345px){
  .primary-nav ha-icon{display:none}
  .brand{font-size:13px}
  .top select{font-size:14px}
}
`;

class SenseEntityPicker extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.selected = [];
    this.entities = [];
    this.highlight = 0;
  }
  configure({ entities, selected, kind, multiple, label, timeZone }) {
    this.entities = entities;
    this.selected = Array.isArray(selected) ? selected : selected ? [selected] : [];
    this.kind = kind;
    this.timeZone = timeZone;
    this.multiple = multiple;
    this.label = label;
    this.render();
  }
  refreshEntities(entities) {
    this.entities = entities;
    this.shadowRoot.querySelectorAll("[data-chip]").forEach(chip => {
      const id = chip.dataset.chip;
      const entity = entities.find(item => item.entity_id === id);
      chip.querySelector("strong").textContent = entity?.name || id;
      chip.querySelector("small").textContent = entity ? this.stateText(entity) : "Unavailable";
      chip.querySelector("button").setAttribute("aria-label", "Remove " + (entity?.name || id));
    });
    const results = this.shadowRoot.querySelector(".options");
    if (results && !results.hidden) {
      const highlighted = results.querySelector(".active")?.dataset.id;
      const focused = this.shadowRoot.activeElement?.dataset.id;
      this.options(highlighted, focused);
    }
  }
  stateText(e) {
    if (e.device_class === "timestamp" && Number.isFinite(Date.parse(e.state))) {
      try {
        return new Intl.DateTimeFormat(undefined, {
          timeZone: this.timeZone,
          dateStyle: "medium",
          timeStyle: "short",
        }).format(new Date(e.state));
      } catch {
        return e.state;
      }
    }
    return `${e.state} ${e.unit || ""}`.trim();
  }
  allowed(e) {
    const domain = e.entity_id.split(".")[0];
    if(this.kind==='illuminance')return domain==='sensor'&&(e.device_class==='illuminance'||['lx','lux'].includes(e.unit));
    if (this.kind === "heat_source")
      return ["binary_sensor", "input_boolean", "switch"].includes(domain)
        || (domain === "sensor" && ["W", "kW", "mW"].includes(e.unit));
    return this.kind === "temperature"
      ? domain === "sensor" && (e.device_class === "temperature" || ["°C", "°F", "K"].includes(e.unit))
      : this.kind === "timestamp"
        ? domain === "sensor" && e.device_class === "timestamp"
        : this.kind === "presence"
          ? ["person", "binary_sensor", "zone", "device_tracker"].includes(domain)
          : domain === this.kind;
  }
  render() {
    this.shadowRoot.innerHTML = `<style>
      :host{display:block;font-size:14px;line-height:1.45}
      *{box-sizing:border-box}button,input{font:inherit}button{cursor:pointer}
      button:focus-visible,input:focus-visible{outline:2px solid var(--cs-accent);outline-offset:2px}
      .picker{position:relative}.chips{display:grid;gap:4px}.chips:not(:empty){margin-bottom:6px}
      .chip{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:1px 3px 1px 10px;background:var(--cs-soft);border-radius:8px}
      .chip span{overflow-wrap:anywhere}.chip strong{font-size:13px;font-weight:650}.chip small{display:block;color:var(--cs-muted)}
      .chip button{background:transparent;border:0;color:var(--cs-muted);width:44px;height:44px;flex:none;font-size:21px}
      .input{width:100%;min-height:44px;padding:10px;border:1px solid var(--cs-line);border-radius:8px;background:var(--cs-surface);color:inherit}
      .options{position:absolute;z-index:20;top:100%;inset-inline:0;max-height:245px;overflow:auto;border:1px solid var(--cs-line);border-radius:8px;background:var(--cs-surface);box-shadow:0 8px 18px #0002;padding:4px;margin-top:5px}
      .option{width:100%;min-height:44px;text-align:start;border:0;border-radius:6px;background:transparent;color:inherit;padding:8px}
      .option:hover,.option.active{background:var(--cs-soft)}
      .option small{display:block;color:var(--cs-muted);overflow-wrap:anywhere;font-size:11px}
      .option strong{overflow-wrap:anywhere}.value{float:inline-end;margin-inline-start:7px;color:var(--cs-accent);font-size:12px}.offline{color:var(--cs-error)}
      .empty{padding:12px;color:var(--cs-muted)}
      @media(max-width:680px){.input{font-size:16px}.options{position:static;max-height:210px;box-shadow:none}}
      </style><div class="picker"><div class="chips">${this.selected
      .map((id) => {
        let e = this.entities.find((e) => e.entity_id === id);
        return `<div class="chip" data-chip="${escapeHTML(id)}"><span><strong>${escapeHTML(e?.name || id)}</strong><small>${escapeHTML(e ? this.stateText(e) : "Unavailable")}</small></span><button type="button" data-remove="${escapeHTML(id)}" aria-label="Remove ${escapeHTML(e?.name || id)}">×</button></div>`;
      })
      .join(
        "",
      )}</div><input class="input" type="search" aria-label="${escapeHTML(this.label)}" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="options" placeholder="${this.selected.length && !this.multiple ? "Replace entity…" : "Search by name or entity…"}" autocomplete="off"><div id="options" class="options" role="listbox" hidden></div></div>`;
    const input = this.shadowRoot.querySelector("input");
    input.addEventListener("input", () => this.options());
    input.addEventListener("focus", () => this.options());
    input.addEventListener("keydown", (e) => {
      let options = [...this.shadowRoot.querySelectorAll(".option")];
      if (e.key === "Escape") {
        this.close();
        return;
      }
      if (["ArrowDown", "ArrowUp"].includes(e.key)) {
        e.preventDefault();
        this.highlight = Math.max(
          0,
          Math.min(options.length - 1, this.highlight + (e.key === "ArrowDown" ? 1 : -1)),
        );
        options.forEach((o, i) => o.classList.toggle("active", i === this.highlight));
        options[this.highlight]?.scrollIntoView({ block: "nearest" });
        input.setAttribute("aria-activedescendant", `option-${this.highlight}`);
      }
      if (e.key === "Enter" && options[this.highlight]) {
        e.preventDefault();
        options[this.highlight].click();
      }
    });
    this.shadowRoot.querySelectorAll("[data-remove]").forEach(
      (b) =>
        (b.onclick = () => {
          this.selected = this.selected.filter((id) => id !== b.dataset.remove);
          this.changed();
        }),
    );
    this.onfocusout = () =>
      setTimeout(() => {
        if (!this.matches(":focus-within")) this.close();
      }, 120);
  }
  close() {
    this.shadowRoot.querySelector(".options").hidden = true;
    const input = this.shadowRoot.querySelector("input");
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }
  options(highlighted, focused) {
    const input = this.shadowRoot.querySelector("input"),
      term = input.value.toLowerCase();
    let results = this.entities
      .filter(
        (e) =>
          this.allowed(e) &&
          !this.selected.includes(e.entity_id) &&
          (e.name + " " + e.entity_id).toLowerCase().includes(term),
      )
      .sort((a, b) => a.name.localeCompare(b.name))
      .slice(0, 40);
    this.highlight = Math.max(0, results.findIndex(entity => entity.entity_id === highlighted));
    const list = this.shadowRoot.querySelector(".options");
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    if (results.length) input.setAttribute("aria-activedescendant", `option-${this.highlight}`);
    else input.removeAttribute("aria-activedescendant");
    list.innerHTML = results.length
      ? results
          .map(
            (e, i) =>
              `<button type="button" role="option" aria-selected="false" id="option-${i}" class="option ${i === this.highlight ? "active" : ""}" data-id="${escapeHTML(e.entity_id)}"><span class="value ${["unavailable", "unknown"].includes(e.state) ? "offline" : ""}">${escapeHTML(this.stateText(e))}</span><strong>${escapeHTML(e.name)}</strong><small>${escapeHTML(e.entity_id)}</small></button>`,
          )
          .join("")
      : `<div class="empty">No matching ${escapeHTML(this.kind)} entities</div>`;
    list.querySelectorAll("button").forEach(
      (b) =>
        (b.onclick = () => {
          this.selected = this.multiple ? [...this.selected, b.dataset.id] : [b.dataset.id];
          this.changed();
        }),
    );
    if (focused) {
      const option = [...list.querySelectorAll("button")].find(button => button.dataset.id === focused);
      (option || input).focus({ preventScroll: true });
    }
  }
  changed() {
    this.dispatchEvent(
      new CustomEvent("selection-changed", {
        detail: this.multiple ? this.selected : this.selected[0] || "",
        bubbles: true,
        composed: true,
      }),
    );
    this.render();
  }
}
customElements.define("sense-entity-picker", SenseEntityPicker);

class ComfortSensePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = "overview";
    this.dirty = false;
    this.loading = false;
    this.pick = 0;
    this.error = "";
    this.views = new Map();
  }
  set hass(value) {
    this._hass = value;
    if (!this.data && !this.loading && this.isConnected) this.load();
    else if (this.tab === "overview" && !this.dirty && this.data) {
      const climate = value.states?.[this.entry?.climate_entity];
      if (climate !== this.lastClimate) {
        this.lastClimate = climate;
        this.updateOverview();
      }
    } else if (this.tab === "learning") this.updateLearning();
  }
  get entry() {
    return this.data?.entries.find((e) => e.entry_id === this.entryId) || this.data?.entries[0];
  }
  connectedCallback() {
    this.render();
    if (this._hass) this.load();
    this.timer = setInterval(() => this.load(true), 15000);
  }
  disconnectedCallback() {
    clearInterval(this.timer);
  }
  async load(quiet = false) {
    if (!this._hass || this.loading) return;
    this.loading = true;
    try {
      const [data, catalog] = await Promise.all([
        this._hass.callWS({ type: "comfort_sense/console" }),
        this._hass.callWS({ type: "comfort_sense/dashboard" }).catch(() => null),
      ]);
      if (Array.isArray(catalog?.thermostats)) this.thermostats = catalog.thermostats;
      const previousId = this.entry?.entry_id;
      const previousRevision = this.baseRevision;
      const previousChoices = JSON.stringify(this.data?.entries.map(entry => [entry.entry_id, entry.name]));
      const choices = JSON.stringify(data.entries.map(entry => [entry.entry_id, entry.name]));
      this.data = data;
      if (!data.entries.some(entry => entry.entry_id === this.entryId)) {
        this.entryId = data.entries[0]?.entry_id;
        this.dirty = false;
      }
      if (!this.dirty) {
        this.draft = clone(this.entry?.config || {});
        this.base = clone(this.draft);
        this.baseRevision = this.entry?.revision;
      }
      this.error = "";
      if (!quiet || previousId !== this.entry?.entry_id || previousRevision !== this.baseRevision || previousChoices !== choices) this.render();
      else if (this.tab === "overview" && this.entry) this.updateOverview();
      else {
        this.updateTop();
        this.updateSolar();
        this.updateLearning();
        this.updateHeatSources();
        this.updateRoomSummaries();
        for (const {id, kind} of this.pickers)
          this.shadowRoot.getElementById(id)?.refreshEntities(this.pickerEntities(kind));
      }
    } catch (e) {
      this.error = e.message || "Unable to load Comfort Sense. Check the integration is loaded.";
      if (!quiet) this.render();
    } finally {
      this.loading = false;
    }
  }
  header() {
    const group = settingsPages.some(([id]) => id === this.tab) ? "settings"
      : this.tab === "learning" ? "overview" : this.tab;
    return `<header>
      <div class="top"><button class="button quiet mobilemenu" data-menu aria-label="Open Home Assistant sidebar">☰</button>
        <img class="logo" src="/comfort_sense_static/icon.png" alt=""><div class="brand">Comfort Sense</div><div class="grow"></div>
        ${this.entry ? `<select class="zone-select" aria-label="Choose thermostat" data-thermostat ${this.saving ? "disabled" : ""}>
          ${this.data.entries.map(e => `<option value="${escapeHTML(e.entry_id)}" ${e.entry_id === this.entry.entry_id ? "selected" : ""}>${escapeHTML(this.displayName(e.name))}</option>`).join("")}
        </select>` : ""}
      </div>
      ${this.entry ? `<nav class="primary-nav" role="tablist" aria-label="Comfort Sense sections">
        ${tabs.map(([id, label, glyph]) => `<button role="tab" aria-selected="${group === id}" data-tab="${id}">${icon(glyph)}${label}</button>`).join("")}
      </nav>` : ""}
    </header>`;
  }
  render() {
    this.rememberView();
    const sameView = this.renderedView === this.viewKey();
    const focused = this.shadowRoot.activeElement?.dataset?.focus;
    this.pickers = [];
    this.pick = 0;
    this.shadowRoot.innerHTML = `<style>${css}</style>${this.header()}
      <main>${this.error ? `<div class="errorbox" role="alert">${escapeHTML(this.error)} <button class="button quiet" data-reload>Reload settings</button></div>` : ""}
        ${!this.data ? `<div class="empty">${this.error ? "" : "Loading thermostats…"}</div>`
          : !this.entry ? `<div class="empty"><h1>Set up Comfort Sense</h1><a class="button primary" href="/config/integrations/dashboard/add?domain=comfort_sense">Add thermostat</a></div>`
          : `<div id="content">${this[this.tab]()}</div>`}
      </main>
      ${this.entry ? `<div class="footer" ${this.dirty ? "" : "hidden"}>
        <div class="savehint"><span id="save-state">Unsaved changes</span><span id="save-error-inline" class="error-message" role="alert" hidden></span></div>
        <button class="button quiet" data-discard>Discard</button>
        <button class="button primary" data-review>Save changes</button>
      </div>` : ""}`;
    this.bind();
    this.updateRoomSummaries();
    this.restoreView(sameView);
    if (focused) this.shadowRoot.querySelector(`[data-focus="${focused}"]`)?.focus();
  }
  heading(title, sub = "", action = "") {
    return `<div class="heading"><div><h1 tabindex="-1">${escapeHTML(title)}</h1>${sub ? `<p class="intro">${sub}</p>` : ""}</div>${action}</div>`;
  }
  sectionLink(tab, label, detail, glyph) {
    return `<button class="tap-row" data-tab="${tab}"><span class="task-icon">${icon(glyph)}</span>
      <span class="task-copy"><strong>${escapeHTML(label)}</strong>${detail ? `<small>${escapeHTML(detail)}</small>` : ""}</span><span class="tap-chevron" aria-hidden="true">›</span>
    </button>`;
  }
  backLink(tab, label) {
    return `<div class="subnav"><button class="button quiet" data-tab="${tab}"><span class="tap-chevron" aria-hidden="true">‹</span>${escapeHTML(label)}</button></div>`;
  }
  fold(title, value, id, body, {open = false, warning = false} = {}) {
    return `<details class="scannable disclosure" data-disclosure="${escapeHTML(id)}" ${open ? "open" : ""}>
      <summary><span>${escapeHTML(title)}</span><span class="summary-value ${warning ? "warning" : ""}">${escapeHTML(value)}</span></summary>
      <div class="fold-body">${body}</div>
    </details>`;
  }
  settings() {
    return this.heading("Settings") + `<div class="settings-list">
      ${settingsPages.map(([id, label, detail, glyph]) => this.sectionLink(id, label, detail, glyph)).join("")}
      <a class="tap-row" href="/config/integrations/dashboard/add?domain=comfort_sense">
        <span class="task-icon">${icon("plus")}</span><span class="task-copy"><strong>Add thermostat</strong></span><span class="tap-chevron" aria-hidden="true">›</span>
      </a>
    </div>`;
  }
  navigate(tab, disclosure) {
    if (this.saving) return;
    const changed = this.tab !== tab;
    this.tab = tab;
    this.render();
    if (disclosure) {
      const section = this.shadowRoot.querySelector(`details[data-disclosure="${CSS.escape(disclosure)}"]`);
      if (section) {
        section.open = true;
        section.querySelector("summary")?.focus();
      }
    } else if (changed) this.shadowRoot.querySelector("h1")?.focus({ preventScroll: true });
  }
  viewKey() {
    return JSON.stringify([this.entry?.entry_id, this.tab]);
  }
  rememberView() {
    if (!this.renderedView) return;
    const state = this.views.get(this.renderedView) || { disclosures: new Map() };
    this.shadowRoot.querySelectorAll("details[data-disclosure]").forEach((el) => {
      state.disclosures.set(el.dataset.disclosure, el.open);
    });
    state.scroll = this.shadowRoot.querySelector("main")?.scrollTop || 0;
    const focused = this.shadowRoot.activeElement;
    state.focus = focused?.matches("summary") ? focused.parentElement.dataset.disclosure : null;
    this.views.set(this.renderedView, state);
  }
  restoreView(restoreFocus = false) {
    this.renderedView = this.viewKey();
    const state = this.views.get(this.renderedView);
    if (!state) return;
    this.shadowRoot.querySelectorAll("details[data-disclosure]").forEach((el) => {
      if (state.disclosures.has(el.dataset.disclosure))
        el.open = state.disclosures.get(el.dataset.disclosure);
      if (restoreFocus && el.dataset.disclosure === state.focus)
        el.querySelector("summary")?.focus({ preventScroll: true });
    });
    const main = this.shadowRoot.querySelector("main");
    if (main) main.scrollTop = state.scroll;
  }
  pill(text, type = "") {
    return `<span class="pill ${type}">${escapeHTML(text)}</span>`;
  }
  temp(value) {
    return value === null || value === undefined ? "—" : Number(value).toFixed(1).replace(/\.0$/, "");
  }
  live() {
    const e = this.entry,
      s = this._hass?.states?.[e.climate_entity],
      a = s?.attributes;
    if (!a) return e.live;
    return {
      ...e.live,
      mode: s.state,
      preset: a.preset_mode,
      manual_until: a.manual_hold_until ? Date.parse(a.manual_hold_until) / 1000 : null,
      source: a.active_room,
      reason: a.control_reason,
      temperature: a.current_temperature,
      target: a.temperature,
      demand: a.requested_duty_percent,
      observed: a.observed_relay_on,
      target_origin: a.target_origin || e.live.target_origin,
    };
  }
  learning() {
    this.lastLearningMarkup = this.learningReport();
    return this.backLink("overview", "Overview") + this.heading("Learning status") +
      `<div data-learning-report>${this.lastLearningMarkup}</div>`;
  }
  learningReport() {
    const entry = this.entry;
    const tuning = this.thermostats?.find((z) => z.entity === entry.climate_entity)?.tuning;
    const sensor = this._hass.states?.[tuning];
    const climate = this._hass.states?.[entry.climate_entity];
    const available = (s) => s && !["unknown", "unavailable"].includes(s.state);
    const report = available(sensor) ? sensor.attributes : {};
    const live = available(climate) ? climate.attributes : {};
    const solar = live.solar_gain || {};
    const outdoor = live.outdoor_compensation || {};
    const format = (n, unit = "") => Number.isFinite(n)
      ? n.toLocaleString(undefined, { maximumFractionDigits: 2 }) + unit : "—";
    const metric = (label, value) =>
      `<div><span class="label">${label}</span><strong>${escapeHTML(value)}</strong></div>`;
    const summary = (label, state, detail) =>
      `<div class="learning-summary-row"><span>${label}</span><strong>${escapeHTML(state)}</strong>${detail ? `<small>${escapeHTML(detail)}</small>` : ""}</div>`;
    const phase = (value) => ({
      learning: "Collecting", early_tuning: "Early tuning", validated: "Validated",
      establishing: "Establishing", refining: "Refining", fine_tuning: "Fine tuning",
      manual: "Manual", mixed: "Mixed", paused: "Paused", no_active_room: "No active room",
    })[value];
    const highlights = [
      summary("PID tuning", phase(sensor?.state) || "Waiting for status",
        report.learning_paused_reason || (report.total_controllers
          ? `${report.validated_controllers} of ${report.total_controllers} controllers validated`
          : "Learning status is temporarily unavailable.")),
      summary("Outdoor compensation", outdoor.status || report.outdoor_compensation_status || "Waiting for status",
        Number.isFinite(outdoor.applied_duty_percent)
          ? `${format(outdoor.applied_duty_percent, "%")} baseline heat demand`
          : ""),
      summary("Solar gain", solar.enabled ? solar.training_confidence || "Collecting"
        : entry.config.solar_enabled ? "Waiting for status" : "Off",
        solar.enabled && Number.isFinite(solar.baseline_reduction_percent)
          ? `${solar.status || "Enabled"} · ${format(solar.baseline_reduction_percent)} percentage points of baseline reduction`
          : entry.config.solar_enabled ? solar.status || "" : ""),
    ].join("");
    const controllers = [...entry.config.rooms, { id: "_average", name: "Average" }].map(({ id, name }) => {
      const row = report.controllers?.[id];
      const source = entry.rooms.find(r => r.id === id);
      const scores = source?.comparison;
      const rate = value => format(value * (this.data.unit === "°F" ? 1.8 : 1), " " + this.data.unit + "/h");
      const sun = solar.rooms?.find((r) => r.id === id);
      const adjustment = row?.automatic_adjustment;
      const model = row?.stage === "full" ? "Validated model"
        : row?.stage === "early" ? "Early model" : row ? "Collecting" : "Waiting for data";
      const validation = Number.isFinite(row?.prediction_rate_rmse)
        ? format(row.prediction_rate_rmse, ` ${row.prediction_rate_unit || ""}`) : "Pending";
      return `<details class="scannable disclosure" data-disclosure="learning-${escapeHTML(id)}">
        <summary><span><strong>${escapeHTML(name)}</strong>${row?.selected ? '<small class="muted">Active</small>' : ""}</span>
          <span class="summary-value">${model}</span></summary><div class="fold-body">
        <div class="learning-metrics">
          ${metric("Thermal samples", format(row?.sample_count))}
          ${metric("Daylight samples", format(row?.daylight_sample_count))}
          ${metric("Prediction error", validation)}
        </div>
        ${sun?.sensor && solar.enabled ? `<p class="state-note">${escapeHTML(sun.status)}${sun.model_validated ? " · Solar model validated" : ""}</p>` : ""}
          ${row ? `<div class="detail-grid">
            ${metric("Observed time", format(row.observed_hours, " h"))}
            ${metric("Heating transitions", format(row.heating_transitions))}
            ${metric("Squared error reduction", format(row.validation_improvement_percent, "%"))}
            ${metric("Outdoor temperature range", format(row.outdoor_temperature_range, ` ${this.data.unit}`))}
            ${metric("Heat-loss model", row.outdoor_model_validated ? "Validated" : "Pending")}
            ${metric("Control tuning", row.tuning_mode === "manual" ? "Manual" : phase(adjustment?.stage) || "Automatic")}
            ${metric("Successful tracking", format(adjustment?.successful_tracking_hours, " h"))}
          </div>
          ${Number.isFinite(scores?.adaptive_error_c_h) ? `<div class="detail-grid">
            ${metric("Raw error", rate(scores.reference_error_c_h))}
            ${metric("Adaptive error", rate(scores.adaptive_error_c_h))}
            ${metric("Paired samples", format(scores.samples))}
            </div><p class="hint">Lower error means more accurate temperature change predictions.</p>` : ""}
          <p class="state-note">${escapeHTML(row.model_applied ? "Learned tuning applied" : "Learned tuning inactive")}</p>
          <p class="state-note">${escapeHTML(row.last_fit_result)}</p>
          ${row.next_step ? `<p class="hint">${escapeHTML(row.next_step)}</p>` : ""}`
        : '<p class="state-note">Waiting for the tuning status sensor.</p>'}
        <p class="hint">Prediction error measures estimated versus observed temperature change per hour.</p>
        </div></details>`;
    }).join("");
    return `<section class="card learning-summary" aria-label="Learning summary">${highlights}</section>
      <div class="section-heading"><h2>Rooms &amp; Average</h2></div><div class="room-list">${controllers}</div>`;
  }
  updateLearning() {
    if (this.tab !== "learning" || !this.entry || this.learningFrame) return;
    this.learningFrame = requestAnimationFrame(() => {
      this.learningFrame = null;
      const report = this.shadowRoot.querySelector("[data-learning-report]");
      if (!report) return;
      const markup = this.learningReport();
      if (markup === this.lastLearningMarkup) return;
      this.lastLearningMarkup = markup;
      this.rememberView();
      report.innerHTML = markup;
      this.restoreView(true);
    });
  }
  inputHealth(ids, kind = "temperature") {
    ids = (Array.isArray(ids) ? ids : [ids]).filter(Boolean);
    const ready = ids.filter((id) => {
      const live = this._hass?.states?.[id];
      const row = this.data.entities.find((e) => e.entity_id === id);
      const value = live?.state ?? row?.state;
      if (value == null || ["", "unknown", "unavailable"].includes(value) || live?.attributes?.restored)
        return false;
      if (kind === "temperature")
        return (
          Number.isFinite(Number(value)) &&
          ["°C", "°F", "K"].includes(live?.attributes?.unit_of_measurement ?? row?.unit)
        );
      if (["switch", "binary_sensor"].includes(kind)) return ["on", "off"].includes(value);
      if (kind === "timestamp") return Number.isFinite(Date.parse(value));
      return true;
    }).length;
    return { total: ids.length, ready, ok: !!ids.length && ready === ids.length };
  }
  roomHealth(room) {
    const health = this.inputHealth(room.temperature_sensors);
    const current = this.entry.rooms.find((r) => r.id === room.id);
    const saved = this.entry.config.rooms.find((r) => r.id === room.id);
    if (
      current &&
      saved &&
      JSON.stringify(saved.temperature_sensors) === JSON.stringify(room.temperature_sensors) &&
      current.temperature == null
    )
      return { ...health, ready: 0, ok: false };
    return health;
  }
  displayName(name = this.entry.name) {
    return name.replace(/^Comfort\s?Sense[-\s]*/i, "").trim() || name;
  }
  setupTiles() {
    const c = this.entry.config,
      heater = this.inputHealth(c.heater, "switch"),
      rooms = c.rooms.filter((r) => this.roomHealth(r).ready > 0).length;
    const occupancy = c.rooms.filter((r) => this.inputHealth(r.occupancy_sensors, "binary_sensor").ok).length;
    const outdoor = this.inputHealth(c.outdoor_sensor);
    outdoor.ok = outdoor.ok && this.entry.live.outdoor != null;
    return [
      {
        name: "Heater",
        value: heater.ok ? "Connected" : "Offline",
        note: "Required for heat",
        ok: heater.ok,
        tab: "equipment",
      },
      {
        name: "Room temperatures",
        value: `${rooms} of ${c.rooms.length} ready`,
        note: "Required per room",
        ok: rooms === c.rooms.length,
        tab: "rooms",
      },
      {
        name: "Occupancy",
        value: occupancy ? `${occupancy} ${occupancy === 1 ? "room" : "rooms"} connected` : "Not connected",
        note: "For automatic room selection",
        ok: occupancy > 0,
        optional: true,
        tab: "rooms",
      },
      {
        name: "Outdoor",
        value: outdoor.ok
          ? `${this.temp(this.entry.live.outdoor)}${this.data.unit}`
          : c.outdoor_sensor
            ? "Unavailable"
            : "Not connected",
        note: "For thermal learning",
        ok: outdoor.ok,
        optional: true,
        tab: "equipment",
      },
    ];
  }
  operatingStatus() {
    const c = this.entry.config,
      l = this.live();
    if (!this.inputHealth(c.heater, "switch").ok)
      return {
        title: "Heating unavailable",
        detail: "The heater relay is offline.",
        label: "Check heater connection",
        tab: "equipment",
        tone: "error",
      };
    const ready = c.rooms.filter((r) => this.roomHealth(r).ready > 0).length;
    if (!ready)
      return {
        title: "Room temperature needed",
        detail: "Connect a room temperature sensor to start heating.",
        label: "Check room sensors",
        tab: "rooms",
        tone: "error",
      };
    if (c.shadow)
      return {
        title: "Observation mode",
        detail: "Comfort Sense is monitoring room temperatures.",
        label: "Review operating mode",
        tab: "equipment",
        tone: "info",
      };
    if (l.mode !== "heat")
      return {
        title: "Heating is off",
        detail: "",
        label: "Open thermostat controls",
        controls: true,
        tone: "info",
      };
    if (/Startup/i.test(l.reason || ""))
      return {
        title: "Waiting for the heater",
        detail: l.reason,
        label: "Check heater status",
        tab: "equipment",
        tone: "info",
      };
    if (/protection|limit|unavailable|failed/i.test(l.reason || ""))
      return {
        title: "Heating paused",
        detail: l.reason,
        label: "Check heating settings",
        tab: "equipment",
        tone: "warning",
      };
    return {
      title: l.observed ? "Heating" : "Idle",
      detail: "",
      label: "Thermostat controls",
      controls: true,
      tone: "good",
    };
  }
  overview() {
    const entry = this.entry;
    const live = this.live();
    const status = this.operatingStatus();
    const unit = escapeHTML(this.data.unit);
    const hold = Number.isFinite(live.manual_until) && live.manual_until > 0
      ? "Hold until " + new Intl.DateTimeFormat(this._hass.locale?.language, {
        timeZone: this._hass.config?.time_zone, hour: "numeric", minute: "2-digit",
      }).format(new Date(live.manual_until * 1000)) : live.target_origin || "";
    const needsAttention = entry.issues.filter(issue => issue.level !== "info" &&
      issue.title !== "Heater disconnected" && !(status.tab === "rooms" && status.tone === "error" && issue.tab === "rooms"));
    const next = this.draft.morning_enabled || entry.live.plans?.length || entry.live.morning_plan;
    const readings = entry.config.rooms.map(room => {
      const current = entry.rooms.find(row => row.id === room.id);
      return `<div class="plan row between"><span>${escapeHTML(room.name)}</span>
        <strong>${current?.temperature == null ? "Unavailable" : this.temp(current.temperature) + unit}${current?.active ? " · Following" : ""}</strong>
      </div>`;
    }).join("");
    const inputs = this.setupTiles().map(input =>
      `<div class="plan row between"><span>${input.name}</span><strong>${escapeHTML(input.value)}</strong></div>`
    ).join("");
    return this.heading(this.displayName()) + `
      <div class="start-grid">
        <section class="card now-card ${status.tone}" aria-label="Operating status">
          <div class="now-head"><h2>${escapeHTML(status.title)}</h2></div>
          <div class="now-readings" aria-label="Current comfort">
            <div class="now-reading"><span>Current</span><strong>${this.temp(live.temperature)}<small>${unit}</small></strong></div>
            <div class="now-reading"><span>Set to</span><strong>${this.temp(live.target)}<small>${unit}</small></strong></div>
          </div>
          <div class="now-following"><div><span>Following</span><b>${escapeHTML(live.source || "Unavailable")}</b></div>
            ${hold ? `<div><b>${escapeHTML(hold)}</b></div>` : ""}
          </div>
          <div class="now-action">${status.detail ? `<p>${escapeHTML(status.detail)}</p>` : ""}
            <button class="button ${status.controls ? "" : "primary"}" ${status.controls ? "data-controls" :
              `data-tab="${status.tab}"${status.tab === "equipment" ? ' data-open-section="heater-connection"' : ""}`}>${status.label} →</button>
          </div>
        </section>
        <div class="start-aside">
          ${needsAttention.length ? `<section class="card small-panel"><div class="cardhead"><h2>Needs attention</h2></div>
            ${needsAttention.map(issue => `<button class="tap-row" data-tab="${issue.tab}" ${issue.title.startsWith("Outdoor") ? 'data-open-section="outdoor-input"' : ""}>
              <span class="task-copy"><strong>${escapeHTML(issue.title)}</strong></span>${icon("chevron-right")}</button>`).join("")}
          </section>` : ""}
          ${next ? `<section class="card small-panel"><div class="cardhead"><h2>Next warm-up</h2><button class="button quiet" data-tab="schedules">Schedules</button></div>${this.planPreview()}</section>` : ""}
          ${this.sectionLink("learning", "Learning status", "PID, outdoor and solar", "chart-line")}
          <details class="scannable disclosure" data-disclosure="overview-sensors">
            <summary><span>Room readings &amp; inputs</span><span class="summary-value">${entry.config.rooms.length} ${entry.config.rooms.length === 1 ? "room" : "rooms"}</span></summary>
            <div class="fold-body">${readings}<div class="divider"></div>${inputs}</div>
          </details>
        </div>
      </div>
      <details data-disclosure="overview-diagnostics" class="scannable disclosure diagnostics">
        <summary><span>Heating &amp; learning details</span><span class="summary-value">${live.demand ?? 0}% demand</span></summary>
        <div class="fold-body">
          <div class="detail-grid">
            <div><span class="label">Heat demand</span><strong>${live.demand ?? 0}%</strong></div>
            <div><span class="label">Observed heater</span><strong>${live.observed == null ? "Unavailable" : live.observed ? "On" : "Off"}</strong></div>
            <div><span class="label">Outdoor compensation</span><strong>${escapeHTML(entry.live.outdoor_compensation?.status || "Waiting for model")}</strong></div>
            <div><span class="label">Control reason</span><strong>${escapeHTML(live.reason)}</strong></div>
          </div>
          <p class="hint">Demand is the requested share of the heating cycle.</p>
          ${entry.rooms.map(room => `<p class="state-note"><strong>${escapeHTML(entry.config.rooms.find(row => row.id === room.id)?.name || "Room")}</strong> · ${escapeHTML(this.learningMessage(room))}</p>`).join("")}
        </div>
      </details>`;
  }
  minutes(label, path, hint = "", min = 0.5, max = 60) {
    return `<label class="field"><span>${label}</span><input class="input" data-field="${path}" data-scale="60" type="number" value="${Number(this.value(path)) / 60}" min="${min}" max="${max}" step="0.5">${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;
  }
  occupancyWindow() {
    return this.data.occupancy_windows?.[this.draft.reaction_time]||{fast:10,medium:30,slow:60}[this.draft.reaction_time]||30;
  }
  occupancyMinimumNote() {
    const minutes=Number(this.draft.minimum_occupancy_minutes??5),window=this.occupancyWindow();
    return minutes===0?'Any positive occupancy history can qualify for Auto.':`${minutes} minutes of sensor-on time in the last ${window} minutes (${Number((minutes/window*100).toFixed(1))}%). Short detections add together.`;
  }
  rooms() {
    const rooms = this.draft.rooms.map((room, index) => {
      const live = this.entry.rooms.find(row => row.id === room.id);
      const health = this.roomHealth(room);
      const temperature = health.ok && live?.temperature != null ? this.temp(live.temperature) + this.data.unit : "";
      return `<details class="scannable disclosure room-editor" data-disclosure="edit-room:${escapeHTML(room.id)}" ${room.temperature_sensors.length ? "" : "open"}>
        <summary><span><strong data-room-title="${index}">${escapeHTML(room.name || "New room")}</strong><small class="muted" data-room-activity="${index}">${live?.active ? "Following" : ""}</small></span>
          <span class="summary-value room-temperature ${temperature ? "" : "warning"}" data-room-reading="${index}">${escapeHTML(temperature || (room.temperature_sensors.length ? "Sensor unavailable" : "Add temperature"))}</span>
        </summary>
        <div class="fold-body">
          ${this.field("Room name", `rooms.${index}.name`)}
          <div class="space">${this.picker("Temperature sensors", `rooms.${index}.temperature_sensors`, "temperature", true, "", "Required")}</div>
          <div class="space" data-calculation="${index}" ${room.temperature_sensors.length < 2 ? "hidden" : ""}>
            ${this.select("Temperature calculation", `rooms.${index}.temperature_calculation`,
              {adaptive:"Adaptive", average:"Average", median:"Median"})}
            <p class="hint" data-blend-note="${index}"></p>
          </div>
          <div class="space">${this.picker("Occupancy sensors", `rooms.${index}.occupancy_sensors`, "binary_sensor", true, "Lets Auto follow this room.", "Optional")}</div>
          <details class="room-options" data-disclosure="room-options:${escapeHTML(room.id)}">
            <summary>Room options</summary>
            ${this.select("PID tuning", `rooms.${index}.tuning_mode`, { auto: "Automatic", manual: "Manual" })}
            ${room.tuning_mode === "manual" ? this.gains(`rooms.${index}.`) : ""}
            <button class="button danger quiet" data-remove-room="${index}" aria-label="Remove ${escapeHTML(room.name || "room")}">Remove room</button>
          </details>
        </div>
      </details>`;
    }).join("");
    const behavior = `<div class="field"><span>Reaction speed</span><div class="segments">${[
      ["fast", "Fast", "10 min"],
      ["medium", "Medium", "30 min"],
      ["slow", "Slow", "60 min"],
    ].map(([id, label, window]) => `<button data-reaction="${id}" aria-pressed="${this.draft.reaction_time === id}">
        <strong>${label}</strong><small>${window}</small></button>`).join("")}</div></div>
      <div class="space">${this.number("Minimum occupied time (minutes)", "minimum_occupancy_minutes", "", `min="0" max="${this.occupancyWindow()}" step="0.5"`)}
        <p class="hint" data-occupancy-minimum-note>${this.occupancyMinimumNote()}</p>
      </div>
      <div class="space">${this.number("Group similarly occupied rooms (%)", "occupancy_margin", "Rooms with similar occupancy are averaged.", 'min="0" max="100"')}</div>`;
    const reaction = {fast: "Fast", medium: "Medium", slow: "Slow"}[this.draft.reaction_time];
    return this.heading("Rooms", "", '<button class="button primary" data-add-room>+ Add room</button>') +
      `<div class="room-list">${rooms}${this.fold("Room behavior", `${reaction} · ${this.draft.minimum_occupancy_minutes ?? 5} min minimum`, "room-behavior", behavior)}</div>`;
  }
  updateRoomSummaries() {
    if (this.tab !== "rooms" || !this.draft?.rooms) return;
    this.draft.rooms.forEach((room, index) => {
      const title = this.shadowRoot.querySelector(`[data-room-title="${index}"]`);
      const reading = this.shadowRoot.querySelector(`[data-room-reading="${index}"]`);
      const activity = this.shadowRoot.querySelector(`[data-room-activity="${index}"]`);
      const live = this.entry.rooms.find(row => row.id === room.id);
      const calculation = this.shadowRoot.querySelector(`[data-calculation="${index}"]`);
      if (calculation) {
        calculation.hidden = room.temperature_sensors.length < 2;
        const info = live?.temperature_input;
        const method = room.temperature_calculation || "adaptive";
        const hint = {adaptive:room.temperature_sensors.length === 2
          ? "Both sensors count equally. Faster readings help track changes."
          : "Tracks changes around the middle reading and smooths delayed updates.",
          average:"Gives each available reading equal weight.",median:"Uses the middle reading to limit outliers."};
        const notes = [hint[method]];
        if (info?.method === method && !this.dirty) {
          if (info.available < info.configured) notes.push(`${info.available} of ${info.configured} reporting.`);
          if (info.available > 1 && Number.isFinite(info.spread_c) && Number.isFinite(info.reference_c)) {
            const scale = this.data.unit === "°F" ? 1.8 : 1;
            const reference = info.reference_c * scale + (scale === 1 ? 0 : 32);
            const label = info.available === 2 || method === "average" ? "Mean" : "Median";
            notes.push(`${label} ${this.temp(reference)}${this.data.unit} · Spread ${this.temp(info.spread_c * scale)}${this.data.unit}`);
          }
          if (info.trend_sensor) {
            const sensor = this.data.entities.find(s => s.entity_id === info.trend_sensor);
            notes.push("Trend from " + (sensor?.name || info.trend_sensor) + ".");
          }
        }
        calculation.querySelector("[data-blend-note]").textContent = notes.join(" ");
      }
      if (title) title.textContent = room.name || "New room";
      if (reading) {
        const health = this.roomHealth(room);
        const temperature = health.ok && live?.temperature != null ? this.temp(live.temperature) + this.data.unit : "";
        reading.textContent = temperature || (room.temperature_sensors.length ? health.ok ? "Connected" : "Sensor unavailable" : "Add temperature");
        reading.classList.toggle("warning", !health.ok);
      }
      if (activity) activity.textContent = live?.active ? "Following" : "";
    });
  }
  externalSchedules() {
    const schedules = this.entry.external_schedules || [];
    if (!schedules.length) return "";
    const names = {mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday",
      fri: "Friday", sat: "Saturday", sun: "Sunday"};
    const sharedDays = [...new Set(schedules.flatMap((schedule, index) =>
      schedules.slice(index + 1).flatMap(other => schedule.days.filter(day => other.days.includes(day)))))];
    const rows = schedules.map(schedule => `<div class="plan">
      <strong>${escapeHTML(schedule.name)}</strong>
      <span class="muted">${escapeHTML(schedule.days.map(day => names[day] || day).join(", "))}</span>
      ${schedule.ready_by ? '<span class="state-note">Ready by scheduled Comfort</span>' : ''}
      <span class="state-note">${escapeHTML(schedule.timeslots.join(" / "))}</span>
    </div>`).join("");
    return this.fold("Scheduler", `${schedules.length} connected`,
      "external-schedules", (sharedDays.length ? `<p class="notice warning">Multiple schedules on ${escapeHTML(sharedDays.map(day => names[day] || day).join(", "))}.</p>` : "") + rows);
  }
  morningCard() {
    const enabled = this.draft.morning_enabled;
    const ready = enabled && this.draft.alarm_sensors.length;
    const controls = this.toggle("Use phone alarms", "morning_enabled",
      "Aim to reach the wake-up temperature by the next alarm.") + (enabled ? `
      ${this.picker("Next-alarm sensors", "alarm_sensors", "timestamp", true, "", "Required")}
      <div class="fields space">${this.number(`Wake-up temperature (${this.data.unit})`, "morning_target")}</div>
      <details data-disclosure="morning-window"><summary>Alarm filtering &amp; people</summary>
        <div class="fields">${this.field("Earliest alarm", "alarm_window_start", "time")}
          ${this.field("Latest alarm", "alarm_window_end", "time")}
          ${this.number("Morning hold (minutes)", "morning_duration")}</div>
        ${this.draft.alarm_sensors.map(entity => `<div class="space">${this.picker(
          "Person for " + escapeHTML(this.data.entities.find(row => row.entity_id === entity)?.name || entity),
          `alarm_owners.${entity}`, "person", false, "Use the alarm when this person is home.", "Optional")}</div>`).join("")}
      </details>` : "");
    return this.fold("Phone alarm warm-up", ready ? "On" : enabled ? "Choose alarm" : "Off",
      "phone-alarm", controls, {open: enabled && !ready, warning: enabled && !ready});
  }
  schedules() {
    const entries = this.draft.schedules.map((schedule, index) => {
      const details = `${this.field("Schedule name", `schedules.${index}.name`)}
        <div class="space">${this.picker("Schedule helper", `schedules.${index}.entity_id`, "schedule", false, "", "Required")}</div>
        ${schedule.weekly && !schedule.entity_id ? '<p class="hint">Existing schedule times are preserved until you choose a helper.</p>' : ""}
        <div class="fields space">${this.number(`Target (${this.data.unit})`, `schedules.${index}.target`)}
          ${this.select("Rooms", `schedules.${index}.source`, this.sources())}</div>
        ${this.toggle("Ready when the block starts", `schedules.${index}.preheat`)}
        <details data-disclosure="schedule-options:${escapeHTML(schedule.id)}"><summary>Schedule options</summary>
          <div class="fields">${this.number("Priority", `schedules.${index}.priority`, "Higher wins when schedules overlap.", 'min="0" max="100"')}
            ${this.select("Schedule block units", `schedules.${index}.data_temperature_unit`, {"°C": "Celsius", "°F": "Fahrenheit"})}</div>
          <button class="button quiet danger" data-remove-schedule="${index}">Remove schedule</button>
        </details>`;
      return this.fold(schedule.name || "New schedule", this.temp(schedule.target) + this.data.unit,
        `schedule:${schedule.id}`, details, {open: !schedule.name || !schedule.entity_id});
    }).join("");
    const add = '<button class="button" data-add-schedule>+ Connect schedule</button>';
    const weekly = `<div class="schedule-list">${entries}</div><div class="row wrap space">${add}
      <a class="help-link" href="/config/helpers">Manage schedule helpers</a></div>`;
    return this.heading("Schedules") + `<div class="settings-list">
      <section class="card small-panel"><div class="cardhead"><h2>Next warm-up</h2></div><div data-plan-preview>${this.planPreview()}</div></section>
      ${this.morningCard()}
      ${this.fold("Weekly schedules", this.draft.schedules.length ? `${this.draft.schedules.length} connected` : "Optional", "weekly-schedules", weekly)}
      ${this.externalSchedules()}
      ${this.fold("Warm-up settings", "", "warmup-limits", `<div class="fields">
        <div>${this.select("Rooms to prepare", "morning_source", this.sources())}
          <p class="hint">For phone alarms and Scheduler Comfort events.</p></div>
        ${this.number("Maximum preheat (minutes)", "max_preheat_minutes", "", 'min="15" max="480"')}
        ${this.number(`Fallback warm-up rate (${this.data.unit}/hour)`, "fallback_heat_rate", "Used while the thermostat learns.")}</div>`)}
    </div>`;
  }
  equipment() {
    const heater = this.inputHealth(this.draft.heater, "switch");
    const outdoor = this.inputHealth(this.draft.outdoor_sensor);
    const outdoorValue = this.entry.live.outdoor;
    const outdoorStatus = !outdoor.total ? "Optional" : !outdoor.ok || outdoorValue == null
      ? "Unavailable" : this.temp(outdoorValue) + this.data.unit;
    const home = this.inputHealth(this.draft.home_sensor, "presence");
    const link = (label, path, kind, hint = "", requirement = "") =>
      this.picker(label, path, kind, false, hint, requirement);
    return this.backLink("settings", "Settings") + this.heading("Heating") + `<div class="connection-list">
      ${this.fold("Heater control", heater.ok ? this.draft.shadow ? "Observation mode" : "Connected" : "Offline", "heater-connection",
        link("Heater relay", "heater", "switch", "", "Required") +
        (!heater.ok ? '<p class="notice warning">The relay needs to report On or Off before heating can run.</p>' : "") +
        this.toggle("Observation only (Shadow mode)", "shadow", "Monitor temperatures while another thermostat controls the heater."),
        {open: !heater.ok, warning: !heater.ok})}
      ${this.fold("Outdoor temperature", outdoorStatus, "outdoor-input",
        link("Outdoor temperature", "outdoor_sensor", "temperature", "Used to learn heat loss and warm-up time."),
        {warning: outdoorStatus === "Unavailable"})}
      ${this.fold("Home presence", home.ok ? "Connected" : home.total ? "Unavailable" : "Optional", "presence-input",
        link("Home presence sensor", "home_sensor", "presence") +
        `<div class="space">${this.number("Away delay (minutes)", "away_delay_minutes", "Wait after everyone leaves.", 'min="0" max="180"')}</div>`)}
      ${this.heatSourceSettings()}
      ${this.fold("Protection & cycling", `${this.draft.min_on_seconds / 60} min minimum on`, "protection",
        `<div class="fields">
          ${this.minutes("Minimum on time (minutes)", "min_on_seconds")}
          ${this.minutes("Minimum off time (minutes)", "min_off_seconds")}
          ${this.minutes("Heating cycle (minutes)", "pwm_seconds", "Includes the minimum on and off times.", 2, 120)}
          ${this.number(`Room protection buffer (${this.data.unit})`, "room_buffer", "Amount above or below target before room protection applies.", 'min="0"')}
          ${this.number(`Absolute temperature limit (${this.data.unit})`, "max_temperature", "Heating safety cutoff.")}
        </div>`)}
      ${this.fold("Temperature signal timeout", `${this.draft.sensor_timeout_minutes} min`, "advanced-settings",
        this.number("Temperature timeout (minutes)", "sensor_timeout_minutes", "Exclude temperature sensors after this time without a report.", 'min="5" max="1440"'))}
      ${this.fold("Thermostat name", this.displayName(this.draft.name), "identity", this.field("Thermostat name", "name"))}
    </div>`;
  }
  heatSourceSettings() {
    if (!Array.isArray(this.draft.heat_sources)) return "";
    const sources = this.draft.heat_sources;
    const editors = sources.map((source, index) => {
      const rooms = this.draft.rooms.map(room =>
        `<label class="row"><input type="checkbox" data-heat-room="${index}" value="${escapeHTML(room.id)}"${source.rooms.includes(room.id) ? " checked" : ""}>${escapeHTML(room.name || "Unnamed room")}</label>`
      ).join("");
      return `<section class="space" aria-label="Heat source ${index + 1}">
        ${this.picker("Activity or power", `heat_sources.${index}.entity_id`, "heat_source", false, "", "Required")}
        <details data-disclosure="heat-source-rooms:${index}"><summary>Affected rooms · ${source.rooms.length || "All"}</summary>
          <p class="hint">Leave the list clear to include every room.</p>${rooms}
        </details>
        <p class="state-note" data-heat-source-status="${index}"></p>
        <button class="button quiet danger" data-remove-heat-source="${index}">Remove source</button></section>`;
    }).join("");
    const body = `<p class="hint">Use an on/off entity or power sensor to measure heat from shared equipment, fireplaces or appliances.</p>
      <p class="state-note" data-other-heat-credit></p>${editors}
      <button class="button space" data-add-heat-source ${sources.length >= 6 ? "disabled" : ""}>+ Add heat source</button>`;
    return this.fold("Other heat sources", sources.length ? `${sources.length} connected` : "Optional", "heat-sources", body);
  }
  updateHeatSources() {
    if (this.tab !== "equipment" || !this.entry || !this.draft?.heat_sources) return;
    const live = this.entry.live.heat_sources || {};
    const credit = this.shadowRoot.querySelector("[data-other-heat-credit]");
    if (credit) credit.textContent = live.baseline_reduction_percent > 0
      ? `Other heat is reducing baseline demand by ${live.baseline_reduction_percent}%.` : "";
    for (const node of this.shadowRoot.querySelectorAll("[data-heat-source-status]")) {
      const source = this.draft.heat_sources[Number(node.dataset.heatSourceStatus)];
      const reading = live.sources?.find(row => row.entity_id === source.entity_id);
      node.textContent = !source.entity_id ? "" : !reading ? "Learning begins after saving."
        : reading.status + " · " + (reading.rooms.some(room => room.applied) ? "Compensation ready"
          : reading.rooms.some(room => room.validated) ? "Heat gain validated · waiting for zone model"
          : "Collecting observations");
    }
  }
  advanced() {
    const guestOptions = this.draft.rooms.filter(r => r.id !== this.draft.sleep_room);
    const guest = this.draft.rooms.length > 1 && "guest_mode" in this.draft
      ? this.fold("Guest mode", this.draft.guest_mode ? "On during Sleep" : "Off", "guest-mode",
          this.draft.sleep_room
            ? this.select("Guest room", "guest_room", {"": "Choose a room", ...Object.fromEntries(
                guestOptions.map(r => [r.id, r.name || "Unnamed room"]))}) +
              (this.draft.guest_room ? this.toggle("Guest mode", "guest_mode",
                "During Sleep, use the average of both bedrooms even without motion.") : "")
            : '<p class="hint">Choose a Sleep room under Holds &amp; Sleep room first.</p>')
      : "";
    const presetTemps = ["comfort", "away", "sleep", "boost"].map(preset =>
      `<div class="preset-tile">${this.number(`${preset[0].toUpperCase() + preset.slice(1)} (${this.data.unit})`, `${preset}_temperature`)}</div>`
    ).join("");
    const holds = `<div class="fields">
      ${this.number("Manual hold duration (minutes)", "manual_hold_minutes", "Applies to dial changes and preset selections while away.", 'min="1" max="1440"')}
      ${this.number("At-home Boost duration (minutes)", "boost_minutes", "", 'min="1" max="240"')}
      ${this.select("Sleep room", "sleep_room", {"": "Use thermostat source", ...Object.fromEntries(this.draft.rooms.map(room => [room.id, room.name]))})}
    </div>`;
    const tuning = this.select("Average PID tuning", "average_tuning_mode", {auto: "Automatic", manual: "Manual"}) +
      (this.draft.average_tuning_mode === "manual" ? this.gains("average_") : "") +
      '<button class="button quiet" data-tab="learning">Learning status</button>';
    return this.backLink("settings", "Settings") + this.heading("Presets") + `<div class="settings-list">
      <section class="card small-panel"><div class="cardhead"><h2>Temperature presets</h2></div>
        <div class="preset-grid">${presetTemps}</div></section>
      ${this.fold("Holds & Sleep room", `${this.draft.manual_hold_minutes} min hold`, "preset-behavior", holds)}
      ${guest}
      ${this.fold("PID tuning & learning", this.draft.average_tuning_mode === "manual" ? "Manual" : "Automatic",
        "pid-learning", tuning, {open: this.draft.average_tuning_mode === "manual"})}
    </div>`;
  }
  planPreview() {
    const morningDirty=["morning_enabled","morning_source","morning_target","morning_duration","alarm_sensors","alarm_owners","alarm_window_start","alarm_window_end","max_preheat_minutes","fallback_heat_rate"]
      .some(key=>JSON.stringify(this.draft[key])!==JSON.stringify(this.entry.config[key]));
    const plans=[...(this.entry.live.plans||[])];
    const morning=this.entry.live.morning_plan;
    if(morning&&!plans.some(p=>p.binding_id==='morning_alarm'))plans.push(morning);
    const draftPreview=morningDirty?`<div class="plan"><strong>Morning warm-up · ${this.draft.morning_enabled?'After saving':'Disabled after saving'}</strong>${this.draft.morning_enabled?`<span class="muted">${escapeHTML(this.sourceName(this.draft.morning_source))} · ${this.temp(this.draft.morning_target)}${this.data.unit}</span><span class="state-note">Save to calculate the heating start.</span>`:''}</div>`:'';
    if(morningDirty)for(let i=plans.length-1;i>=0;i--)if(plans[i].binding_id==='morning_alarm')plans.splice(i,1);
    if(!plans.length)return draftPreview||`<span class="muted">${this.draft.morning_enabled?'Waiting for a valid wake-up alarm.':'No upcoming comfort deadline.'}</span>`;
    const time=value=>new Date(value*1000).toLocaleString(this._hass.locale?.language,{weekday:'short',hour:'numeric',minute:'2-digit',timeZone:this._hass.config?.time_zone});
    const paused={off:'Heating is off',shadow:'Shadow mode · no heater control',manual_hold:'Paused during a hold',away:'Paused while Away',boost:'Paused by Boost',overridden:'Another schedule has priority',unavailable:'Waiting for temperature',starts_at_deadline:'Target changes at the scheduled time'};
    return draftPreview+plans.sort((a,b)=>a.start-b.start).slice(0,5).map(p=>{
      const state=p.binding_id==='morning_alarm'&&morning?morning:p;
      const ready=state.heat_needed===false;
      const start=state.estimated_start;
      const waiting=state.status==='waiting_for_sensors';
      const detail=waiting?'Waiting for '+(state.waiting_for?.join(', ')||'temperature sensors'):
        paused[state.status]||(ready?'At target now':Number.isFinite(start)?`Heating starts ≈ ${time(start)}`:'Start estimate pending');
      const scheduled=state.status==='starts_at_deadline';
      return `<div class="plan row between"><div><strong>${escapeHTML(p.name)}</strong><span class="muted">${escapeHTML(this.sourceName(p.source))} · ${this.temp(this.data.unit==='°F'?p.target*1.8+32:p.target)}${this.data.unit}</span><p class="state-note">${escapeHTML(detail)}</p></div><div class="right"><span class="label">${scheduled?'Starts at':'Ready by'}</span><strong>${time(p.start)}</strong>${scheduled||waiting?'':`<span class="muted">${ready?'No heat needed now':p.confidence==='learned'?'Learned estimate':'Learning estimate'}</span>`}</div></div>`;
    }).join('');
  }
  sourceName(id) {
    return (
      this.draft.rooms?.find((r) => r.id === id)?.name ||
      { Auto: "Occupied rooms", Average: "Average of all rooms" }[id] ||
      id
    );
  }
  field(label, path, type = "text", hint = "", attrs = "") {
    const value = this.value(path);
    return `<label class="field"><span>${label}</span><input class="input" data-field="${path}" type="${type}" value="${escapeHTML(value)}" ${attrs}>${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;
  }
  number(label, path, hint = "", attrs = "") {
    return this.field(label, path, "number", hint, `step="any" ${attrs}`);
  }
  select(label, path, choices, hint = "") {
    return `<label class="field"><span>${label}</span><select data-field="${path}">${Object.entries(choices)
      .map(
        ([v, n]) =>
          `<option value="${escapeHTML(v)}" ${String(this.value(path)) === v ? "selected" : ""}>${escapeHTML(n)}</option>`,
      )
      .join("")}</select>${hint ? `<span class="hint">${hint}</span>` : ""}</label>`;
  }
  toggle(label, path, hint = "") {
    return `<label class="toggle"><span><strong>${label}</strong>${hint ? `<span class="hint">${hint}</span>` : ""}</span><input type="checkbox" role="switch" aria-label="${label}" data-field="${path}" ${this.value(path) ? "checked" : ""}></label>`;
  }
  learningMessage(room) {
    const text=room.learning||'Collecting observations';
    return room.learned&&text.startsWith('Rejected:') ? 'Previous model retained · latest update did not pass validation; learning continues' : text;
  }
  solarLights(room,i) {
    if(!this.entry.config.rooms.some(r=>Object.hasOwn(r,'solar_lights_mode')))
      return '<p class="notice">Restart Home Assistant to activate selectable room lights.</p>';
    const mode=room.solar_lights_mode||'auto';
    return '<div class="space">'+this.select('Lights that affect this sensor','rooms.'+i+'.solar_lights_mode',
      {auto:'Detect lights in the HA area',selected:'Choose lights'},'Only lights that change this sensor’s lux reading should pause sunlight learning.')+
      (mode==='selected'?'<div class="space">'+this.picker('Affecting lights · '+room.name,'rooms.'+i+'.solar_lights','light',true,
        'Leave grow lights, decorative lights and indicator LEDs out if this sensor does not see them. An empty list means no artificial-light blocker.','Optional')+'</div>':'<p class="hint">Uses the light sensor’s Home Assistant area. Choose lights to exclude unrelated devices.</p>')+'</div>';
  }
  solarReporting(index) {
    if (!this.entry.config.rooms.some(room => Object.hasOwn(room, "solar_sensor_reporting"))) return "";
    return this.select("Light sensor reporting", `rooms.${index}.solar_sensor_reporting`,
      { periodic: "Regular updates", on_change: "Only when lux changes (sleepy sensor)" },
      "Change-only readings stay usable for up to 24 hours while the sensor is available.");
  }
  solar() {
    const back = this.backLink("settings", "Settings");
    if (!Object.hasOwn(this.entry.config, "solar_enabled"))
      return back + this.heading("Solar gain") + '<section class="card"><h2>Restart Home Assistant to activate Solar gain</h2></section>';
    const enabled = this.draft.solar_enabled;
    const rooms = this.draft.rooms.map((room, index) => {
      const title = `<span>${escapeHTML(room.name)}</span><span class="summary-value" data-solar-gain="${escapeHTML(room.id)}"></span>`;
      return `<details data-disclosure="solar-room:${escapeHTML(room.id)}" class="scannable disclosure">
        <summary>${title}</summary><div class="fold-body">
          ${this.picker("Light sensor · " + escapeHTML(room.name), `rooms.${index}.solar_sensor`, "illuminance",
            false, "Choose a sensor that sees daylight.", "Optional")}
          <details data-disclosure="solar-input-options:${escapeHTML(room.id)}"><summary>Reporting &amp; room lights</summary>
            ${this.solarReporting(index)}${this.solarLights(room, index)}
          </details>
          <p class="state-note" data-solar-status="${escapeHTML(room.id)}"></p>
          <small class="hint" data-solar-model="${escapeHTML(room.id)}"></small>
        </div>
      </details>`;
    }).join("");
    return back + this.heading("Solar gain") + `<div class="settings-list">
      <section class="card small-panel">
        ${this.toggle("Enable solar gain", "solar_enabled", "Use measured daylight to account for warmth from the sun.")}
        ${enabled ? '<p class="state-note" data-solar-weather></p>' : ""}
      </section>
      ${this.fold("Weather forecast", this.draft.solar_weather_entity ? "Connected" : "Choose source", "solar-weather", this.picker(
        "Hourly weather forecast", "solar_weather_entity", "weather", false, "Choose a provider with hourly forecasts.", "Required when enabled"),
        {open: enabled && !this.draft.solar_weather_entity, warning: enabled && !this.draft.solar_weather_entity})}
      <section aria-label="Room light sensors" class="room-list">${rooms}</section>
      ${this.fold("How sunlight is credited", "", "solar-learning",
        '<p>Comfort Sense checks for daylight, a sunny forecast and a rise in room light. It uses validated solar gain to reduce heat demand.</p>')}
    </div>`;
  }
  updateSolar() {
    if(this.tab!=='solar'||!this.entry)return;
    const live=this.entry.live.solar||{enabled:!!this.entry.config.solar_enabled,status:this.entry.config.solar_enabled?'Waiting for observations':'Disabled',rooms:this.entry.config.rooms.map(r=>({id:r.id,sensor:r.solar_sensor,status:this.entry.config.solar_enabled?'Waiting for observations':'Disabled',model_validated:false}))};
    const weather=this.shadowRoot.querySelector('[data-solar-weather]');if(weather)weather.textContent=live.status||'Waiting for observations';
    const draft=this.shadowRoot.querySelector('[data-solar-draft]');if(draft)draft.hidden=!this.dirty;
    const count=this.shadowRoot.querySelector('[data-solar-room-count]');if(count)count.textContent=this.draft.rooms.filter(r=>r.solar_sensor).length+' of '+this.draft.rooms.length+' rooms have a light sensor';
    for(const room of live.rooms||[]){
      const nodes=[...this.shadowRoot.querySelectorAll('[data-solar-status]')];
      const status=nodes.find(n=>n.dataset.solarStatus===room.id);if(status)status.textContent=room.status;
      const gain=[...this.shadowRoot.querySelectorAll('[data-solar-gain]')].find(n=>n.dataset.solarGain===room.id);
      if(gain){gain.textContent=!live.enabled?'Off':!room.sensor?'Not used':room.model_validated?('+'+(room.gain_c_per_hour*(this.data.unit==='°F'?1.8:1)).toFixed(1)+this.data.unit+'/h'):'Collecting';gain.classList.toggle('good',live.enabled&&room.model_validated);}
      const model=[...this.shadowRoot.querySelectorAll('[data-solar-model]')].find(n=>n.dataset.solarModel===room.id);
      if(model)model.textContent=!live.enabled?'Solar gain is off for this thermostat':!room.sensor?'Uses ordinary thermal control':room.model_validated?'Validated solar model':'No solar reduction until a model is independently validated';
    }
  }
  picker(label, path, kind, multiple = false, hint = "", requirement = "") {
    const id = `picker-${this.pick++}`;
    this.pickers.push({ id, path, kind, multiple, label, timeZone: this._hass?.config?.time_zone });
    return `<div class="field"><div class="field-head"><label id="${id}-label">${label}</label>${requirement ? `<span class="requirement">${requirement}</span>` : ""}</div><sense-entity-picker id="${id}" aria-labelledby="${id}-label"></sense-entity-picker>${hint ? `<span class="hint">${hint}</span>` : ""}</div>`;
  }
  pickerEntities(kind) {
    return kind === "heat_source"
      ? this.data.entities.filter(entity => entity.entity_id !== this.draft.heater)
      : this.data.entities;
  }
  sources(blank = false) {
    return {
      ...(blank ? { "": "Whole-home average" } : {}),
      Auto: "Follow occupancy",
      Average: "Average of all rooms",
      ...Object.fromEntries(this.draft.rooms.map((r) => [r.id, r.name || "Unnamed room"])),
    };
  }
  gains(prefix) {
    return `<div class="fields space">${this.number("Proportional · Kp", prefix + "kp", "", 'min="0" max="2"')}${this.number("Integral · Ki", prefix + "ki", "", 'min="0" max="0.001"')}${this.number("Derivative · Kd", prefix + "kd", "", 'min="0" max="3600"')}</div><span class="hint">Controller units: heat fraction per °C, per °C·second, and seconds per °C.</span>`;
  }
  value(path) {
    if (path.startsWith("alarm_owners.")) return this.draft.alarm_owners[path.slice(13)] || "";
    return path.split(".").reduce((v, k) => v?.[k], this.draft);
  }
  setValue(path, value) {
    if (path.startsWith("alarm_owners.")) {
      if (value) this.draft.alarm_owners[path.slice(13)] = value;
      else delete this.draft.alarm_owners[path.slice(13)];
    } else {
      const parts = path.split("."),
        key = parts.pop();
      let node = parts.reduce((v, k) => v[k], this.draft);
      node[key] = value;
    }
    if (path === "alarm_sensors")
      this.draft.alarm_owners = Object.fromEntries(
        Object.entries(this.draft.alarm_owners).filter(([k]) => value.includes(k)),
      );
    if (path === "sleep_room" && (!value || value === this.draft.guest_room))
      this.draft.guest_room = "";
    if ((path === "sleep_room" || path === "guest_room") && !this.draft.guest_room)
      this.draft.guest_mode = false;
    if (/^schedules\.\d+\.entity_id$/.test(path) && value) {
      delete this.draft.schedules[Number(path.split(".")[1])].weekly;
    }
    this.dirty = JSON.stringify(this.draft) !== JSON.stringify(this.base);
    this.updateTop();
    this.updateRoomSummaries();
  }
  updateTop() {
    const s = this.shadowRoot.querySelector("#save-state");
    if (s) s.textContent = this.saving ? "Saving…" : "Unsaved changes";
    const footer = this.shadowRoot.querySelector(".footer");
    if (footer) footer.hidden = !this.dirty && !this.saving;
    const content = this.shadowRoot.querySelector("#content");
    if (content) content.inert = !!this.saving;
    const thermostat = this.shadowRoot.querySelector("[data-thermostat]");
    if (thermostat) thermostat.disabled = !!this.saving;
    const occupancyNote=this.shadowRoot.querySelector('[data-occupancy-minimum-note]');
    if(occupancyNote)occupancyNote.textContent=this.occupancyMinimumNote();
    const preview=this.shadowRoot.querySelector('[data-plan-preview]');
    if(preview)preview.innerHTML=this.planPreview();
    const morningStatus=this.shadowRoot.querySelector('[data-morning-status]');
    if(morningStatus)morningStatus.textContent=this.entry.live.morning||'';
    this.shadowRoot
      .querySelectorAll("[data-review],[data-discard]")
      .forEach((b) => (b.disabled = !this.dirty || !!this.saving));
  }
  updateOverview() {
    if (this.pendingRender) return;
    this.pendingRender = requestAnimationFrame(() => {
      this.pendingRender = null;
      if (this.tab !== "overview" || !this.data) return;
      this.rememberView();
      this.pickers = [];
      this.shadowRoot.querySelector("#content")?.replaceChildren();
      const c = this.shadowRoot.querySelector("#content");
      if (c) c.innerHTML = this.overview();
      this.bindContent();
      this.restoreView(true);
    });
  }
  bind() {
    this.updateTop();
    this.updateSolar();
    this.updateHeatSources();
    this.shadowRoot
      .querySelector("[data-menu]")
      ?.addEventListener("click", () =>
        this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })),
      );
    this.shadowRoot.querySelector("[data-thermostat]")?.addEventListener("change", (e) => {
      if (this.dirty && !confirm("Discard unsaved changes to this thermostat?")) {
        e.target.value = this.entryId;
        return;
      }
      this.entryId = e.target.value;
      this.dirty = false;
      this.draft = clone(this.entry.config);
      this.base = clone(this.draft);
      this.baseRevision = this.entry.revision;
      this.error = "";
      this.render();
    });
    this.shadowRoot.querySelectorAll("header [data-tab]").forEach(button => {
      button.onclick = () => this.navigate(button.dataset.tab);
    });
    this.shadowRoot.querySelector("[data-reload]")?.addEventListener("click", () => {
      if (!this.dirty || confirm("Discard your draft and load the latest settings?")) {
        this.dirty = false;
        this.load();
      }
    });
    this.shadowRoot.querySelector("[data-discard]")?.addEventListener("click", () => {
      this.draft = clone(this.base);
      this.dirty = false;
      this.render();
      this.shadowRoot.querySelector("h1")?.focus({ preventScroll: true });
    });
    this.shadowRoot.querySelector("[data-review]")?.addEventListener("click", () => this.review());
    this.bindContent();
  }
  bindContent() {
    this.shadowRoot.querySelector("[data-controls]")?.addEventListener("click", () =>
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          detail: { entityId: this.entry.climate_entity },
          bubbles: true,
          composed: true,
        }),
      ),
    );
    this.shadowRoot.querySelectorAll("#content [data-tab]").forEach(button => {
      button.onclick = () => this.navigate(button.dataset.tab, button.dataset.openSection);
    });
    this.shadowRoot.querySelectorAll("[data-field]").forEach((input) => {
      const handler = () => {
        this.setValue(
          input.dataset.field,
          input.type === "checkbox"
            ? input.checked
            : input.type === "number"
              ? input.value === ""
                ? null
                : Number(input.value) * Number(input.dataset.scale || 1)
              : input.value,
        );
        if (input.type === "checkbox" || ["guest_room", "sleep_room"].includes(input.dataset.field) ||
            input.dataset.field.endsWith("tuning_mode") || input.dataset.field.endsWith("solar_lights_mode")) {
          const path = input.dataset.field;
          const checked = input.checked;
          this.render();
          if (path === "solar_enabled" && checked && !this.draft.solar_weather_entity)
            this.shadowRoot.querySelector('details[data-disclosure="solar-weather"]').open = true;
          this.shadowRoot.querySelector(`[data-field="${CSS.escape(path)}"]`)?.focus({ preventScroll: true });
        }
      };
      input.addEventListener(
        input.tagName === "INPUT" && !["checkbox"].includes(input.type) ? "input" : "change",
        handler,
      );
    });
    this.pickers.forEach(({ id, path, kind, multiple, label }) => {
      const el = this.shadowRoot.getElementById(id);
      el?.configure({
        entities: this.pickerEntities(kind),
        selected: this.value(path),
        kind,
        multiple,
        label,
        timeZone: this._hass?.config?.time_zone,
      });
      el?.addEventListener("selection-changed", (e) => {
        this.setValue(path, e.detail);
        if (path === "alarm_sensors") this.render();
        else { this.updateSolar(); this.updateHeatSources(); this.updateRoomSummaries(); }
      });
    });
    this.shadowRoot.querySelectorAll("[data-reaction]").forEach(
      (b) =>
        (b.onclick = () => {
          this.setValue("reaction_time", b.dataset.reaction);
          this.render();
        }),
    );
    this.shadowRoot.querySelector("[data-add-room]")?.addEventListener("click", () => {
      if (this.draft.rooms.length >= 20) {
        this.notice("Maximum 20 rooms");
        return;
      }
      const id = newId();
      this.draft.rooms.push({
        id,
        name: "",
        temperature_sensors: [],
        temperature_calculation: "adaptive",
        occupancy_sensors: [],
        tuning_mode: "auto",
        kp: 0.2,
        ki: 0.000035,
        kd: 0,
        target: this.base.comfort_temperature,
      });
      this.dirty = true;
      this.render();
      this.shadowRoot.querySelector(`details[data-disclosure="edit-room:${id}"] input`)?.focus();
    });
    this.shadowRoot.querySelectorAll("[data-remove-room]").forEach(
      (b) =>
        (b.onclick = () => {
          let i = Number(b.dataset.removeRoom),
            r = this.draft.rooms[i];
          if (!confirm(`Remove ${r.name || "this room"} and its schedule and heat source assignments?`))
            return;
          this.draft.rooms.splice(i, 1);
          this.draft.schedules = this.draft.schedules.filter((s) => s.source !== r.id);
          if (this.draft.heat_sources) this.draft.heat_sources = this.draft.heat_sources.flatMap(source => {
            if (!source.rooms.includes(r.id)) return [source];
            const rooms = source.rooms.filter(id => id !== r.id);
            return rooms.length ? [{...source, rooms}] : [];
          });
          if ([this.draft.sleep_room, this.draft.guest_room].includes(r.id)) {
            this.draft.guest_room = "";
            this.draft.guest_mode = false;
          }
          if (this.draft.sleep_room === r.id) this.draft.sleep_room = "";
          if (this.draft.morning_source === r.id) this.draft.morning_source = "Average";
          this.dirty = true;
          this.render();
        }),
    );
    this.shadowRoot.querySelector("[data-add-schedule]")?.addEventListener("click", () => {
      const id = newId();
      this.draft.schedules.push({
        id,
        name: "",
        entity_id: "",
        source: "Average",
        target: this.draft.comfort_temperature,
        preheat: true,
        priority: 0,
        data_temperature_unit: this.data.unit,
      });
      this.dirty = true;
      this.render();
      this.shadowRoot.querySelector(`details[data-disclosure="schedule:${id}"] input`)?.focus();
    });
    this.shadowRoot.querySelectorAll("[data-remove-schedule]").forEach(
      (b) =>
        (b.onclick = () => {
          this.draft.schedules.splice(Number(b.dataset.removeSchedule), 1);
          this.dirty = true;
          this.render();
        }),
    );
    this.shadowRoot.querySelector("[data-add-heat-source]")?.addEventListener("click", () => {
      this.setValue("heat_sources", [...this.draft.heat_sources, {entity_id: "", rooms: []}]);
      this.render();
    });
    this.shadowRoot.querySelectorAll("[data-remove-heat-source]").forEach(button => {
      button.onclick = () => {
        this.setValue("heat_sources", this.draft.heat_sources.filter((_, i) => i !== Number(button.dataset.removeHeatSource)));
        this.render();
      };
    });
    this.shadowRoot.querySelectorAll("[data-heat-room]").forEach(box => {
      box.onchange = () => {
        const index = Number(box.dataset.heatRoom);
        const rooms = [...this.shadowRoot.querySelectorAll(`[data-heat-room="${index}"]:checked`)].map(input => input.value);
        this.setValue(`heat_sources.${index}.rooms`, rooms);
        box.closest("details").querySelector("summary").textContent = `Affected rooms · ${rooms.length || "All"}`;
      };
    });
  }
  async review() {
    if (this.saving || !this.dirty) return;
    const active = !this.draft.shadow && (this.base.shadow || this.base.heater !== this.draft.heater);
    if (!active) {
      const error = this.shadowRoot.querySelector("#save-error-inline");
      error.hidden = true;
      try {
        await this.saveDraft();
      } catch (e) {
        error.hidden = false;
        error.textContent = e.message || "Could not save. Check the selected fields.";
        this.shadowRoot.querySelector("[data-review]")?.focus();
      }
      return;
    }
    const dialog = document.createElement("div");
    dialog.className = "review";
    dialog.innerHTML = `<section class="dialog" role="dialog" aria-modal="true" aria-label="Enable heater control">
      <h1>Enable heater control</h1>
      <p>Comfort Sense will take control of ${escapeHTML(this.entry.name)}’s selected heater relay.</p>
      <label class="row"><input type="checkbox" id="acknowledge">I have stopped other controllers of this relay.</label>
      <p class="hint">Select Heat on the thermostat after the equipment change.</p>
      <div class="errorbox" id="save-error" role="alert" hidden></div>
      <div class="row between space"><button class="button" data-cancel>Keep editing</button>
        <button class="button primary" data-save disabled>Enable &amp; save</button></div>
    </section>`;
    this.shadowRoot.append(dialog);
    const cancel = () => {
      if (this.saving) return;
      dialog.remove();
      this.shadowRoot.querySelector("[data-review]")?.focus();
    };
    const button = dialog.querySelector("[data-save]");
    const ack = dialog.querySelector("#acknowledge");
    dialog.querySelector("[data-cancel]").onclick = cancel;
    ack.onchange = () => (button.disabled = !ack.checked);
    dialog.onkeydown = event => {
      if (event.key === "Escape") cancel();
      if (event.key !== "Tab") return;
      const focusable = [...dialog.querySelectorAll("button:not(:disabled),input:not(:disabled)")];
      const first = focusable[0], last = focusable.at(-1);
      if (event.shiftKey && this.shadowRoot.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && this.shadowRoot.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    dialog.querySelector("[data-cancel]").focus();
    button.onclick = async () => {
      button.disabled = true;
      ack.disabled = true;
      button.textContent = "Saving…";
      try {
        await this.saveDraft(true);
      } catch (e) {
        const error = dialog.querySelector("#save-error");
        error.hidden = false;
        error.textContent = e.message || "Could not save. Check the selected fields.";
        ack.disabled = false;
        button.disabled = !ack.checked;
        button.textContent = "Enable & save";
      }
    };
  }
  async saveDraft(acknowledge = false) {
    this.saving = true;
    this.updateTop();
    try {
      await this._hass.callWS({
        type: "comfort_sense/save",
        entry_id: this.entry.entry_id,
        revision: this.baseRevision,
        unit: this.data.unit,
        config: clone(this.draft),
        acknowledge_active: acknowledge,
      });
      this.dirty = false;
      await new Promise(resolve => setTimeout(resolve, 1000));
      await this.load();
      this.shadowRoot.querySelector("h1")?.focus({ preventScroll: true });
      this.notice("Settings saved");
    } finally {
      this.saving = false;
      this.updateTop();
    }
  }
  notice(message) {
    const el = document.createElement("div");
    el.className = "toast";
    el.setAttribute("role", "status");
    el.textContent = message;
    this.shadowRoot.append(el);
    setTimeout(() => el.remove(), 4500);
  }
}
customElements.define("comfort-sense-panel", ComfortSensePanel);
