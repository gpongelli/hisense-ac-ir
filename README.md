# Hisense AC Infrared

Home Assistant custom integration for Hisense air conditioners over infrared,
built on the native [`infrared`](https://www.home-assistant.io/integrations/infrared/)
emitter abstraction (ESPHome, Broadlink, MQTT, and any other emitter integration
that exposes IR emitters).

> This project is not affiliated with, endorsed by, or supported by Hisense.

## Features

- **Climate entity** — power on/off, HEAT / COOL / DRY / FAN_ONLY, target
  temperature 16–30 °C in 1 °C steps, fan AUTO plus five speeds, and vertical
  and horizontal swing.
- **Five switches** — Quiet, Eco, Sleep, Super, and Hi.
- **State restored after restart** — the last requested state and function flags
  are saved and restored when Home Assistant starts again.

How the function switches interact:

- **Quiet**, **Eco**, and **Sleep** force the lowest fan speed while any of them
  is on.
- **Super** overrides the current settings: in HEAT it forces 30 °C and AUTO fan;
  in any other mode it forces COOL, 16 °C, and the highest fan speed.
- **Hi** does not change any other setting.
- Changing the fan clears Super, Quiet, Eco, and Sleep. Changing the mode or the
  temperature clears Super.

## Requirements

- Home Assistant **2026.9.0** or newer.
- An **infrared emitter** already configured in Home Assistant through an
  integration that provides entities in the `infrared` domain.
- A Hisense air conditioner compatible with the **RCH-RZY1-0** remote (the
  21-byte Hisense IR protocol implemented by this integration).

## Installation (HACS)

1. In Home Assistant open **HACS → Integrations**.
2. Open the menu (⋮) and choose **Custom repositories**.
3. Add `https://github.com/gpongelli/hisense-ac-ir` with category
   **Integration**.
4. Search for **Hisense AC Infrared** in HACS and install it.
5. Restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services**.
2. Choose **Add Integration** and search for **Hisense AC Infrared**.
3. Select the infrared emitter that points at the air conditioner and submit.

The integration creates one device named after the selected emitter, with one
climate entity and five switches. To change the emitter later, use
**Reconfigure** on the integration entry.

## Entities

| Entity | Description |
| --- | --- |
| `climate.hisense_ac` | Power, mode, target temperature, fan speed, vertical and horizontal swing. |
| `switch.quiet` | Quiet function. |
| `switch.eco` | Eco function. |
| `switch.sleep` | Sleep function. |
| `switch.super` | Super function. |
| `switch.hi` | Hi function. |

Entity IDs may differ if you rename the device or the entities.

## Limitations

- **One-way infrared.** The integration only transmits; it never receives or
  decodes IR, so it cannot read the real state of the unit.
- **Assumed state.** Home Assistant shows the state that was last sent, not a
  measured state. Changes made with the physical remote are invisible until you
  send a command from Home Assistant.
- **No AUTO operating mode.** The Hisense remote does not provide one, so the
  climate entity offers OFF, HEAT, COOL, DRY, and FAN_ONLY only.
- **16–30 °C.** Although the protocol can encode 31 °C, the physical remote stops
  at 30 °C, so the entity exposes the same range.
- **DRY and FAN_ONLY use 23 °C internally.** The target temperature remains
  visible in Home Assistant, but the transmitted frame uses the fixed 23 °C value
  required by the protocol in these modes.
- **Swing is an optimistic toggle.** The protocol does not transmit the swing
  state; the integration tracks it locally and toggles it.
- **No physical-remote sync.** There is no receiver, so button presses on the
  remote do not update Home Assistant.

## Publishing checklist (maintainers)

1. Create the public GitHub repository `gpongelli/hisense-ac-ir`.
2. Set the repository description and topics, for example `home-assistant`,
   `hacs`, `hisense`, `air-conditioner`, `infrared`, `climate`.
3. Push the code, including the HACS and hassfest validation workflow.
4. Create the GitHub release **v0.1.0** (tag `v0.1.0`).
5. Submit the repository to the HACS default store by opening a pull request
   against [hacs/default](https://github.com/hacs/default) and adding it to the
   integration list.

## License

MIT — see [LICENSE](LICENSE).
