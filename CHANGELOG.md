# Changelog

## 0.9.9a4

- Home Assistant now awaits the thermostat shutdown handler on its event loop. This fixes a thread error that could skip the final save of learned models and controller state.
- The last accepted gains survive a shutdown during an automatic tuning trial. The next run starts a fresh evaluation.
- Includes the integral and tuning improvements from 0.9.9a3. Restart Home Assistant after installation. The outgoing version may still log the previous shutdown error during this upgrade.

## 0.9.9a3

- Automatic P/I changes now preserve accumulated temperature error. A separate, temporary adjustment smooths the change in heat demand and fades after the learned delivery delay.
- New model fits wait for an active control trial to finish. Unaffected rooms keep learning. A trial without both heating and idle observations returns to the previous gains.
- The Learning view identifies ongoing trials. Download diagnostics to see the integral and temporary gain adjustment separately. A matching short restart ages the adjustment using elapsed time.
- The PI formula, manual settings, room protection and relay minimum times are unchanged. Restart Home Assistant after installation. Existing accepted models and sensor assignments carry over.

## 0.9.9a2

- **Rooms** shows the raw mean or median and the spread between sensors. Temperature differences across a room or between heights are informational. They no longer trigger a persistent warning on Overview.
- With two thermometers, Adaptive keeps their equal-weight midpoint as its reference. The faster thermometer helps track changes. The controller leaves both sensors' calibration intact.
- Includes the Adaptive, Average and Median choices, paired prediction scores and earlier heating response from 0.9.9a1. Restart Home Assistant and refresh the console after updating.

## 0.9.9a1

- Select multiple temperature sensors in **Comfort Sense → Rooms**. New rooms use Adaptive to follow faster changes and soften delayed sensor jumps. Average and Median are available. Existing multi-sensor rooms keep Median on upgrade.
- See which sensor supplies the trend, persistent disagreements, and raw versus adaptive prediction errors in the console. A verified two-sensor HA mean or median can contribute matching history when switching to the original sensors. The helper stays intact.
- While a room is learning, automatic control can borrow a limited outdoor baseline from the validated Average model. A sustained drop below target can bring a small heat request forward. The controller counts that heat toward future demand and respects the existing minimum on and off times.
- Restart Home Assistant after installing, then refresh the console. Review the [room setup guide](docs/USER_GUIDE.md#choose-which-rooms-matter) before changing sensor assignments.

## 0.9.8a4

- The heating target on Full, Medium and Compact cards responds to each + or − tap immediately. **Setting…** appears until Home Assistant confirms the change.
- Keep tapping while a request is in progress. The card sends the latest target next, independently for each thermostat. Failed or unconfirmed changes return to the reported temperature with a message.
- Refresh your dashboard after updating. This change leaves presets, manual hold duration, PID learning and minimum relay times unchanged.

## 0.9.8a3

- Distinguish Ready by preheating from ordinary target changes on the temperature graphs. A purple line with a diamond shows the temporary heating goal. Amber dashes keep the previous target visible when recorded.
- Tap or hover to check the alarm or schedule deadline. The orange furnace shading still shows actual operation when a furnace sensor is configured.
- This card update uses existing history. Heating behavior, settings and learned models are unchanged. Refresh the dashboard after the updated card resource loads.

## 0.9.8a2

- Fix premature Ready by heating after a restart or integration reload. Schedules and alarms wait for the required temperature readings before calculating an early start. This prevents a partial average from locking in a longer warm-up.
- Keep the deadline visible while temperatures return. The Schedules page and alarm preview identify missing inputs. Once readings are complete, the thermostat recalculates and starts preheating if due.
- Normal PID heating and cold-room protection keep using the current target and valid readings. Scheduled changes at the deadline, warm-room protection and relay timing remain in effect.
- Update through HACS with prereleases enabled and restart Home Assistant. Existing settings and learned models are preserved.

## 0.9.8a1

- Add **Guest mode** for overnight stays. During Sleep, the thermostat gives the Sleep room and guest room equal weight even when motion stops. It keeps your Sleep temperature and uses the existing group PID controller.
- Choose the two rooms under **Comfort Sense → Settings → Presets**. Save once, then use the **Guest mode** switch on the thermostat device for future visits. The setting survives restarts and only affects Sleep.
- If a bedroom loses its temperature reading, the other bedroom takes over. Ready by plans, daytime occupancy and room protection keep their usual behavior.
- Update through HACS with prereleases enabled and restart Home Assistant. Guest mode defaults to off.

## 0.9.7a2

- Ready by skips likely Samsung Clock Sleep mode events exactly three seconds past the minute. For example, 06:00:03 is skipped and 06:00:00 still counts. This check only applies when the phone identifies Samsung Clock as the source.
- Skipped events cannot start a morning hold or use up the day's wake-up. Other phones and schedules can still trigger preheating. The Ready by sensor shows the reason and local time in `ignored_alarms`.
- Samsung does not label these events. A real Samsung Clock alarm at exactly three seconds past the minute would also be skipped. Android may keep a later alarm hidden until the earlier event passes. See the [scheduling guide](https://github.com/spikked27/Comfort-Sense-Thermostat-HA/blob/v0.9.7a2/docs/SCHEDULING.md#wake-up-window-and-samsung-sleep-mode).
- Update through HACS with prereleases enabled, then restart Home Assistant. Existing alarm sensors and wake-up windows work without additional helpers.

## 0.9.7a1

- Use existing Scheduler Comfort actions as Ready by deadlines. Comfort Sense reads upcoming times and conditions from Scheduler, so edits take effect automatically. Native Home Assistant Schedule helpers and phone alarms still provide deadlines.
- Apply Ready by to heating. A lower target takes effect at the scheduled time. See upcoming plans and estimated heating starts on the Schedules page.
- Save schedule, alarm, preset and other routine settings without unloading the thermostat or interrupting an active heat call. Boost keeps its original end time across routine saves and required reloads. Minimum relay on and off times still apply.
- Update through HACS with prereleases enabled, then restart Home Assistant to load the new version.

## 0.9.6a1

- Redesign the sidebar for phones with visible navigation, a compact thermostat overview, expandable room editors and a focused Settings page.
- Save ordinary edits in one step. Heater activation still requires confirmation. Live refreshes preserve open sections, scroll position and entity searches.

## 0.9.5a1

- Add optional heat sources under Heating. Choose an on/off entity or power sensor and the rooms it warms. Comfort Sense observes sources such as shared furnaces, fireplaces and appliances.
- Learn extra warmth separately from the thermostat's own heating. A source must improve independent predictions before its gain can reduce baseline heat demand.

## 0.9.4a1

- Show Auto Away on thermostat cards while home presence is setting the Away target.
- Use the existing manual hold duration for any preset selected while nobody is home, including presets selected by automations. Automatic Away resumes at expiry if the home is still empty.
- Add a Vacation preset that holds an adjustable temperature across restarts and pauses automatic Away, schedules and alarm warm-up until you select another preset.

## 0.9.3a1

- Add a Learning tab to the Comfort Sense sidebar with live PID, outdoor compensation and solar status, sample counts, validation error and tuning progress for each room and Average.
- Collapse learning and compensation details by default on Full cards. Expanded cards retain their disclosure state through live updates and thermostat discovery.

## 0.9.2a1

- Add a room light sensor reporting setting for sleepy sensors. Change-only readings remain usable for up to 24 hours while Home Assistant marks the sensor available. Regular-reporting sensors retain the freshness check.
- Open dedicated live details from each Full card learning tile. Show PID validation and tracking, outdoor temperature and heat-loss evidence, solar training samples and sensor status, and the sunlight reduction applied to the heating baseline.

## 0.9.1a3

- Clean up the Full-card popup after native Escape or scrim dismissal, including HA versions that retain the host’s reflected open attribute. Keep delayed close events from replaced dialog instances isolated.

## 0.9.1a2

- Open the packaged thermostat popup through HA’s reflected dialog attribute so lazy component loading cannot shadow its reactive open property.
- Support Card Mod’s dialog update hooks by forwarding them to the native HA dialog, and ignore closing events from a replaced dialog instance.

## 0.9.1a1

- Add per-room selection of artificial lights that affect the illuminance sensor. Automatic HA-area detection remains available; a selected empty list disables artificial-light blocking. Preserve heat-loss/PID learning when light selections change and invalidate only the affected solar calibration.
- Add Solar gain, PID confidence, Solar confidence and Outdoor confidence to Full cards. Confidence describes validated models and tracking stages, not a statistical accuracy percentage. Average solar gain uses its own accepted controller model.
- Stretch separate Full cards to match their grid row without room-count padding. Retain dynamic room discovery, focus and selected graph readings during updates.
- Add an optional clean Compact overview that opens a packaged Full-card popup with dynamically discovered thermostat tabs. Native HA manages dialog stacking, More Info, closing and focus; no extra popup integration is required.
- Explain rejected model updates while keeping the previous accepted model. Future rejection messages identify the failed validation gate without relaxing its thresholds.

## 0.9.0a1

- Add an opt-in Solar gain page in the Comfort Sense sidebar console: one enable switch per thermostat, an hourly weather source, and optional illuminance sensors for configured rooms. Disabling retains selections. Sensor pickers filter by domain and illuminance class/lux units; server-side validation rejects incompatible inputs.
- Require astronomical daylight, a sunny hourly forecast/current weather, and a measured increase over each room's night light baseline. Lights assigned to the illuminance sensor's HA area pause uncertain daytime observations. Missing or stale inputs receive no solar credit.
- Identify solar contribution jointly with heater strength, outdoor heat loss and internal gains; require independent day/night validation and improvement over a model without sunlight. Use a lower confidence bound and avoid extrapolating beyond observed light levels. Continue ordinary thermal learning for rooms without a measurable solar benefit.
- Apply validated solar gain to maintenance feedforward and time-resolved schedule/alarm forecasts, including Average and occupancy groups. Do not reduce overnight/pre-sunrise heating speculatively: current room daylight must first be confirmed. Sunset/future cloud intervals receive no incoming solar heat. Existing PID, temperature protection and minimum run/off timing remain in charge.
- Preserve heat-loss/PID learning and user intent when solar settings change; invalidate only the affected room's light calibration and Average calibration. The GUI distinguishes saved learning status from unsaved edits, preserves input focus and open details through live updates, and shows estimated gain in the user's temperature unit per hour.

## 0.8.8a1

- Render a single selected thermostat as an individual Home Assistant card, with its own boundary, Comfort Sense branding, Controls/History navigation and native Sections sizing. Full, Medium and Compact remain available; existing combined dashboards remain compatible.
- Size setpoint controls to the available card width, reserve space for decimal Fahrenheit targets, wrap long zone names and stack readings on narrow cards. Remove the need for dashboard font overrides.
- Continue discovering configured rooms, names and sensor assignments from Comfort Sense. Preserve page, focus and pinned history readings through live updates and room changes.

## 0.8.7a1

- Add a per-thermostat Minimum occupied time setting, entered in minutes in the device Configuration section and Rooms → Room behavior. New and upgraded thermostats default to 5 minutes within their selected occupancy history window.
- Filter each room independently before Auto selection and grouping; fall back to the dedicated Average controller when no room qualifies. Explicit room/average selections, alarm and weekly schedules, Away detection and all temperature guards remain available.
- Keep raw occupancy history visible. Room sensor attributes show occupied minutes and eligibility; Full and Medium cards show a tappable minimum-time summary and mute below-minimum scores. Live updates retain page, focus, expanded sections and graph selections.
- Validate the minimum against the history window and preserve its duration when reaction time changes. Add control, HA persistence and browser regressions for pet-like activity, grouping boundaries and Average warm-up forecasts.

## 0.8.6a1

- Show forthcoming alarm warm-up on Full, Medium, and Compact cards, including the selected room or Average, wake-up target, estimated start, readiness, and pause reasons. Alarm rows open native More Info and clear when plans are canceled or expire.
- Make morning room selection, target, and alarm sensors visible together in Scheduling. Move shared warm-up limits beside schedules, keep advanced filtering separate, and distinguish saved timing from unsaved edits.
- Stop advertising fallback heating starts when the selected room is already at target. Publish a read-only morning plan for diagnostics and card previews, including when Off or a temporary override suppresses heat.
- Deliver the heat assumed by fallback arrival estimates: during active preheat, request the deadline-based minimum duty while ordinary PID, coast protection, room limits, Shadow mode, and relay dwell limits continue to apply.
- Add regression coverage for warm-room readiness, Average wake-up preheating before the alarm, pause/cancellation behavior, all card sizes, and configuration usability.

## 0.8.5a1

- Package the Comfort Sense dashboard card with Full, Medium, and Compact layouts and a native HA visual editor. Existing tablet, wall, and summary configurations remain compatible.
- Discover room names, sensor assignments, zone controls, and outdoor temperature from the integration. Keep current room displays and history legends consistent through configuration changes and temporary outages.
- Open native More Info from entity readings, room temperatures and occupancy, heat demand, PID tuning status, heating state, equipment indicators, graph legends, and tooltip values. Keep direct controls for temperature, presets, power, and room selection.
- Register and version dashboard resources automatically for storage-managed dashboards, migrating the previous standalone card URL. Include preview images and a YAML resource option.
- Preserve navigation, focus, and pinned graph readings during live updates. Add browser coverage for all layouts and isolated HA coverage for discovery, permissions, and resource migration.

## 0.8.4a1

- Start automatic model-gain adoption with up to 50% increases (25% decreases), tapering toward 5% as successful closed-loop tracking accumulates. Revisit full physical models hourly during establishment and every six hours after refinement. Calendar age alone does not earn confidence.
- Automatically refine proportional and integral response together after a validated full model, confirmed heating/cooling and a stable-target window long enough for the measured delivery delay. Evaluate feedback adjustments over a separate delayed-response window; roll back worsening trials and use smaller subsequent steps. Preserve model-derived integral time and bounded control authority.
- Keep accepted automatic adjustments and tracking confidence across compatible restarts, while restarting observation windows and discarding incomplete trials. Manual modes, Shadow/Off, unavailable inputs, failed actuation, preheat overrides and changing room membership cannot silently train the active controller.
- Report Establishing control, Refining control and Fine tuning in the thermostat diagnostic, with the current adjustment bound, tracking evidence, pending evaluations and rejected adjustments. A validated physical model does not mean control learning has finished.
- Begin bounded automatic room and Average PID tuning from validated local heating responses during the first day. Early fitting becomes eligible after six hours and three heating cycles, retries hourly, and retains independent validation; elapsed time alone never guarantees acceptance.
- Keep fuller outdoor heat-loss and arrival models behind the existing 48-hour validation gates. Select response speed from delivery delay rather than a potentially multi-day cooling time constant. Manual tuning choices remain unchanged.
- Update PWM allocations while a call is running. Increasing demand extends the call, 100% continues across windows, and observed on-time accounting preserves minimum on/off protection and carried timing debt. PID remains active throughout.
- Pause thermal identification in Shadow mode and exclude Off, failed-command and uncontrolled legacy observations. Retain existing models, sensor configuration, occupancy history, schedules and branding.
- Expose early/full tuning stages and preserve matched early tuning across restart. Restart HA after updating to activate Python changes.

## 0.8.3a2

- Add one enabled PID tuning status diagnostic sensor per thermostat, including Average and occupancy groups. Report Learning, Early tuning, Validated, Manual, Mixed or Paused without changing heating control.
- Expose observation readiness, accepted-model validation results and current outdoor compensation. Keep collection readiness separate from tuning accuracy; 100% readiness does not mean a candidate passed validation.
- Show outdoor temperature and prediction-rate RMSE in HA's temperature units. Retain accepted models when a later fit is rejected, and explain missing inputs, incomplete Average membership and expired models.
- Restart HA after updating to load the new sensors. Existing tuning, presets, relays and branding are preserved.

## 0.8.3a1

- Reconstruct each room's rolling occupancy window from Home Assistant Recorder after a restart or configuration reload. Room scores and grouping retain recorded occupied time instead of starting from zero.
- Combine multiple occupancy sensors as occupied when any is on, counting overlapping time once. Retain up to one hour for Fast, Medium and Slow reaction windows.
- Save bounded, timestamped recent occupancy as a fallback when Recorder is unavailable. Ignore incompatible sensor sets, expired history and unobserved downtime.
- Keep existing PID tuning, saved presets, manual holds, relay protection and project branding. Restart HA after updating to activate the Python changes.

## 0.8.2a1

- Thermostat dial changes start a temporary Manual hold (one hour by default) and preserve every saved preset temperature. Change the duration in Configuration or Preferences.
- Preserve the original hold deadline across restart; resume the underlying preset and native schedules at expiry. Selecting a preset or Off cancels the hold.
- Migrate a legacy Comfort dial override into a one-time hold while retaining the configured Comfort preset.
- Replan PWM when a target or room source changes. A cold new request can borrow one minimum pulse and repay its duty budget in later cycles. Minimum on/off times and all safety limits remain authoritative.
- Reserve a full minimum run after off protection so an allocated pulse cannot expire before heating is allowed to begin.
- Publish alpha releases from the exact main commit only after validation passes. Restart HA after updating to activate the Python changes.

## 0.8.1a1

- Preserve expanded and collapsed sections during live HA state updates, periodic refreshes, settings edits and tab navigation.
- Retain scroll position and focused disclosure headings across refreshes; keep view state separate for each thermostat and use stable room/schedule IDs.
- Add a browser regression that reproduces the original failure, exercises the actual 15-second timer and verifies settings/navigation isolation.
- No thermostat configuration or heating behavior changes. Restart HA after updating to load the corrected console module.

## 0.8.0a1

- Reorganize Overview around one operating status, next action, compact temperature/source strip and required/optional connection tiles.
- Put room sensor selection and heater connection first on their settings pages, with live input readiness and required/optional labels.
- Start Schedules with a routine summary and show days shared by external preset schedules; keep advanced alarm and weekly settings expandable.
- Rename Equipment to Heating and Advanced to Preferences; group presets into compact tiles and collapse optional behavior, protection, PID and fallback settings.
- Show protection timing in minutes and alarm readings in HA's local time zone; keep all five navigation labels visible on mobile.
- Preserve household configuration, heating behavior, learned models and original branding. Restart HA after updating to load the new console module.

## 0.7.1a1

- Keep the console navigation and save bar inside the viewport when HA's custom-panel container has no definite height.
- Correct the empty Sleep-room label to "Use thermostat source" in both editors; existing selection behavior is unchanged.
- Add a browser regression for the actual HA container layout. No household configuration is migrated or changed.

## 0.7.0a1

- Bundle a themed administrator console in HA's sidebar and integration configuration page.
- Add an overview of active rooms, effective target, heat demand, relay feedback and setup blockers.
- Edit rooms with searchable typed entity pickers and live sensor readings; automatic tuning stays the default.
- Configure native Schedule-helper bindings and phone alarms in a separate visual scheduling section.
- Show connected external Scheduler schedules and explain timed Boost behavior.
- Validate reviewed drafts atomically, reject stale edits and require confirmed relay availability before enabling active control.
- Preserve original branding, room IDs, compatible learning and manual-entity preferences.
- Expose outdoor temperature and the learned heat-loss feedforward status/coefficient in thermostat attributes.
- Add real HA console, authorization, unit-conversion and browser/mobile regression coverage.

## 0.6.1a1

- Defer saved PID compensation validation while startup entities are unavailable or stale.
- Preserve the original cache timestamp across additional restarts; total age remains capped at 15 minutes.
- Require all relevant cached room inputs and configured outdoor/Auto occupancy sources before comparing control context.
- Reject HA restored placeholders as confirmed relay or temperature feedback.
- Preserve immediate Off/protection/source-change resets and minimum-off furnace protection.

## 0.6.0a1

- Preserve maintenance PID compensation on target increases; shed positive bias after larger setbacks.
- Recover bounded integral compensation only through brief restarts with matching source, equipment, gains and fresh temperature context.
- Keep Off, protection cutoffs, stale data and changed room/group selection as reset boundaries.
- Add on-demand anonymized PID diagnostics and concise demand limiting/restart-memory status attributes.
- Add whole-runtime multi-day thermal simulations for occupancy groups, schedules, Away, weather and restart behavior.

## 0.5.3a1

- Persist Heat/Off selections immediately and restore them after restart or integration reload.
- Resume only user intent; discard old relay pulses and wait a fresh minimum-off interval after observed Off.
- Confirm a still-on relay is Off before resuming; unavailable sensors, warm-room limits and Shadow remain authoritative.
- New/legacy installations without a saved mode start Off; changing the relay or Shadow mode also requires re-enabling Heat.
- Document timing protections under Configure → Advanced → Relay timing and safety.

## 0.5.2a1

- Accept wake-up alarms only inside a configurable local-time window, default 03:00–12:00.
- Ignore Samsung Clock bedtime/Sleep mode events outside that window, including restored holds.
- Add an Advanced wake-up window editor without adding fields to ordinary morning setup.
- Explain ignored alarms in Control status and Ready by diagnostics.
- Preserve valid wake-up holds across the end of the allowed window; native schedules and early preheat remain independent.

## 0.5.1a1

- Add Temperature Preset Comfort to the device Configuration controls.
- Group all four preset temperature controls under the Temperature Preset name prefix.
- Synchronize Comfort with the thermostat dial and persist edits without interrupting active presets or schedules.
- Preserve existing Away/Sleep/Boost entity IDs on upgrade.

## 0.5.0a1

- Default new room and Average controllers to automatic validated PID tuning; preserve explicit existing choices.
- Hide manual PID number entities by default while retaining Advanced editing and service access.
- Replace separate room warm/cold controls with one overall Room protection buffer.
- Add earliest-home-phone alarm deadlines, owner associations, cancellation, persisted holds and one morning session per local day.
- Share native schedule preheating, safety, Away/Boost priority and learned models with morning alarms.
- Latch preheating through arrival and maintain targets until the hold/block ends.
- Add Ready by and Estimated heating start sensors and bounded learned arrival corrections.

## 0.4.0a1

- Auto groups similarly occupied rooms using configurable relative tolerance, default 30%.
- Control the equal-room group temperature with a dedicated PID and reset history on membership changes.
- Add per-room warm/cold buffers; warm cutoff overrides cold recovery when shared-zone goals conflict.
- Add live Configuration entities for reaction, grouping, buffers, tuning and preset temperatures.
- Persist entity settings without unloading the active thermostat or resetting occupancy timing.
- Convert Fahrenheit buffers as differences, not absolute temperatures.


## 0.3.0a1

- One thermostat setpoint follows the winning room in Auto; remove obsolete room targets.
- Fast/Medium/Slow reaction uses 10/30/60-minute moving occupancy windows.
- Add Active room and per-room occupancy sensors for dashboard status/history.
- Reduce basic setup to six fields and room setup to four; move optional settings to Advanced.
- Show manual gains only when selected; simplify schedule connections.
- Expose heat-demand cycle length and nominal on-time for clearer diagnostics.
- Migrate existing entries and the saved main setpoint while preserving room IDs and learning.

## 0.2.0a1

- Show Comfort Sense in Integrations instead of classifying it as a Helper.
- Use HA's Celsius/Fahrenheit preference for setup targets and room number controls.
- Replace room-level morning fields with separate native Schedule-helper bindings.
- Read future weekly blocks for preheat, with per-block source/target overrides and priority.
- Migrate existing entries and enabled morning plans without changing room IDs or stored targets.
- Preserve learning observations across restart before a thermal model has been accepted.
- Add migration, Fahrenheit read/write, weekly schedule and HA integration-list tests.

## 0.1.0a1

Added a generated logo, bundled HA brand icons, a direct HACS installation button,
and user-facing installation and usage guides. Release packaging includes icons.

Initial experimental integration: configurable rooms and sensors, gradual occupancy
priority, per-room manual/automatic PID, independent Average PID and model, Away
and timed Boost, weekday room warm-up deadlines, passive slow-system identification,
relay guards, shadow observations, diagnostic entities, setup/options flow and tests.

39 core/runtime tests and six real HA integration tests pass in Linux CI.
Field commissioning and comfort-performance validation remain pending.
