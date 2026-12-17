# Solar gain

Open **Comfort Sense** in Home Assistant's sidebar, select a thermostat, then
choose **Settings → Solar gain**. This feature is off by default.

1. Select an **hourly weather forecast** with cloud cover or sunny conditions.
2. Select a **light sensor** for each room you want to include. Use illuminance
   measured in lux, positioned to see room daylight rather than lamp glare.
   Use a regularly reporting sensor: readings older than 15 minutes receive no
   solar credit. Reports with an unchanged value still count as fresh.
3. Turn on **Enable solar gain**, then **Review & save**. Outdoor temperature
   must already be configured under Heating.

The setting applies to the selected thermostat. Rooms without a light sensor
keep their ordinary controller. Turning solar gain off retains sensor choices.

## Learning and timing

The sun must be above the horizon, the hourly forecast and current weather must
support sunny conditions, and measured room light must rise above a night
baseline. A new installation may first wait for night observations. Assign the
light sensor and room lights to the same HA area to pause uncertain daytime
observations when lamps are on or unavailable.

Thermal identification learns heater strength, outdoor heat loss, internal
gains and sunlight together. Lux is an input to a learned relationship; it is
not converted to heating watts with a universal factor. Independent day and
night observations must confirm a prediction benefit before solar compensation
is used. Collecting observations does not mean the model is ready. Existing
accepted heat-loss models and fallback PI remain available while it learns.

The full model needs at least 48 hours and enough independent heating, daylight
and night observations; changing weather or indistinguishable effects can take
longer. Models without a detectable solar contribution retain ordinary thermal
control. Manual PID settings are not automatically changed by this feature.

## What changes when validated

Confirmed solar warmth reduces maintenance feedforward. PID continues to correct
temperature error, and temperature guards and minimum heater timing retain
priority. The current setpoint and saved preset temperatures are not edited.

Room exposure is learned by sun angle. Schedule and alarm calculations integrate
future solar heat at its predicted time of arrival, with zero incoming solar
heat before sunrise or after sunset. Today's room daylight must already be
confirmed before future solar credit is allowed, so a sunny forecast alone never
postpones pre-dawn warm-up. Missing light/weather data removes solar credit;
ordinary heating continues.

The page shows the saved input/learning status and estimated gain in **°C/hour**
or **°F/hour**. Existing room warmth and coast protection account for heat already
stored in the room after sunlight stops. Changing a sensor invalidates its light
calibration without discarding heater/PID learning. Average has its own validated
solar model; occupied groups combine their room models.
