const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');

const definitions=new Map();
const context={
  setTimeout:(fn,ms)=>({fn,ms}),clearTimeout:timer=>{if(timer)timer.cancelled=true;},
  HTMLElement:class{attachShadow(){this.shadowRoot={};}dispatchEvent(event){this.lastEvent=event;}},
  customElements:{get:name=>definitions.get(name),define:(name,value)=>definitions.set(name,value)},
  window:{},console,CustomEvent:class{constructor(type,options){this.type=type;Object.assign(this,options);}}
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../custom_components/comfort_sense/frontend/comfort-sense-card.js'),'utf8'),context);
const Card=definitions.get('comfort-sense-dashboard');
function alarmFixture(){
  const card=new Card();
  card._hass={config:{time_zone:'America/New_York'},locale:{language:'en-US'}};
  const start=Date.parse('2026-12-06T11:00:03Z')/1000;
  const plan={binding_id:'morning_alarm',name:'Morning comfort',active:true,phase:'preheat',start,end:start+3600};
  const state={state:'heat',attributes:{preset_mode:'sleep',target_origin:'Morning comfort',
    rooms:{bedroom:{schedule:plan}},schedules:[plan]}};
  return {card,state,plan,start};
}
test('alarm preheating is visible even while the underlying preset remains Sleep',()=>{
  const {card,state,start}=alarmFixture();
  const context=card._alarmContext(state,(start-1800)*1000);
  assert.equal(context.label,'Alarm preheat');
  assert.match(context.detail,/^Ready by 6:00\s*AM$/);
  assert.equal(state.attributes.preset_mode,'sleep');
});
test('the morning comfort hold shows its end time and clears at expiry without a new reading',()=>{
  const {card,state,start}=alarmFixture();
  const context=card._alarmContext(state,start*1000);
  assert.equal(context.label,'Alarm comfort');
  assert.match(context.detail,/^Until 7:00\s*AM$/);
  assert.equal(card._alarmContext(state,(start+3600)*1000),null);
});
test('an upcoming, cancelled or displaced alarm does not claim to control the target',()=>{
  const {card,state,plan,start}=alarmFixture();
  plan.active=false;
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  plan.active=true;
  state.attributes.rooms.bedroom.schedule={binding_id:'weekly',active:true};
  assert.equal(card._alarmContext(state,(start-1800)*1000),null,'Top-level active candidates are not necessarily selected');
  state.attributes.rooms.bedroom.schedule={active:false};
  state.attributes.schedules=[];
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
});
test('Off, unavailable, manual, Away and Boost cannot display a stale alarm indicator',()=>{
  const {card,state,start}=alarmFixture();
  for(const mode of ['off','unknown','unavailable']){
    state.state=mode;assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  }
  state.state='heat';
  for(const preset of ['manual','away','boost']){
    state.attributes.preset_mode=preset;assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  }
  state.attributes.preset_mode='sleep';
  state.attributes.manual_hold_until=new Date((start+7200)*1000).toISOString();
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
});
test('alarm indication follows selected rooms and does not depend on fixed sensor IDs or room names',()=>{
  const {card,state,plan,start}=alarmFixture();
  delete state.attributes.rooms.bedroom;
  state.attributes.rooms.new_room={schedule:{...plan,entity_id:'sensor.another_phone'}};
  assert.equal(card._alarmContext(state,(start-1800)*1000).label,'Alarm preheat');
  state.attributes.rooms={};
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  delete state.attributes.rooms;
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  assert.equal(card._alarmContext(undefined,(start-1800)*1000),null);
});
test('startup shows missing temperatures without claiming alarm heat or a start time',()=>{
  const {card,state,plan,start}=alarmFixture();
  Object.assign(plan,{target:20,active:false,status:'waiting_for_sensors',source:'Average',
    waiting_for:['Study','Outdoor temperature'],estimated_start:null,reachable:false});
  const preview=card._morningPreview(state,(start-1800)*1000);
  assert.match(preview.detail,/Waiting for Study, Outdoor temperature$/);
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
});
test('invalid alarm deadlines fail closed',()=>{
  for(const value of [null,undefined,'unknown','bad',Infinity]){
    const {card,state,plan,start}=alarmFixture();
    plan.start=value;
    assert.equal(card._alarmContext(state,(start-1800)*1000),null);
  }
  const {card,state,plan,start}=alarmFixture();
  plan.end=plan.start;
  assert.equal(card._alarmContext(state,(start-1800)*1000),null);
});
test('every card variant includes the alarm icon and target context hooks',()=>{
  const {card}=alarmFixture();
  for(const variant of ['tablet','wall','summary']){
    card._config={variant,zones:[]};
    const markup=card._zoneMarkup({entity:'climate.test',name:'Zone'},0);
    assert.ok(markup.includes('data-alarm-icon="0" hidden'));
    assert.ok(markup.includes('data-target-label="0"'));
    assert.ok(markup.includes('data-target-box="0"'));
    assert.ok(markup.includes('data-alarm-preview="0"'));
  }
});
test('upcoming alarm shows its separate future target and estimated start',()=>{
  const {card,state,plan,start}=alarmFixture();
  plan.active=false;plan.source='Average';plan.target=20;plan.heat_needed=true;plan.estimated_start=start-1800;
  state.attributes.temperature_unit='°F';state.attributes.temperature=65;
  const preview=card._morningPreview(state,(start-7200)*1000);
  assert.match(preview.title,/Alarm/);assert.match(preview.detail,/Average of all rooms · 68°F · Starts ≈/);
  assert.equal(state.attributes.temperature,65);
  assert.equal(card._alarmContext(state,(start-7200)*1000),null);
});
test('a warm alarm room displays at-target status without promising heating',()=>{
  const {card,state,plan,start}=alarmFixture();
  plan.active=false;plan.target=20;plan.source='bedroom';plan.source_name='Bedroom';plan.heat_needed=false;plan.estimated_start=null;
  const preview=card._morningPreview(state,(start-3600)*1000);
  assert.match(preview.detail,/Bedroom.*At target now/);assert.doesNotMatch(preview.detail,/Starts|Start due/);
});
test('future alarm remains visible with an explicit pause reason, then disappears when removed',()=>{
  const {card,state,plan,start}=alarmFixture();
  plan.target=20;plan.source='Average';plan.active=false;state.attributes.morning_plan=plan;
  for(const [preset,phrase] of [['manual','manual hold'],['away','Away'],['boost','Boost']]){
    state.attributes.preset_mode=preset;
    assert.ok(card._morningPreview(state,(start-3600)*1000).detail.includes(phrase));
  }
  state.attributes.preset_mode='sleep';state.state='off';
  assert.match(card._morningPreview(state,(start-3600)*1000).detail,/Heating is off/);
  state.state='heat';state.attributes.shadow_mode=true;
  assert.match(card._morningPreview(state,(start-3600)*1000).detail,/Shadow mode/);
  state.attributes.morning_plan=null;state.attributes.schedules=[];
  assert.equal(card._morningPreview(state,(start-3600)*1000),null);
});
test('expired, malformed or unavailable previews fail closed',()=>{
  const {card,state,plan,start}=alarmFixture();plan.target=20;
  assert.equal(card._morningPreview(state,(start+3600)*1000),null);
  state.state='unavailable';assert.equal(card._morningPreview(state,(start-3600)*1000),null);
  state.state='heat';plan.start='unknown';assert.equal(card._morningPreview(state,(start-3600)*1000),null);
});
function fixture(){
  const card=new Card(),calls=[],messages=[];
  card._config={zones:[{entity:'climate.upstairs',source:'select.upstairs'}],cooling:[{entity:'climate.ac'}]};
  card._hass={states:{
    'climate.upstairs':{state:'heat',attributes:{temperature:70,min_temp:41,max_temp:80.6,temperature_unit:'°F',preset_mode:'comfort'}},
    'climate.ac':{state:'off',attributes:{temperature:72,min_temp:50,max_temp:86,temperature_unit:'°F'}}
  },callService:async(domain,service,data)=>calls.push({domain,service,data})};
  card._text=(selector,message)=>messages.push(message);
  card._update=()=>{};
  function click(action,extra={}){
    const button={disabled:false,dataset:{action,index:'0',ac:'0',...extra}};
    return card._click({target:{closest:()=>button}});
  }
  return {card,calls,messages,click};
}
test('temperature adjustment targets the correct climate without editing its preset',async()=>{
  const {card,calls,click}=fixture();
  await click('plus');
  assert.equal(JSON.stringify(calls[0]),JSON.stringify({domain:'climate',service:'set_temperature',data:{entity_id:'climate.upstairs',temperature:71}}));
  assert.equal(card._hass.states['climate.upstairs'].attributes.preset_mode,'comfort');
});
test('setpoint stays within thermostat limits and supports Celsius',async()=>{
  const {card,calls,click}=fixture();
  card._hass.states['climate.upstairs'].attributes.temperature=80.5;
  await click('plus');assert.equal(calls.at(-1).data.temperature,80.6);
  Object.assign(card._hass.states['climate.upstairs'].attributes,{temperature:20,temperature_unit:'°C',min_temp:5,max_temp:27});
  await click('minus');assert.equal(calls.at(-1).data.temperature,19.5);
});
function slowThermostat(){
  const f=fixture(),{card,calls}=f,zone=card._config.zones[0];
  const send=card._hass.callService;
  let release;
  card._hass.callService=(...args)=>{
    send(...args);
    if(calls.length===1)return new Promise(resolve=>{release=resolve;});
  };
  const pending=()=>card._pendingSetpoint(zone);
  function report(temperature,state='heat'){
    const previous=card._hass.states[zone.entity];
    card._hass.states[zone.entity]={state,attributes:{...previous.attributes,temperature}};
    return pending();
  }
  return {...f,release:()=>release(),report,pending};
}
test('rapid taps accumulate per thermostat and skip obsolete intermediate writes',async()=>{
  const {card,click,calls,release,report,pending}=slowThermostat();
  const run=click('minus');
  assert.equal(pending().target,69);
  await click('minus');await click('minus');
  assert.equal(report(70).target,67);
  assert.equal(report(69).target,67);
  assert.equal(calls.length,1);
  card._config.zones.push({entity:'climate.other'});
  card._hass.states['climate.other']={state:'heat',attributes:{temperature:64,temperature_unit:'°F'}};
  await click('plus',{index:'1'});
  assert.equal(calls[1].data.entity_id,'climate.other');
  release();await run;
  assert.deepEqual(calls.map(c=>c.data.temperature),[69,65,67]);
  assert.equal(report(67),undefined);
  assert.equal(card._setpoints.get('climate.other').target,65);
});
test('late HA state events and a reversal use the latest requested value',async()=>{
  const {click,calls,release,report,pending}=slowThermostat();
  const run=click('minus');
  await click('minus');await click('plus');await click('plus');
  release();await run;
  assert.deepEqual(calls.map(c=>c.data.temperature),[69,70]);
  assert.equal(pending().target,70);
  assert.equal(report(69).target,70);
  assert.equal(report(70),undefined);
});
test('a preset, power, external change or unavailable state cancels unsent taps',async()=>{
  for(const action of ['preset','power','external','unavailable']){
    const {click,calls,release,report,pending}=slowThermostat();
    const run=click('minus');await click('minus');
    if(action==='external')report(65);
    else if(action==='unavailable')report(70,'unavailable');
    else await click(action,{preset:'sleep'});
    release();await run;
    assert.equal(pending(),undefined);
    assert.equal(calls.filter(c=>c.service==='set_temperature').length,1);
  }
});
test('timeouts retire pending commands and late replies cannot revive them',async()=>{
  const {click,calls,release,pending,messages}=slowThermostat();
  const run=click('minus');await click('minus');
  pending().timer.fn();
  assert.equal(pending(),undefined);
  assert.match(messages.at(-1),/unconfirmed/);
  release();await run;
  assert.equal(calls.length,1);
});
test('a rejected setpoint returns to HA state and the next tap works',async()=>{
  const {card,click,calls,messages}=fixture(),send=card._hass.callService;
  card._hass.callService=async()=>{throw new Error('offline');};
  await click('minus');
  assert.equal(card._setpoints.size,0);
  assert.match(messages.at(-1),/Couldn’t set temperature/);
  card._hass.callService=send;
  await click('plus');
  assert.equal(calls[0].data.temperature,71);
});
test('preset and power buttons use the native HA climate actions',async()=>{
  const {card,calls,click}=fixture();
  await click('preset',{preset:'boost'});
  assert.equal(calls[0].service,'set_preset_mode');assert.equal(calls[0].data.preset_mode,'boost');
  await click('power');assert.equal(calls[1].data.hvac_mode,'off');
  card._hass.states['climate.upstairs'].state='off';
  await click('power');assert.equal(calls[2].data.hvac_mode,'heat');
});
test('room source changes use the select entity without altering target temperature',async()=>{
  const {card,calls}=fixture();
  const select={dataset:{source:'0'},value:'Average',disabled:false};
  await card._change({target:{closest:()=>select}});
  assert.equal(JSON.stringify(calls[0]),JSON.stringify({domain:'select',service:'select_option',data:{entity_id:'select.upstairs',option:'Average'}}));
});
test('cooling controls do not address a heating climate',async()=>{
  const {calls,click}=fixture();
  await click('ac-plus');assert.equal(calls[0].data.entity_id,'climate.ac');assert.equal(calls[0].data.temperature,73);
  await click('ac-mode',{mode:'cool'});assert.equal(calls[1].data.hvac_mode,'cool');
});
test('missing setpoint and disabled controls do not issue a heating action',async()=>{
  const {card,calls,click}=fixture();
  card._hass.states['climate.upstairs'].attributes.temperature=null;
  await click('plus');assert.equal(calls.length,0);
  await card._click({target:{closest:()=>({disabled:true,dataset:{action:'power',index:'0'}})}});
  assert.equal(calls.length,0);
});
test('failed service calls show feedback and release the busy state',async()=>{
  const {card,messages}=fixture();
  card._hass.callService=async()=>{throw new Error('offline');};
  const button={disabled:false};
  await card._service('climate','set_temperature',{entity_id:'climate.upstairs',temperature:71},button);
  assert.equal(button.disabled,false);
  assert.ok(messages.some(m=>m.includes('Couldn’t update')));
});
test('runtime formatting handles hour rollover',()=>{
  const {card}=fixture();
  assert.equal(card._duration(3.999),'4h 00m');
  assert.equal(card._duration(null),'—');
});

test('history values use the latest recorded reading without filling unavailable gaps',()=>{
  const {card}=fixture();
  const points=[[100,68.4],[200,null],[300,69.2]];
  assert.equal(card._graphSample(points,99),null);
  assert.equal(card._graphSample(points,150)[1],68.4);
  assert.equal(card._graphSample(points,250)[1],null);
  assert.equal(card._graphSample(points,350)[1],69.2);
  const details=card._graphDetails({series:[{name:'Bedroom',unit:'°F',color:'#6ff5df',points}]},250);
  assert.equal(details[0].text,'—');
});
test('graph details retain exact values, units and zero occupancy',()=>{
  const {card}=fixture();
  const details=card._graphDetails({series:[
    {name:'Living room',unit:'°F',points:[[100,68.43]]},
    {name:'Occupancy',unit:'%',points:[[100,0]]}]},100);
  assert.equal(details[0].text,'68.43°F');
  assert.equal(details[1].text,'0%');
  assert.equal(card._graphNearest([100,200,300],150),100);
  assert.equal(card._graphNearest([100,200,300],180),200);
});
function warmupHistory(){
  const {card}=fixture(),zone=card._config.zones[0];
  zone.ready_by='sensor.zone_deadline';
  card._hass.config={time_zone:'UTC'};card._hass.locale={language:'en-US'};
  const now=Math.floor(Date.now()/1000),deadline=now-600;
  const plan={binding_id:'morning_alarm',phase:'preheat',active:true,start:deadline,target:20};
  function row(time,temperature,schedule=null,other={},state='heat'){
    return card._thinHistoryRow({lu:time,s:state,a:{preset_mode:'sleep',temperature,current_temperature:66.4,
      schedules:[plan],rooms:{stable_id:{schedule}},...other}});
  }
  const series=rows=>{card._history[zone.entity]=rows;return card._temperatureSeries(zone);};
  return {card,zone,plan,deadline,row,series};
}
test('the selected alarm draws a separate goal until Comfort actually starts',()=>{
  const {card,plan,deadline:d,row,series}=warmupHistory();
  const data=series([row(d-500,65),row(d-450,68,plan),row(d-20,68,plan),
    row(d+.3,68,{...plan,phase:'active'}),row(d+30,69,null,{preset_mode:'manual'})]);
  assert.equal(data.length,3);
  const at=t=>card._graphDetails({series:data},t);
  assert.equal(at(d-480).length,2);
  assert.equal(at(d-5)[1].text,'65°F');
  assert.equal(at(d-5)[1].name,'Prior target');
  assert.equal(at(d-5)[2].text,'68°F');
  assert.match(at(d-5)[2].name,/^Alarm preheat by /);
  assert.equal(at(d-5)[2].entityId,'sensor.zone_deadline');
  assert.equal(at(d+1).length,2);
  assert.equal(at(d+1)[1].text,'68°F');
  assert.equal(at(d+40)[1].text,'69°F');
  assert.equal(at(d+40)[1].name,'Target');
});
test('no preheat for unselected candidates, manual holds, disabled heat or active blocks',()=>{
  const {plan,deadline:d,row,series}=warmupHistory();
  for(const r of [row(d-30,65),row(d-30,68,{...plan,active:false}),row(d-30,68,{...plan,phase:'active'}),
    row(d-30,68,plan,{preset_mode:'manual'}),row(d-30,68,plan,{},'off'),row(d,68,plan)]){
    assert.equal(series([r]).length,2);
  }
});
test('clipped schedule history and missing data never manufacture a previous target',()=>{
  const {card,zone,plan,deadline:d,row,series}=warmupHistory();
  card._hass.states[zone.entity].attributes.temperature_unit='°C';
  const schedule={...plan,binding_id:'scheduler:example:0'};
  const first=card._thinHistoryRow({last_updated:new Date((d-300)*1000).toISOString(),state:'heat',
    attributes:{preset_mode:'sleep',temperature:20,rooms:{new_id:{schedule}},control_reason:'Warm room protection'}});
  const data=series([first,row(d-200,20,schedule,{},'unavailable'),row(d-100,20,schedule)]);
  const at=t=>card._graphDetails({series:data},t);
  assert.equal(at(d-280).length,2);
  assert.match(at(d-280)[1].name,/^Schedule preheat by /);
  assert.equal(at(d-280)[1].text,'20°C');
  assert.equal(at(d-150).find(r=>r.preheat),undefined);
  assert.equal(at(d-150)[1].text,'—');
  assert.equal(at(d-80).find(r=>r.name==='Prior target'),undefined);
  assert.equal(at(d+10).find(r=>r.preheat),undefined);
});
test('preheat stops on cancellation and restarts independently of furnace activity',()=>{
  const {card,plan,deadline:d,row,series}=warmupHistory(),node=graphNode();
  const data=series([row(d-600,65),row(d-500,68,plan),row(d-300,65),row(d-200,68,plan),row(d,68)]);
  card._paintGraphSelection=()=>{};
  card._history['binary_sensor.furnace']=[{time:d-650,state:'off'}];
  card._chart(node,data,false,null,'binary_sensor.furnace');
  assert.equal((node.innerHTML.match(/class="preheat-start"/g)||[]).length,2);
  assert.ok(!node.innerHTML.includes('furnace-run'));
  assert.equal(card._graphDetails({series:data},d-250).length,2);
  assert.equal(card._graphDetails({series:data},d-150)[2].text,'68°F');
});
function graphNode(){
  const handlers={},attributes={};
  return {handlers,attributes,clientWidth:400,clientHeight:132,dataset:{chart:'0-temperature'},
    closest:()=>null,getBoundingClientRect:()=>({left:0,width:400}),
    setAttribute:(name,value)=>attributes[name]=value,removeAttribute:name=>delete attributes[name],
    addEventListener:(name,handler)=>{assert.equal(handlers[name],undefined,'event handler should be bound once');handlers[name]=handler;},
    setPointerCapture:()=>{},focus:()=>handlers.focus?.(),querySelector:()=>null};
}
test('mouse hover follows the pointer and click pins the chosen reading',()=>{
  const {card}=fixture(),node=graphNode();
  card._paintGraphSelection=()=>{};
  card._graphModels.set(node,{start:0,end:300,left:30,w:300,times:[100,200,300]});
  card._graphSelections.set(node,{time:null,pinned:false,dragging:false});
  card._bindGraph(node);
  const event={clientX:230,pointerType:'mouse',button:0,pointerId:1,target:{closest:()=>null}};
  node.handlers.pointermove(event);
  assert.equal(card._graphSelections.get(node).time,200);
  assert.equal(card._graphSelections.get(node).pinned,false);
  node.handlers.pointerleave();
  assert.equal(card._graphSelections.get(node).time,null);
  node.handlers.pointerdown(event);node.handlers.pointerup();node.handlers.pointerleave();
  assert.equal(card._graphSelections.get(node).time,200);
  assert.equal(card._graphSelections.get(node).pinned,true);
});
test('touch drag and keyboard selection work without blocking vertical scroll',()=>{
  const {card}=fixture(),node=graphNode();
  card._paintGraphSelection=()=>{};
  card._graphModels.set(node,{start:0,end:300,left:30,w:300,times:[100,200,300]});
  card._graphSelections.set(node,{time:null,pinned:false,dragging:false});
  card._bindGraph(node);
  const event={clientX:130,pointerType:'touch',button:0,pointerId:1,target:{closest:()=>null}};
  node.handlers.pointerdown(event);
  node.handlers.pointermove({...event,clientX:330});node.handlers.pointercancel();
  assert.equal(card._graphSelections.get(node).time,300);
  assert.equal(card._graphSelections.get(node).pinned,true);
  const key=key=>node.handlers.keydown({key,preventDefault(){},stopPropagation(){}});
  key('ArrowLeft');assert.equal(card._graphSelections.get(node).time,200);
  key('Home');assert.equal(card._graphSelections.get(node).time,100);
  key('Escape');assert.equal(card._graphSelections.get(node).time,null);
});
test('pinned graph readings survive live redraws without duplicating event handlers',()=>{
  const {card}=fixture(),node=graphNode(),now=Date.now()/1000;
  card._paintGraphSelection=()=>{};
  const series={name:'Room',unit:'°F',color:'#6ff5df',step:true,points:[[now-300,68],[now-150,68.43]]};
  card._chart(node,[series]);
  card._selectGraph(node,now-150,true);
  card._chart(node,[{...series,points:[...series.points,[now-30,68.5]]}]);
  assert.equal(card._graphSelections.get(node).time,now-150);
  assert.equal(card._graphSelections.get(node).pinned,true);
});
test('a narrower time range releases a pinned reading that is no longer visible',()=>{
  const {card}=fixture(),node=graphNode(),now=Date.now()/1000;
  card._paintGraphSelection=()=>{};card._hours=12;
  const series={name:'Room',unit:'°F',color:'#6ff5df',step:true,points:[[now-7*3600,68],[now-30,69]]};
  card._chart(node,[series]);card._selectGraph(node,now-7*3600,true);
  card._hours=6;card._chart(node,[series]);
  assert.equal(card._graphSelections.get(node).time,null);
  assert.equal(card._graphSelections.get(node).pinned,false);
});

test('furnace history follows measured operation even when the zone relay disagrees',()=>{
  const {card}=fixture(),node=graphNode(),now=Date.now()/1000;
  card._paintGraphSelection=()=>{};
  card._history={
    'switch.zone':[{time:now-400,state:'off'}],
    'binary_sensor.furnace':[{time:now-400,state:'off'},{time:now-270,state:'on'},{time:now-90,state:'off'}]
  };
  card._chart(node,[{name:'Room',unit:'°F',color:'#6ff5df',step:true,points:[[now-400,68],[now-20,69]]}],false,'switch.zone','binary_sensor.furnace');
  const model=card._graphModels.get(node);
  assert.equal(model.activity.name,'Furnace');
  assert.equal(card._graphSample(model.activity.points,now-180)[1],1);
  assert.equal(card._graphSample(model.activity.points,now-30)[1],0);
  assert.ok(model.times.includes(now-270),'The furnace start must be selectable between temperature readings');
  assert.ok(model.times.includes(now-90),'The furnace stop must be selectable');
  assert.equal((node.innerHTML.match(/class="furnace-run"/g)||[]).length,1);
});

test('unknown furnace data is not replaced with the requested heat state',()=>{
  const {card}=fixture(),node=graphNode(),now=Date.now()/1000;
  card._paintGraphSelection=()=>{};
  card._history={
    'switch.zone':[{time:now-400,state:'on'}],
    'binary_sensor.furnace':[{time:now-400,state:'unavailable'}]
  };
  const series=[{name:'Room',unit:'°F',color:'#6ff5df',step:true,points:[[now-400,68]]}];
  card._chart(node,series,false,'switch.zone','binary_sensor.furnace');
  assert.equal(card._graphSample(card._graphModels.get(node).activity.points,now-200)[1],null);
  assert.ok(!node.innerHTML.includes('class="furnace-run"'));
  card._chart(node,series,false,'switch.zone');
  assert.equal(card._graphModels.get(node).activity.name,'Heat call');
});

test('long steady states carry into the graph window across incremental refreshes',()=>{
  const {card}=fixture();
  const initial=[{time:10,state:'off'},{time:20,state:'on'},{time:30,state:'off'}];
  const idle=card._mergeHistory(initial,[],100);
  assert.equal(idle.length,1);assert.equal(idle[0].state,'off');
  const refreshed=card._mergeHistory(idle,[{time:110,state:'on'},{time:130,state:'unavailable'}],120);
  assert.equal(refreshed.length,2);assert.equal(refreshed[0].time,110);
  assert.equal(refreshed[1].state,'unavailable');
  assert.equal(card._mergeHistory([],[],100).length,0);
});

function roomFixture(){
  const f=fixture(),{card}=f;
  card._config.zones[0].rooms=[{id:'office',name:'Old office',temperature:'sensor.old_temperature'}];
  const climate=card._hass.states['climate.upstairs'];
  Object.assign(climate.attributes,{controller_temperature_unit:'°C',rooms:{office:{temperature:20,occupancy:0,occupied:false},_average:{temperature:20}},room_protection:{office:{name:'Office'}}});
  return {...f,zone:card._config.zones[0],climate};
}

test('room discovery follows additions, renames, and removals without using duplicated room configuration',()=>{
  const {card,zone,climate}=roomFixture();
  card._syncRooms(false);assert.equal(card._rooms(zone)[0].name,'Office');
  climate.attributes.rooms.utility={temperature:22.5,occupancy:.94,occupied:true};
  climate.attributes.room_protection.utility={name:'Utility Room'};
  assert.equal(card._syncRooms(false),true);
  assert.equal(card._rooms(zone).map(r=>r.id).join(','),'office,utility');
  climate.attributes.room_protection.utility.name='Laundry';
  card._syncRooms(false);assert.equal(card._rooms(zone)[1].name,'Laundry');
  delete climate.attributes.rooms.office;
  card._syncRooms(false);assert.equal(card._rooms(zone).map(r=>r.id).join(','),'utility');
  assert.equal(zone.rooms[0].name,'Old office','Discovery must not mutate the supplied configuration');
  assert.ok(!card._historyIds().includes('sensor.old_temperature'),'History must use the owning climate, not obsolete helper IDs');
});

test('temporary startup states retain room membership but do not show stale readings as available',()=>{
  const {card,zone,climate}=roomFixture();card._syncRooms(false);
  const known=card._rooms(zone);
  climate.state='unavailable';
  assert.equal(card._syncRooms(false),false);assert.equal(card._rooms(zone),known);
  assert.equal(card._roomReading(zone,known[0]).temperature,null);
  climate.state='heat';climate.attributes.rooms={};
  assert.equal(card._syncRooms(false),false);assert.equal(card._rooms(zone),known);
  assert.equal(card._roomReading(zone,known[0]).occupancy,null);
  delete climate.attributes.rooms;
  assert.equal(card._syncRooms(false),false);
});

test('live HA updates discover new rooms and refresh history without rebuilding on every sensor tick',()=>{
  const {card,climate}=roomFixture();card._syncRooms(false);card._query=()=>null;
  let draws=0,fetches=0;card._drawAll=()=>draws++;card._fetchHistory=()=>fetches++;card._historyLast=Date.now();
  card.hass=card._hass;assert.equal(draws,0);assert.equal(fetches,0);
  climate.attributes.rooms.utility={temperature:22.5};climate.attributes.room_protection.utility={name:'Utility Room'};
  card.hass=card._hass;assert.equal(draws,1);assert.equal(fetches,1);
  climate.attributes.rooms.utility.temperature=22.6;
  card.hass=card._hass;assert.equal(draws,1);assert.equal(fetches,1);
});

test('discovered room values use controller units and occupancy fractions, with unavailable data preserved',()=>{
  const {card,zone,climate}=roomFixture();card._syncRooms(false);const room=card._rooms(zone)[0];
  assert.equal(card._roomReading(zone,room).temperature,68);
  assert.equal(card._roomReading(zone,room).occupancy,0);
  climate.attributes.rooms.office.occupancy=.941;climate.attributes.rooms.office.occupied=true;
  assert.equal(card._roomReading(zone,room).occupancy,94.1);assert.equal(card._roomReading(zone,room).occupied,true);
  climate.attributes.temperature_unit='°C';assert.equal(card._roomReading(zone,room).temperature,20);
  climate.attributes.rooms.office.temperature=null;climate.attributes.rooms.office.occupancy=null;
  assert.equal(card._roomReading(zone,room).temperature,null);assert.equal(card._roomReading(zone,room).occupancy,null);
});

test('room graphs use recorded room IDs and units and leave gaps before addition or during outages',()=>{
  const {card,zone,climate}=roomFixture();card._syncRooms(false);const room=card._rooms(zone)[0];
  card._history[zone.entity]=[
    card._thinHistoryRow({lu:100,s:'heat',a:{rooms:{_average:{temperature:20}}}}),
    card._thinHistoryRow({lu:200,s:'heat',a:{controller_temperature_unit:'°C',rooms:{office:{temperature:20,occupancy:.5,model:{large:'discard'}}}}}),
    card._thinHistoryRow({lu:300,s:'unavailable',a:{rooms:{office:{temperature:20,occupancy:.5}}}}),
    card._thinHistoryRow({lu:400,s:'heat',a:{controller_temperature_unit:'°F',rooms:{office:{temperature:69,occupancy:0}}}})
  ];
  assert.equal(JSON.stringify(card._roomSeries(zone,room,'temperature')),JSON.stringify([[100,null],[200,68],[300,null],[400,69]]));
  assert.equal(JSON.stringify(card._roomSeries(zone,room,'occupancy')),JSON.stringify([[100,null],[200,50],[300,null],[400,0]]));
  assert.equal(card._history[zone.entity][1].rooms.office.model,undefined);
  assert.equal(card._history[zone.entity][0].rooms._average,undefined);
  climate.attributes.temperature_unit='°C';
  assert.equal(card._roomSeries(zone,room,'temperature')[3][1],(69-32)/1.8);
});
