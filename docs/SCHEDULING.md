# Schedules and morning comfort

[← Overview](../README.md) · [User guide](USER_GUIDE.md)

Comfort Sense plans heating from connected Home Assistant **Schedule helpers**,
**Scheduler** Comfort events, and phone alarms. A Ready by time is when you want
the room at temperature. Comfort Sense estimates when to start heating. Edit
schedule times in the original schedule editor.

## Use an existing Scheduler schedule

If you use the optional [Scheduler integration](https://github.com/nielsfaber/scheduler-component),
schedule the **Comfort** preset directly on your Comfort Sense thermostat.
Comfort Sense reads the next start from Scheduler and uses the thermostat's
saved Comfort temperature. Changes in Scheduler take effect on the next
control cycle. Scheduler still changes the preset at the deadline. Comfort
Sense checks the action's conditions and stops preheating if the schedule is disabled.

See upcoming deadlines under **Comfort Sense → Schedules → Next warm-up**.
Choose **Rooms to prepare** under **Warm-up settings** for Scheduler events and
phone alarms. If both need preheating at once, the earlier pending deadline goes first.
Ready by applies to heating. A lower scheduled target takes effect at its start time.

## Phone-alarm morning comfort

Open **Configure → Scheduling → Morning comfort from phone alarms**. Enable it,
select your phone next-alarm timestamp sensors, choose a target and room/Auto/Average,
and set the hold duration. For example: **68°F by the next alarm, hold 60 minutes**.
The default target is 20°C / 68°F. It is independent of the ordinary thermostat
target, which resumes when the hold ends. The earliest valid phone alarm wins.
No separate scheduler, custom card, or automation is needed.

Under Scheduling, **Associate an alarm with a person (optional)** lets you link each
phone to its HA `person` entity. Only alarms whose associated person is **home**
participate; unknown/unavailable presence excludes that phone. Repeat for the
other phone. Leave Person empty to remove a mapping. Without mappings, the
thermostat's overall home/away detection applies; it cannot distinguish which
owner is home. Owner mappings are shown in the form description when editing.

Use a dedicated room if you want the bedroom ready regardless of nighttime
occupancy history. Auto follows occupancy; Average warms the equal-room average.
Room protection still covers all rooms.

Alarms must have timezone-aware timestamps within the next 24 hours, or be within
the current hold period. The integration listens for changes to selected alarms
and owners, and checks again every 30 seconds. Before firing, changing an alarm
replans warm-up; clearing it or making it unavailable cancels that phone's plan.
After firing, the current event is retained until its hold ends even if the phone
clears it or advances to tomorrow. A second phone or snooze does not extend the
same day's morning session. Fired events and completed local days are persisted.
If an owner leaves home, their alarm stops participating. Selected clock-app alarms count only when their local deadline is inside the wake-up window; daytime naps inside that window are still indistinguishable from wake alarms. Android's Next Alarm
allow list should select your actual clock app:
[Companion alarm sensor documentation](https://companion.home-assistant.io/docs/core/sensors/#next-alarm-sensor).

Alarms have priority **10**; weekly helpers default to **0**. You can set a weekly
binding above 10 under its Advanced settings to override morning comfort.
If no valid alarm exists, native weekly schedules continue independently.
Off stays Off, confirmed Away suppresses schedules, and manual Boost takes
temporary priority. Shadow calculates plans without commanding the heater.
Heat/Off selection is restored after restart; an Off thermostat remains Off. New installs and the first upgrade from versions without saved HVAC mode need Heat selected once.

## When sensors reconnect

After startup or an integration reload, the first early start needs a complete
set of valid temperature readings. **Average** and **Auto** wait for all rooms.
A plan for one room waits only for that room's temperature sensors. Both also
wait for the outdoor temperature if configured. Stale readings and states
marked as restored do not count.

**Schedules** shows the missing inputs. **Ready by** keeps the deadline and
lists the missing inputs in `plan.waiting_for`. **Estimated heating start**
stays unknown until Comfort Sense can calculate the start. Once the readings
are available together, it recalculates and starts immediately if due, subject
to relay timing. There is no fixed delay. Later sensor outages follow normal
control rules.

While waiting, normal heating and room protection use the current target
and valid readings. The selected temperature source must still be available
for heat to run. If a sensor stays offline, the early start for that source is
skipped. The scheduled action or alarm hold still applies at its usual time.

## Learning and ready-by status

Normal heating observations identify each room's heat delivery delay, heating rate
and outdoor heat loss. Automatic PID tuning and the warm-up planner share those
validated models. Early PID-only tuning can begin during the first day after
six hours and three clear heating cycles; it does not enable learned arrival
predictions. Initially, a conservative fallback rate plans warm-up. A full model
needs at least 48 hours, 400 valid samples and 12 heating transitions, plus validation;
48 hours alone does not guarantee acceptance. Outdoor and relay observations are
required for learning. Manual PID remains available independently of preheating.

Preheating runs up to the deadline. A native Schedule block or phone alarm hold
then maintains its target until it ends. For Scheduler events, Scheduler applies
Comfort at the deadline and normal thermostat control resumes. **Ready by** and
**Estimated heating start** sensors show the selected plan or nearest future plan, its target,
confidence and reachability. Control status reports preheating versus scheduled
comfort. The ordinary **Active room** sensor continues to name the rooms controlled.
During preheating, the planner can raise ordinary PID demand to the estimated
duty needed for arrival. This also applies before a model is accepted: the
fallback heating rate is a full-output estimate, so a small maintenance duty
cannot silently replace the heat delivery that estimate assumes.
The measured coast cutoff, room guards, Off,
Shadow and relay minimum times still apply. Ordinary PID regulation resumes at
the deadline. This avoids predicting full-output warm-up while delivering only
a small maintenance duty.

If the selected room is already at its wake-up target, no early heat is needed.
The fallback planner no longer advertises a heating start in that case. **Ready
by** keeps the alarm time; **Estimated heating start** is empty until heat is
needed, or retains the start of an already-running warm-up.

## Morning warm-up controls

Open **Comfort Sense → Schedules → Phone alarm warm-up** to enable alarms, set
the **Wake-up temperature**, and select the alarm sensors. **Warm-up settings**
contains the shared **Rooms to prepare** setting.

- **Average of all rooms:** each configured room in this thermostat's zone has
  equal weight. Individual rooms can be warmer or cooler than the average.
- **Follow occupancy:** Auto chooses rooms from occupancy when warm-up starts.
- **A named room:** only that room determines the wake-up target. A warm bedroom
  does not request heating just because another room is cooler.

The **Next warm-up** preview shows the saved target, room selection,
ready-by time, and estimated heating start. When settings are edited, it requests
a save before showing a new heating estimate. **Warm-up settings** on the same
page contains the maximum lead time and the fallback heating rate.

Full, Medium, and Compact cards show upcoming valid alarms, including the target
and source. They distinguish planned heating, active preheat, current readiness,
and pauses such as Off, Shadow, a manual hold, Away, or Boost. Tapping the alarm
row opens More Info. Canceled or invalid alarms disappear; a bedtime event outside
the allowed wake-up window does not create a warm-up plan.

Successful uninterrupted real-heating arrivals with a validated model also record
arrival error and slowly adjust future model lead times for that temperature source.
Each arrival changes the correction by at most five minutes, bounded to ±30 minutes
overall and the maximum preheat limit. Shadow runs, unavailable inputs, interrupted
plans, protection overrides, command failures and overlapping independent-room plans
do not train these corrections. Source corrections persist across restart and reset
when the heater, outdoor sensor or room sensor signatures change. These estimates
cannot guarantee arrival when heating capacity or room protections prevent it.

## Create a schedule

1. Open **Settings → Devices & services → Helpers → Create helper → Schedule**.
2. Name it, such as **Weekday morning comfort**.
3. Drag blocks on the days you want. For example, Monday–Friday **07:00–09:00**.
4. Save it.
5. Open **Comfort Sense → Schedules → Weekly schedules** in the sidebar.
6. Choose **Connect schedule**, select the helper, and choose a room, **Auto** or
   **Average** and the target temperature. Save. **Ready when the block starts**
   is enabled by default.

Preheating is enabled by default. **The block start is the desired comfort arrival time.**
Comfort Sense estimates how early to start using the selected room's model, or
Average's model for Average control. The schedule block stays unchanged: 07:00 is
still the time you asked for comfort, even if warm-up begins at 05:00.

With preheat disabled, the target takes effect at the block start. At the block
end, ordinary Comfort/Sleep/occupancy control resumes. Schedules do not turn an Off
thermostat on. Confirmed Away suppresses scheduling, and manual Boost temporarily
takes precedence.

Saving schedule, alarm, or preset settings keeps a running Boost and its original
end time. Changing equipment or room sensor assignments can require a controller
reload. When the relay stops, its configured minimum off time applies.

## Scheduling settings

| Setting | Purpose |
|---|---|
| **Schedule helper** | Owns the weekly timing. Edit its blocks in HA Helpers. |
| **Temperature source** | A room, occupancy-based Auto, or the dedicated Average controller. |
| **Scheduled target** | Target for blocks without a temperature override, in your HA temperature unit. |
| **Warm up before a block starts** | Enable learned/fallback preheat to aim for comfort at the start. |
| **Priority (advanced)** | Default zero. Higher values win when separate schedules overlap. |
| **Block data temperature unit (advanced)** | Unit for any optional numeric temperature values in the helper's Additional data. |

**Scheduling → Advanced settings for [schedule]** contains priority and block-data units; the normal connection form has only five fields.

**Scheduling → Warm-up planning settings** controls maximum preheat and the fallback
warming rate. Both live in Scheduling, rather than equipment or room setup. Warming
rates follow HA's temperature unit; for example, 0.5°C/hour is 0.9°F/hour.

## Optional block overrides

A connected helper can use different targets or rooms in different blocks. Open a
block in HA's weekly editor and add optional **Additional data**, for example:

```yaml
temperature: 70
temperature_unit: "°F"
source: Living Room
```

Another block might contain:

```yaml
temperature: 65
temperature_unit: "°F"
source: Average
```

Without these fields, the binding's target and source are used. A block temperature
without an explicit unit uses the binding's selected **Block data temperature unit**.
That unit is saved so a later HA unit-preference change does not reinterpret old
schedule data. Sources can be Auto, Average, or an exact configured room name.

Comfort Sense reads the complete weekly schedule using HA's `schedule.get_schedule`
action. This makes preheat possible before the helper switches On. Changes are
picked up on schedule state/attribute changes, and the weekly definitions refresh
at least once a minute. No other thermostat automation is needed.

## Overlap, overnight blocks and daylight saving

Home Assistant rejects overlapping blocks within one helper. To cross midnight,
create touching blocks on consecutive days, such as **22:00–24:00** and
**00:00–05:00**. Comfort Sense accepts HA's midnight representation.

Across connected helpers, the highest-priority plans win. Equal-priority plans for
separate individual rooms share heat using the largest room demand. Mixed Auto,
Average and individual-room sources choose a deterministic winner; use distinct
priorities when you want an explicit preference. Within a helper, preheat can
anticipate a higher target in the next touching block.

Times use HA's configured timezone. Nonexistent spring-forward times roll forward;
repeated autumn times use the first occurrence. Preheat remains bounded by the
configured maximum and actual heating capacity. A reachable plan is an estimate,
not a promise that weather changes cannot affect the arrival temperature.

## Upgrading old morning settings

The 0.1 room-level morning settings are removed from room configuration. Any enabled
morning plan migrates into an independent schedule binding so timing and targets
continue to work. It is labelled **migrated** in Scheduling.

To edit its timing with HA's weekly grid, create a Schedule helper with equivalent
blocks, then edit the migrated binding and connect that helper. Room IDs, comfort
targets, PID gains and stored learning data are preserved. Disabled old morning
fields are simply removed. You do not need to delete or recreate the integration.

The [official Schedule helper documentation](https://www.home-assistant.io/integrations/schedule/)
explains its weekly editor, Additional data and native actions.

## Wake-up window and Samsung Sleep mode

By default, Comfort Sense accepts phone alarms from **03:00 up to 12:00**
in Home Assistant's time zone. That excludes a bedtime event at 11:30 PM.

Samsung Clock can also report the **end** of Sleep mode inside the wake-up
window. Comfort Sense skips events exactly three seconds past the minute
(for example, 06:00:03) when the sensor's `Package` is
`com.sec.android.app.clockpackage`. A 06:00:00 alarm still counts. No extra
helper is needed. Other apps, sensors without a package and weekly schedules
are unaffected by this check.

This pattern is a heuristic. A real Samsung alarm at exactly three seconds
past the minute would also be skipped. Look under **Ready by → Attributes →
ignored_alarms** for the reason and local time. A skipped event does not
start a hold or prevent a later wake-up alarm from taking effect that day.

Change the range under **Configure → Scheduling → Wake-up alarm time window
(advanced)**. Start is inclusive and end is exclusive. Overnight ranges are
supported for other work patterns. Start and end must differ. All phones use the
same window. Ordinary morning setup remains unchanged.

The window applies to the alarm time. A valid 06:00 wake alarm can still start
heating before 03:00 if its learned model needs that lead.
A valid alarm's hold can continue after noon. Weekly Schedule helpers are not
filtered, so they can provide a fallback regardless of the phone's reported alarm.
The **Control status** sensor also lists ignored alarms and their local times.

Android exposes only the next scheduled alarm. While a Sleep mode event is next,
the later wake alarm may not be visible. The filter cannot recover that hidden
time or guarantee that the phone will publish it before the required preheat
start. Once the phone advances to the actual morning alarm, Comfort Sense plans
from that deadline. Use a weekly schedule when you need a reliable fallback.
