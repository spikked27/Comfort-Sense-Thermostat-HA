/* Browser checks against a fake HA API. Never connects to a household. */
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'..');

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CONSOLE_BROWSER||undefined});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:1150},deviceScaleFactor:1});
    const errors=[];page.on('pageerror',e=>errors.push(e.message));
    page.on('console',msg=>{if(msg.type()==='warning')console.log(msg.text());});
    const logo=fs.readFileSync(path.join(root,'custom_components/comfort_sense/brand/icon@2x.png'));
    await page.route('**/comfort_sense_static/icon.png',r=>r.fulfill({body:logo,contentType:'image/png'}));
    await page.route('http://comfort.test/',r=>r.fulfill({body:'<!doctype html><html><body></body></html>',contentType:'text/html'}));
    await page.goto('http://comfort.test/');
    await page.setContent('<style>body{margin:0;background:#000;color:#edf1f0;font:14px system-ui}comfort-sense-card{display:block;max-width:1240px;margin:auto}</style>');
    await page.addScriptTag({path:path.join(root,'custom_components/comfort_sense/frontend/comfort-sense-card.js')});
    await page.evaluate(()=>{
      customElements.define('ha-icon',class extends HTMLElement{
        connectedCallback(){
          const power=this.getAttribute('icon')==='mdi:power';
          this.style.cssText='display:inline-flex;width:var(--mdc-icon-size,20px);height:var(--mdc-icon-size,20px);flex:none;align-items:center;justify-content:center;vertical-align:middle';
          this.innerHTML=power?'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 2v10M6 5.5a9 9 0 1 0 12 0"/></svg>':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="5"/><path d="M12 1v4m0 14v4M1 12h4m14 0h4"/></svg>';
        }
      });
      const now=Date.now()/1000;
      window.calls=[];window.more=[];
      window.catalog={thermostats:[
        {entity:'climate.upper',name:'Upstairs',source:'select.upper_source',relay:'switch.upper_heat',outdoor:'sensor.outside',active_room:'sensor.upper_active',demand:'sensor.upper_demand',status:'sensor.upper_status',
          rooms:[{id:'living',name:'Living room',dynamic:true,temperature:'sensor.living_temp',occupancy:'sensor.living_occ'},{id:'bedroom',name:'Bedroom',dynamic:true,temperature:'sensor.bedroom_temp',occupancy:'sensor.bedroom_occ'}]},
        {entity:'climate.lower',name:'Basement',source:'select.lower_source',relay:'switch.lower_heat',outdoor:'sensor.outside',active_room:'sensor.lower_active',demand:'sensor.lower_demand',status:'sensor.lower_status',
          rooms:[{id:'office',name:'Office',dynamic:true,temperature:'sensor.office_temp',occupancy:'sensor.office_occ'}]}
      ]};
      const attr={temperature:68,current_temperature:67.4,min_temp:41,max_temp:80.6,temperature_unit:'°F',hvac_modes:['off','heat'],preset_mode:'comfort',preset_modes:['comfort','away','sleep','boost','manual'],active_room:'Living room',reaction_time:'medium',requested_duty_percent:55,observed_relay_on:true,outdoor_temperature:1.7,outdoor_temperature_unit:'°C',controller_temperature_unit:'°C',
        rooms:{living:{temperature:19.67,occupancy:.84,occupied:true,weight:1},bedroom:{temperature:19.2,occupancy:.12,occupied:false,weight:0}},room_protection:{living:{name:'Living room'},bedroom:{name:'Bedroom'}}};
      window.h={config:{time_zone:'America/New_York',unit_system:{temperature:'°F'}},locale:{language:'en-US'},entities:{},states:{
        'climate.upper':{state:'heat',attributes:attr},
        'climate.lower':{state:'heat',attributes:{...attr,current_temperature:65.2,temperature:64.4,preset_mode:'away',active_room:'Average',observed_relay_on:false,requested_duty_percent:0,rooms:{office:{temperature:18.44,occupancy:0,weight:0}},room_protection:{office:{name:'Office'}}}},
        'select.upper_source':{state:'Auto',attributes:{options:['Auto','Average','Living room','Bedroom']}},
        'select.lower_source':{state:'Average',attributes:{options:['Auto','Average','Office']}},
        'binary_sensor.furnace':{state:'on',attributes:{}},'sensor.runtime':{state:'2.1',attributes:{unit_of_measurement:'h'}},'sensor.power':{state:'420',attributes:{}},
        'sensor.outside':{state:'35.1',attributes:{unit_of_measurement:'°F'}}
      },callService:async(...args)=>window.calls.push(args),callWS:async msg=>{
        if(msg.type==='comfort_sense/dashboard')return JSON.parse(JSON.stringify(window.catalog));
        if(msg.type==='history/history_during_period')return Object.fromEntries(msg.entity_ids.map(id=>[id,
          [now-6*3600,now-4*3600,now-2*3600,now-600].map((time,i)=>({lu:time,s:id.startsWith('climate.')?'heat':id.startsWith('switch.')||id.startsWith('binary_sensor.')?i%2?'on':'off':'2.1',a:id.startsWith('climate.')?{...h.states[id].attributes,current_temperature:66.5+i*.3,temperature:68}: {}}))]));
        throw new Error('Unexpected API '+msg.type);
      }};
      const wake=new Date();wake.setUTCHours(10,50,0,0);if(wake.getTime()<=Date.now())wake.setUTCDate(wake.getUTCDate()+1);
      window.alarmPlan={binding_id:'morning_alarm',source:'Average',source_name:'Average',target:20,start:wake.getTime()/1000,end:wake.getTime()/1000+3600,estimated_start:wake.getTime()/1000-7200,heat_needed:true,status:'scheduled',active:false,selected:false};
      h.states['climate.upper'].attributes.morning_plan=alarmPlan;
      catalog.thermostats[0].ready_by='sensor.upper_ready_by';
      catalog.thermostats[0].minimum_occupancy='number.upper_minimum';
      h.states['number.upper_minimum']={state:'5',attributes:{unit_of_measurement:'min'}};
      h.states['climate.upper'].attributes.minimum_occupancy_minutes=5;
      h.states['climate.upper'].attributes.occupancy_window_minutes=30;
      window.card=document.createElement('comfort-sense-card');
      card.addEventListener('hass-more-info',event=>more.push({entity:event.detail.entityId,bubbles:event.bubbles,composed:event.composed}));
      card.setConfig({layout:'full',furnace:'binary_sensor.furnace',runtime:'sensor.runtime',power:'sensor.power'});
      document.body.append(card);card.hass=h;
    });
    await page.waitForFunction(()=>card._catalogAt&&card._historyLast);
    assert.equal(await page.locator('.zone').count(),2);
    assert.equal(await page.locator('[data-zone-title="0"]').textContent(),'Upstairs');
    assert.equal(await page.locator('[data-following="0"]').textContent(),'Living room');
    assert.equal(await page.locator('[data-alarm-preview="0"]').isVisible(),true);
    assert.match(await page.locator('[data-alarm-preview-detail="0"]').textContent(),/Average of all rooms.*68°F.*Starts/);
    const expected=[
      ['[data-zone="0"] .zone-title','climate.upper'],['[data-reading="0"]','climate.upper'],
      ['[data-following="0"]','sensor.upper_active'],['[data-demand="0"]','sensor.upper_demand'],
      ['[data-zone="0"] [data-room-temp="0-0"]','sensor.living_temp'],['[data-zone="0"] .room-score','sensor.living_occ'],
      ['[data-status="0"]','switch.upper_heat'],['[data-global-more="outdoor"]','sensor.outside'],
      ['[data-global-more="furnace"]','binary_sensor.furnace'],['[data-global-more="runtime"]','sensor.runtime']
      ,['[data-alarm-preview="0"]','sensor.upper_ready_by']
    ];
    expected.push(['[data-occupancy-setting="0"]','number.upper_minimum']);
    for(const [selector,entity] of expected){await page.locator(selector).first().click();assert.equal(await page.evaluate(()=>more.at(-1).entity),entity);}
    assert.deepEqual(await page.evaluate(()=>more.map(x=>[x.bubbles,x.composed]).every(x=>x.every(Boolean))),true);
    assert.equal(await page.evaluate(()=>calls.length),0,'Readings must never change equipment');
    // Hold the first service call open through three real clicks and a live refresh.
    await page.evaluate(()=>{
      window.send=h.callService;
      h.callService=(...args)=>{
        send(...args);
        if(calls.length===1)return new Promise(resolve=>{window.ack=resolve;});
      };
      window.reportTarget=temperature=>{
        const s=h.states['climate.upper'];
        h.states['climate.upper']={...s,attributes:{...s.attributes,temperature}};
        card.hass=h;
      };
    });
    const lowerButton=page.locator('[data-action="minus"][data-index="0"]');
    const targetValue=page.locator('[data-target="0"]');
    for(const value of ['67°','66°','65°']){
      await lowerButton.click();
      assert.equal(await targetValue.textContent(),value);
      assert.equal(await lowerButton.isEnabled(),true);
      assert.equal(await page.locator('[data-target-label="0"]').textContent(),'Setting…');
    }
    await page.evaluate(()=>{reportTarget(68);reportTarget(67);});
    assert.equal(await targetValue.textContent(),'65°');
    assert.equal(await page.locator('[data-target="1"]').textContent(),'64.4°');
    assert.equal(await page.evaluate(()=>calls.length),1);
    await page.evaluate(()=>ack());
    assert.deepEqual(await page.evaluate(()=>calls.map(c=>c[2].temperature)),[67,65]);
    await page.evaluate(()=>reportTarget(65));
    assert.equal(await page.locator('[data-target-label="0"]').textContent(),'Set to');
    assert.equal(await lowerButton.evaluate(b=>b.getRootNode().activeElement===b),true);
    await page.evaluate(()=>{h.callService=send;reportTarget(68);});
    await page.locator('[data-action="plus"][data-index="0"]').click();
    assert.deepEqual(await page.evaluate(()=>calls.at(-1)),['climate','set_temperature',{entity_id:'climate.upper',temperature:69}]);
    await page.locator('[data-action="preset"][data-index="0"][data-preset="away"]').click();
    assert.deepEqual(await page.evaluate(()=>calls.at(-1)),['climate','set_preset_mode',{entity_id:'climate.upper',preset_mode:'away'}]);
    await page.evaluate(()=>{
      const state=h.states['climate.upper'];
      window.previousUpstairs=state;
      h.states['climate.upper']={...state,attributes:{...state.attributes,
        temperature:65,preset_mode:'comfort',target_origin:'Away · home presence',morning_plan:null}};
      card.hass=h;
    });
    assert.equal(await page.locator('[data-target="0"]').textContent(),'65°');
    assert.equal(await page.locator('[data-hold="0"]').textContent(),'Auto Away');
    assert.equal(await page.locator('[data-index="0"][data-preset="away"]').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('[data-index="0"][data-preset="comfort"]').getAttribute('aria-pressed'),'false');
    const vacation=page.locator('[data-index="0"][data-preset="vacation"]');
    assert.equal(await vacation.isVisible(),false);
    await page.evaluate(()=>{
      const state=previousUpstairs;
      h.states['climate.upper']={...state,attributes:{...state.attributes,
        preset_modes:[...state.attributes.preset_modes,'vacation']}};
      card.hass=h;
    });
    await vacation.click();
    assert.deepEqual(await page.evaluate(()=>calls.at(-1)),['climate','set_preset_mode',{entity_id:'climate.upper',preset_mode:'vacation'}]);
    await page.evaluate(()=>{
      const state=h.states['climate.upper'];
      h.states['climate.upper']={...state,attributes:{...state.attributes,preset_mode:'vacation',temperature:62}};
      card.hass=h;
    });
    assert.equal(await vacation.getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('[data-target="0"]').textContent(),'62°');
    assert.equal(await page.locator('[data-alarm-preview="0"]').isVisible(),false);
    await page.evaluate(()=>{h.states['climate.upper']=previousUpstairs;card.hass=h;});
    await page.locator('[data-source="0"]').selectOption('Bedroom');
    assert.deepEqual(await page.evaluate(()=>calls.at(-1)),['select','select_option',{entity_id:'select.upper_source',option:'Bedroom'}]);
    await page.locator('[data-tab="history"]').click();
    await page.locator('[data-range="12"]').click();
    await page.waitForFunction(()=>card._historyRange===12);
    const graph=page.locator('[data-chart="0-rooms"]');await graph.click({position:{x:200,y:40}});
    const selected=await page.evaluate(()=>card._graphSelections.get(card.shadowRoot.querySelector('[data-chart="0-rooms"]')).time);
    await page.evaluate(()=>{
      h.states['climate.upper']={...h.states['climate.upper'],attributes:{...h.states['climate.upper'].attributes,minimum_occupancy_minutes:6,
        rooms:{...h.states['climate.upper'].attributes.rooms,living:{...h.states['climate.upper'].attributes.rooms.living,occupancy:.15,occupancy_eligible:false}}}};
      card.hass={...h};
    });
    assert.match(await page.locator('[data-occupancy-setting="0"]').textContent(),/6 min in 30 min/);
    assert.equal(await page.locator('[data-room="0-0"]').evaluate(el=>el.classList.contains('below-minimum')),true);
    assert.equal(await page.locator('[data-room-score="0-0"]').textContent(),'15%');
    assert.equal(await page.evaluate(()=>card._graphSelections.get(card.shadowRoot.querySelector('[data-chart="0-rooms"]')).time),selected);

    await graph.locator('.graph-tooltip-row').first().click();
    assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.living_temp');
    // A room update must keep the same controls, focus, page, range and graph cursor.
    await page.evaluate(()=>{
      window.graphNode=card.shadowRoot.querySelector('[data-chart="0-rooms"]');
      window.sourceNode=card.shadowRoot.querySelector('[data-source="0"]');
      window.roomNode=card.shadowRoot.querySelector('[data-room="0-0"]');
      graphNode.focus();
      const room={id:'utility',name:'Utility',dynamic:true,temperature:'sensor.utility_temp',occupancy:'sensor.utility_occ'};
      catalog.thermostats[0].rooms.push(room);catalog.thermostats[0].rooms[0].name='Lounge';
      h.states['climate.upper'].attributes.rooms.utility={temperature:18.5,occupancy:.67,occupied:true,weight:0};
      h.states['climate.upper'].attributes.room_protection.utility={name:'Utility'};
      return card._loadCatalog();
    });
    assert.equal(await page.evaluate(()=>card._tab),'history');
    assert.equal(await page.evaluate(()=>card._hours),12);
    assert.equal(await page.evaluate(()=>graphNode===card.shadowRoot.querySelector('[data-chart="0-rooms"]')),true);
    assert.equal(await page.evaluate(()=>sourceNode===card.shadowRoot.querySelector('[data-source="0"]')),true);
    assert.equal(await page.evaluate(()=>roomNode===card.shadowRoot.querySelector('[data-room="0-0"]')),true);
    assert.equal(await page.evaluate(()=>card.shadowRoot.activeElement===graphNode),true);
    assert.equal(await page.evaluate(()=>card._graphSelections.get(graphNode).time),selected);
    assert.equal(await page.locator('[data-room-legend="0"]').getByText('Lounge',{exact:true}).count(),1);
    assert.equal(await page.locator('[data-room-legend="0"]').getByText('Utility',{exact:true}).count(),1);
    // Sensor outages retain membership; removals remove the current room and its legend.
    await page.evaluate(()=>{h.states['climate.upper']={...h.states['climate.upper'],state:'unavailable'};card.hass={...h};});
    assert.equal(await page.locator('[data-zone="0"] .room').count(),3);
    assert.equal(await page.locator('[data-room-temp="0-0"]').textContent(),'Offline');
    await page.evaluate(()=>{h.states['climate.upper'].state='heat';catalog.thermostats[0].rooms=catalog.thermostats[0].rooms.filter(r=>r.id!=='bedroom');return card._loadCatalog();});
    assert.equal(await page.locator('[data-zone="0"] .room').count(),2);
    assert.equal(await page.locator('[data-room-legend="0"]').getByText('Bedroom',{exact:true}).count(),0);
    // Renamed registry IDs are used by More Info without a dashboard edit.
    await page.evaluate(()=>{catalog.thermostats[0].rooms[0].temperature='sensor.renamed_lounge';return card._loadCatalog();});
    await page.locator('[data-tab="overview"]').click();
    await page.locator('[data-room-temp="0-0"]').click();
    assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.renamed_lounge');
    // Reconnects with newly configured thermostats preserve selected graph readings.
    await page.locator('[data-tab="history"]').click();
    await graph.focus();
    await page.evaluate(()=>{catalog.thermostats.push({...catalog.thermostats[1],entity:'climate.third',name:'Workshop'});h.states['climate.third']=h.states['climate.lower'];return card._loadCatalog();});
    assert.equal(await page.evaluate(()=>card._graphSelections.get(card.shadowRoot.querySelector('[data-chart="0-rooms"]')).time),selected);
    assert.equal(await page.evaluate(()=>card.shadowRoot.activeElement?.dataset.chart),'0-rooms');
    await page.evaluate(()=>{catalog.thermostats.pop();return card._loadCatalog();});
    // Use the default, medium and compact entries from the native card picker.
    assert.equal(await page.evaluate(()=>window.customCards.filter(c=>c.type.startsWith('comfort-sense-')).length),3);
    if(process.env.RENDER_CARD){
      await page.evaluate(()=>{h.states['climate.upper'].attributes.active_room='Lounge';card._update(true);card._tab='overview';card._showPage();});
      await page.locator('comfort-sense-card').screenshot({path:path.join(root,'docs/assets/card-full.png')});
    }
    for(const [layout,width] of [['medium',480],['medium',320],['compact',360],['full',360]]){
      await page.setViewportSize({width,height:1100});
      await page.evaluate(async layout=>{card.setConfig({layout,furnace:'binary_sensor.furnace',runtime:'sensor.runtime'});card.hass=h;await card._loadCatalog();card._tab='overview';card._showPage();},layout);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,layout+' overflow at '+width);
      if(layout==='compact')assert.equal(await page.locator('.overview-panel').isVisible(),true);
      assert.equal(await page.locator('[data-alarm-preview="0"]').isVisible(),true,layout+' must show future alarms');
      await page.locator('[data-alarm-preview="0"]').click();assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.upper_ready_by');
      await page.locator('[data-reading="0"]').click();assert.equal(await page.evaluate(()=>more.at(-1).entity),'climate.upper');
      if(layout==='medium'){
        await page.locator('[data-zone-tab="1"]').click();
        assert.equal(await page.locator('[data-zone="1"]').isVisible(),true);
        await page.locator('[data-reading="1"]').click();assert.equal(await page.evaluate(()=>more.at(-1).entity),'climate.lower');
        await page.locator('[data-zone-tab="0"]').click();
      }
      if(process.env.RENDER_CARD&&((layout==='medium'&&width===480)||layout==='compact'))await page.locator('comfort-sense-card').screenshot({path:path.join(root,'docs/assets/card-'+layout+'.png')});
    }
    // Individual native cards must fit decimal targets and both controls at their own width.
    for(const layout of ['full','medium','compact'])for(const width of [280,320,380,480,600]){
      await page.setViewportSize({width,height:1200});
      await page.evaluate(async layout=>{card.setConfig({layout,entity:'climate.lower',furnace:'binary_sensor.furnace'});card.hass=h;await card._loadCatalog();card._tab='overview';card._showPage();},layout);
      assert.equal(await page.locator('.zone').count(),1);
      assert.equal(await page.locator('ha-card.single').count(),1);
      assert.equal(await page.locator('.top').isVisible(),false);
      assert.equal(await page.locator('.zone-title img').isVisible(),true);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,layout+' single card overflow at '+width);
      const boxes=await page.locator('.target').evaluate(node=>[...node.children].map(n=>{const r=n.getBoundingClientRect();return {left:r.left,right:r.right,width:r.width,scroll:n.scrollWidth,client:n.clientWidth};}));
      assert.ok(boxes[0].right<=boxes[1].left&&boxes[1].right<=boxes[2].left,layout+' overlapping target controls at '+width);
      assert.ok(boxes[1].scroll<=boxes[1].client+1,layout+' cropped decimal target at '+width);
      assert.deepEqual(await page.evaluate(()=>card.getGridOptions()),{columns:12,rows:'auto',min_columns:6});
      if(layout!=='compact'){
        await page.locator('[data-tab="history"]').click();
        assert.equal(await page.locator('.history-panel').isVisible(),true);
        await page.evaluate(()=>{card.hass={...h};});
        assert.equal(await page.evaluate(()=>card._tab),'history');
      }
    }
    // Confidence is based on the accepted active model, never data readiness alone.
    await page.evaluate(async()=>{
      catalog.thermostats[0].tuning='sensor.upper_tuning';
      h.states['sensor.upper_tuning']={state:'establishing',attributes:{data_readiness_percent:100,controllers:{living:{selected:true,name:'Living room',daylight_sample_count:71,next_step:'Previous model retained'}}}};
      h.states['sensor.living_lux']={state:'312',attributes:{friendly_name:'Living room lux'}};
      h.states['climate.upper'].attributes.solar_gain={enabled:true,training_confidence:'Learning',gain_c_per_hour:.2,baseline_reduction_percent:4,rooms:[{id:'living',name:'Living room',sensor:'sensor.living_lux',sensor_reporting:'on_change',status:'Waiting for daylight'}]};
      h.states['climate.upper'].attributes.outdoor_compensation={status:'Learned',applied_duty_percent:12};
      card.setConfig({layout:'full'});card.hass=h;await card._loadCatalog();card._tab='overview';card._showPage();
    });
    const learningSection=page.locator('[data-learning-zone="0"]');
    assert.equal(await learningSection.evaluate(el=>el.open),false);
    assert.equal(await learningSection.locator('[data-learning="0-pid"]').isVisible(),false);
    await learningSection.getByText('Learning & compensation',{exact:true}).click();
    await page.evaluate(async()=>{
      h.states['sensor.upper_tuning']={...h.states['sensor.upper_tuning']};
      card.hass={...h};
      catalog.thermostats.reverse();
      await card._loadCatalog();
      catalog.thermostats.reverse();
      await card._loadCatalog();
    });
    assert.equal(await learningSection.evaluate(el=>el.open),true);
    assert.equal(await page.evaluate(()=>card.shadowRoot.activeElement?.dataset.learningToggle),'0');
    assert.equal(await page.locator('[data-learning="0-pid"] strong').textContent(),'Establishing');
    assert.equal(await page.locator('[data-learning="0-outdoor"] strong').textContent(),'Validated');
    assert.equal(await page.locator('[data-learning="0-solar"] strong').textContent(),'Learning');
    assert.equal(await page.locator('[data-learning="0-solar-gain"] strong').textContent(),'+0.4°F/h');
    await page.evaluate(()=>{
      document.body.addEventListener('show-dialog',async e=>{
        if(e.detail.dialogTag!=='comfort-sense-learning-dialog')return;
        window.learningPopup??=document.createElement(e.detail.dialogTag);
        document.body.append(learningPopup);
        await learningPopup.showDialog(e.detail.dialogParams);
      });
      document.body.addEventListener('hass-more-info',e=>{if(e.target===window.learningPopup)more.push({entity:e.detail.entityId});});
    });
    const learningPopup=page.locator('comfort-sense-learning-dialog');
    for(const [tile,detail] of [['pid','Previous model retained'],['outdoor','Heat-loss compensation'],
      ['solar','Only when lux changes'],['solar-gain','4 percentage points']]){
      await page.locator('[data-learning="0-'+tile+'"]').click();
      await learningPopup.getByText(detail,{exact:true}).waitFor();
      if(tile==='solar'){
        await page.evaluate(()=>{
          h.states['sensor.living_lux']={...h.states['sensor.living_lux'],state:'325'};
          learningPopup.hass={...h};
        });
        await learningPopup.getByText('325 lx',{exact:true}).waitFor();
        await learningPopup.getByRole('button',{name:'Living room light sensor',exact:true}).click();
        assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.living_lux');
      }
      await learningPopup.getByRole('button',{name:'Close learning details',exact:true}).click();
    }
    await page.evaluate(()=>{h.states['climate.upper']={...h.states['climate.upper'],state:'unavailable'};card.hass={...h};});
    assert.equal(await page.locator('[data-learning="0-pid"] strong').textContent(),'Unavailable');
    await page.evaluate(()=>{h.states['climate.upper'].state='heat';card.hass={...h};});
    // Separate Full cards stretch together without fixed room-count padding.
    await page.setViewportSize({width:1280,height:1400});
    await page.evaluate(async()=>{
      window.grid=document.createElement('div');grid.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:16px;width:1100px';
      for(const entity of ['climate.upper','climate.lower']){
        const el=document.createElement('comfort-sense-full-card');el.setConfig({entity});el.hass=h;grid.append(el);
      }
      document.body.append(grid);await Promise.all([...grid.children].map(el=>el._loadCatalog()));
    });
    const heights=await page.evaluate(()=>[...grid.children].map(el=>el.shadowRoot.querySelector('ha-card').getBoundingClientRect().height));
    assert.ok(Math.abs(heights[0]-heights[1])<1,'Separate cards must have equal stretched boundaries');
    await page.evaluate(()=>grid.remove());
    // The compact hub opens a packaged Full dialog; zones are discovered dynamically.
    await page.evaluate(async()=>{
      card.setConfig({layout:'compact',entity:'climate.upper',expand_on_tap:true});card.hass=h;await card._loadCatalog();
      card.addEventListener('show-dialog',async e=>{
        await e.detail.dialogImport();window.popup=document.createElement(e.detail.dialogTag);popup.hass=h;document.body.append(popup);await popup.showDialog(e.detail.dialogParams);
      },{once:true});
    });
    await page.locator('[data-reading="0"]').click();
    await page.waitForFunction(()=>window.popup?._card?._catalogAt);
    const popup=page.locator('comfort-sense-card-dialog');
    assert.equal(await popup.locator('ha-dialog').getAttribute('open'),'','Dialog must activate even when HA defines it lazily');
    await page.evaluate(async()=>{window.popup.requestUpdate();await window.popup.updateComplete;});
    assert.equal(await popup.locator('[data-zone-tab]').count(),2);
    await popup.locator('[data-zone-tab="1"]').click();
    assert.equal(await popup.locator('[data-zone="1"]').isVisible(),true);
    assert.equal(await popup.locator('[data-zone="0"]').isVisible(),false);
    await page.evaluate(async()=>{catalog.thermostats[1].rooms.push({id:'new',name:'New room',dynamic:true});await window.popup._card._loadCatalog();});
    assert.equal(await page.evaluate(()=>window.popup._card._zone),1);
    assert.equal(await popup.locator('[data-zone="1"] .room').count(),2);
    await popup.getByRole('button',{name:'Close thermostat',exact:true}).click();
    assert.equal(await page.evaluate(()=>window.popup._card),null);
    await page.evaluate(async()=>{
      await window.popup.showDialog({hass:h,config:{layout:'full',zone_tabs:true}});
      const replaced=window.popup.shadowRoot.querySelector('ha-dialog');
      await window.popup.showDialog({hass:h,config:{layout:'full',zone_tabs:true}});
      replaced.dispatchEvent(new Event('closed'));
    });
    assert.equal(await page.evaluate(()=>!!window.popup._card),true,'Stale native closing events must not close the replacement');
    await page.evaluate(()=>window.popup.shadowRoot.querySelector('ha-dialog').dispatchEvent(new Event('closed')));
    assert.equal(await page.evaluate(()=>window.popup._card),null,'Native Escape/scrim dismissal must clean up even while its reflected open attribute remains set');
    await page.evaluate(()=>{window.popup.remove();catalog.thermostats[1].rooms.pop();});
    // Editor uses HA selectors and preserves its optional section while HA refreshes.
    await page.evaluate(()=>{
      const C=customElements.get('comfort-sense-card');window.editor=C.getConfigElement();
      editor.setConfig({type:'custom:comfort-sense-card',layout:'full'});editor.hass=h;document.body.append(editor);
      editor.addEventListener('config-changed',e=>window.edited=e.detail.config);
      editor.shadowRoot.querySelector('details').open=true;
      const form=editor.shadowRoot.querySelector('[data-main]');
      form.dispatchEvent(new CustomEvent('value-changed',{bubbles:true,composed:true,detail:{value:{layout:'compact',entities:['climate.lower']}}}));
      editor.hass={...h};
    });
    assert.equal(await page.evaluate(()=>edited.layout),'compact');
    assert.deepEqual(await page.evaluate(()=>edited.entities),['climate.lower']);
    assert.equal(await page.evaluate(()=>editor.shadowRoot.querySelector('details').open),true);
    assert.deepEqual(await page.evaluate(()=>editor.shadowRoot.querySelector('[data-main]').schema.find(s=>s.name==='entities').selector.entity.filter),{domain:'climate',integration:'comfort_sense'});
    await page.evaluate(()=>{card.setConfig({...edited});card.hass=h;return card._loadCatalog();});
    assert.equal(await page.locator('[data-zone="0"] .zone-title').textContent(),'Basement');
    assert.equal(await page.locator('.zone').count(),1);
    await page.setViewportSize({width:800,height:1100});
    await page.evaluate(()=>{card.setConfig({variant:'tablet',zones:[{entity:'climate.upper',name:'Old name',source:'select.old_source'}]});card.hass=h;return card._loadCatalog();});
    await page.locator('[data-demand="0"]').click();assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.upper_demand');
    await page.locator('[data-following="0"]').click();assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.upper_active');
    assert.equal(await page.locator('[data-zone-title="0"]').textContent(),'Upstairs');
    await page.evaluate(()=>{h.states['climate.upper']={...h.states['climate.upper'],state:'off'};card.hass={...h};});
    assert.match(await page.locator('[data-alarm-preview-detail="0"]').textContent(),/Heating is off/);
    await page.evaluate(()=>{h.states['climate.upper']={...h.states['climate.upper'],state:'heat',attributes:{...h.states['climate.upper'].attributes,morning_plan:{...alarmPlan,heat_needed:false,estimated_start:null,status:'at_target'}}};card.hass={...h};});
    assert.match(await page.locator('[data-alarm-preview-detail="0"]').textContent(),/At target now/);
    await page.evaluate(()=>{h.states['climate.upper']={...h.states['climate.upper'],attributes:{...h.states['climate.upper'].attributes,morning_plan:null}};card.hass={...h};});
    assert.equal(await page.locator('[data-alarm-preview="0"]').isVisible(),false);
    // The same recorded selection paints the main plot and medium History view.
    await page.evaluate(()=>{
      const callWS=h.callWS;
      const start=Date.now()/1000-1800;
      const schedule={binding_id:'morning_alarm',phase:'preheat',active:true,start,target:20};
      const reading=(offset,temperature,p)=>({lu:start+offset,s:'heat',a:{
        preset_mode:'sleep',current_temperature:66.5,temperature,rooms:{added:{schedule:p}}}});
      const readings=[reading(-7200,65),reading(-5400,68,schedule),reading(-2700,68,schedule),
        reading(0,68,{...schedule,phase:'active'})];
      // Delayed catalog refreshes must return the same history as the first draw.
      h.callWS=async msg=>{
        const result=await callWS(msg);
        if(msg.type==='history/history_during_period'&&msg.entity_ids.includes('climate.upper'))
          result['climate.upper']=window.withPreheat?readings:[readings[0]];
        return result;
      };
      window.warmupStamp=start-2700;
    });
    for(const [layout,width] of [['full',480],['medium',320],['full',280]]){
      await page.setViewportSize({width,height:1200});
      await page.evaluate(async layout=>{
        window.withPreheat=true;
        card.setConfig({layout,entity:'climate.upper',furnace:'binary_sensor.furnace'});
        card.hass=h;await card._loadCatalog();
        card._tab=layout==='medium'?'history':'overview';card._showPage();
      },layout);
      await page.waitForFunction(()=>!card._historyBusy&&!card._catalogBusy&&!card._catalogTimer);
      const plot=page.locator('[data-chart="'+(layout==='medium'?'0-target-history':'0-temperature')+'"]');
      await plot.evaluate(node=>card._selectGraph(node,window.warmupStamp,true));
      assert.equal(await plot.locator('.preheat-start').count(),1);
      assert.equal(await page.locator('[data-preheat-key]:visible').count(),1);
      assert.match(await plot.locator('.preheat-row').textContent(),/Alarm preheat by .*68°F/);
      assert.match(await plot.locator('.graph-tooltip').textContent(),/Prior target65°F/);
      assert.ok(await plot.locator('.graph-tooltip').evaluate(t=>t.scrollWidth<=t.clientWidth+1&&t.scrollHeight<=t.clientHeight+1));
      const stamp=await plot.getAttribute('aria-valuenow');
      await page.evaluate(()=>card._fetchHistory());
      assert.equal(await plot.getAttribute('aria-valuenow'),stamp);
      assert.match(await plot.locator('.graph-tooltip').textContent(),/Prior target65°F/);
      await plot.locator('.preheat-row').click();
      assert.equal(await page.evaluate(()=>more.at(-1).entity),'sensor.upper_ready_by');
      await page.evaluate(()=>{window.withPreheat=false;card._historyLast=0;card._historyRange=0;return card._fetchHistory();});
      assert.equal(await page.locator('[data-preheat-key]:visible').count(),0);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    }
    assert.deepEqual(errors,[]);
    console.log('PASS: all layouts, More Info, actions, auto discovery, changes, outages, focus, graph selection, editor and narrow screens.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
