# SpinFX Companion

![SpinFX](custom_components/spinfx/brand/icon.png)

Bring your SpinFX lighting into Home Assistant. Tap a scene on your dashboard, dim the bedroom strip without touching the lounge, or get a notification if the connection to a WLED controller stays slow.

**SpinFX Companion 1.5.1** is a community integration for **Home Assistant 2026.11.0 or later**. It needs the [SpinFX app](https://github.com/Him-696/SpinFX) version 1.4.0 or later on the same Home Assistant host. The app listens to audio, renders effects and sends light frames. The companion adds Home Assistant entities for dashboards, scenes, scripts and automations. Both projects have their own updates.

## What changed in 1.5.1?

The setup guide now separates Marketplace updates from lighting app updates. New tests cover preset recall with SpinFX app 1.5.0-beta.2. Existing entities, actions and connection settings stay the same.

## Already using SpinFX?

For the new **Sound mix** and **Creator** controls, update the **SpinFX app** to [1.5.0-beta.2](https://github.com/Him-696/SpinFX/releases/tag/v1.5.0-beta.2). This community beta adds five music signals alongside the four original bands. Use the Companion **Preset** selector to recall those mixes from a dashboard.

If you installed app 1.3.0, 1.4.0 or 1.5.0-beta.1 from the Home Assistant app repository, keep your existing branch. App 1.3.0 needs an upgrade before it can connect to Companion. Companion 1.5.1 continues to support app 1.4.0. You can stay on that version if you prefer to skip the lighting beta.

1. Save your drafts. Back up Home Assistant including **SpinFX and its data**. Keep that backup for rollback.
2. Open [Settings → System → Updates](https://my.home-assistant.io/redirect/updates/) and select **SpinFX** for the lighting app. Use **Check for updates** if needed. Keep the same installation and branch, including `candidate-1.4.0` if you used it. Adding a second repository creates a separate app with its own data. A local ZIP installation needs a [manual upgrade](https://github.com/Him-696/SpinFX#switching-installations).
3. Choose **SpinFX Companion** separately for the Marketplace integration and follow any restart prompt. Updating Companion leaves the app version unchanged. If you added Companion by link, keep GitHub connected in Marketplace for update checks.
4. With Companion 1.5.0 or later, open **Settings → Devices & services → SpinFX Companion → SpinFX**. Check **Running app version** under Diagnostics. Compare it with the version beside the logo inside SpinFX.

For an optional message under **Notifications**, [import the SpinFX update blueprint](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FHim-696%2FSpinFX%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fspinfx_updates.yaml). Create an automation, select the app update entity, Companion update entity or both, then run the actions once to check pending updates. The automation never installs anything.

## First installation

If you already have the app running, continue with Companion setup.

1. [Add the SpinFX app repository](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FHim-696%2FSpinFX) on Home Assistant OS. Go to **Settings → Apps** and check the version on the SpinFX page. If it offers 1.4.0 or newer, install **SpinFX** and start it. Enable **Start on boot** if you want it available after a restart.
2. Open SpinFX. In **Outputs**, configure a controller, give it a short descriptive name and check the strip length or matrix dimensions. Select an input under **Audio**.
3. In **Studio**, choose a look and save it as a preset. With app 1.5.0-beta.2, try **Sound mix → Solo** next to Bass, then add Beat. You can also use **Creator → Sound** to give each layer its own inputs. Finish saving edits before changing the same output from Home Assistant.

<!-- ha-marketplace:exclude-start -->

## Install the companion

[![Open SpinFX Companion in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Him-696&repository=SpinFX-Companion&category=integration)

You can use the repository link before this integration appears in catalog search. Alternatively, open **Settings → Marketplace → Add from link**, enter `https://github.com/Him-696/SpinFX-Companion` and select **Add**. If prompted, connect GitHub to Marketplace and choose **Integration**. Open the repository, select **Install** and follow any restart prompt.

This repository contains the Home Assistant integration. Use the separate app repository above for the lighting engine.

<!-- ha-marketplace:exclude-end -->

## Connect to SpinFX

[![Set up SpinFX Companion](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=spinfx)

1. Go to **Settings → Devices & services → Add integration** and search for **SpinFX Companion**.
2. Keep `http://127.0.0.1:8876` and submit. This address is relative to Home Assistant Core. It works even when you open the dashboard on a phone. The only supported hosts are `127.0.0.1` and `localhost` over HTTP.
3. Open the **SpinFX** device and try changing brightness while the output is stopped. Check that Studio reflects the change. Play music and turn on one output at a comfortable brightness.
4. Add your favourite controls to a dashboard. A practical first row has the output switch, preset selector and brightness slider. Put **Audio received** and **Sender state** underneath.

One local SpinFX engine can manage up to eight independent controllers, including WLED strips and matrices and supported Govee LAN lights. Add each in SpinFX. Companion discovers new outputs on the next successful refresh. It polls one shared status endpoint about every five seconds and refreshes after each command. Very short events can pass between samples. Keep beat-by-beat reactions in the app.

## What the controls do

The examples use an output called **Studio**. Home Assistant chooses entity IDs from your names and may preserve older IDs. Check yours in **Developer tools → States** before copying an automation.

| Per output | What happens |
| --- | --- |
| **Studio** switch | Start or stop SpinFX sending to this output. Stopping releases control. WLED can return to its own scene and a lamp can retain its last colour. Use the controller's own power control for a guaranteed off state. |
| **Brightness** | Change the look from 0 to 100 percent in whole steps. The output stays on or off as it was. Device limits still apply. |
| **Effect** | Pick a compatible built-in effect. Choosing one replaces a Creator design on that strip. The selector shows **Unknown** while a custom design is active. |
| **Preset** | Recall a saved compatible preset. It may also change brightness if you saved brightness with it. **Unknown** means no saved look matches the current settings. The selector is unavailable if no compatible presets exist. |
| **Current look** | See the active effect or Creator design by name, even when the effect selector has no matching option. |
| **Sender state** | See what SpinFX is currently doing. Attributes include the protocol and whether the output is configured or reserved for WLED native mode. |
| **Outgoing rate** | Frames sent per second. The `max_gap_ms` attribute is the longest measured gap in the sender window. These values describe frames leaving SpinFX. The LEDs can refresh at a different rate. |
| **Controller latency** | WLED only. Shows median network round-trip time in milliseconds when measurements are available. Check `measurement_state` for the sampling status. Audio delay and frame timing have separate causes. |
| **Latency warning** | WLED only. Turns on after the engine confirms sustained delays over two measurement windows. A single slow response cannot trigger it. Missing samples or a stopped output can give **Unknown**. |

**Multiple strips on one controller** share an output. Effect and preset changes target its first strip. Use **Outputs → Strip effects** in SpinFX to arrange the strips, set their effects and choose their inputs. A preset recalled from Home Assistant keeps the split layout’s assigned inputs. Gains, palette and brightness are shared across the controller. For independent Home Assistant switches, use independent controller outputs.

A **Sender state** of `Stopped` means the output is disabled. `Waiting for audio`, `Sending colour`, `Sending black`, `Holding colour` and `Released after silence` reflect the audio and silence settings. A brief hold between tracks can be intentional. `Send overdue` or `Send error` calls for a look at **Diagnostics**. `WLED native` means WLED controls the effect itself. Return control to SpinFX before using the switch or selectors.

| Whole system | How to read it |
| --- | --- |
| **Running app version** | The version reported by the local SpinFX lighting engine. It follows upgrades and rollbacks on the next successful refresh. During an outage the sensor becomes unavailable and the device keeps the last confirmed version. Marketplace shows the separate Companion version. |
| **Input source** | Current route, one of Idle, Sendspin, ToothSpin, Bluetooth, Microphone, Local PCM or Browser tab. Change the input in SpinFX. |
| **Input connection** | Sendspin or ToothSpin can stay connected between tracks. For other live inputs this follows audio activity. |
| **Audio received** | The active input is supplying audio. Use this for playback automations. It does not measure loudness. |
| **Sendspin synchronised** | The current Sendspin or ToothSpin route reports clock synchronisation. Other routes leave this off. |
| **Enabled outputs** | Number of enabled SpinFX outputs. An output waiting for music can still count. |

## Recall different mixes from a dashboard

With SpinFX app 1.5.0-beta.2, save two versions of a look in Studio. Try **Bass + Beat** for one preset and **Treble + Transient** for the other. Give them different names. In Home Assistant, add the output’s **Preset** selector to a dashboard and choose between them. For split strips, input selections stay with the layout. Edit those selections in SpinFX.

## Automations

Open **Settings → Automations & scenes → Create automation**. For a visual setup, choose an **Entity → State** trigger and select **Audio received**. Choose **Off** to **On**, then add an action to turn on the desired output. A trigger on **Input connection** would miss playback that resumes over an existing connection.

For a fuller example, open the automation editor's **Edit in YAML** option. Use one example per automation. Replace the entity IDs and preset name with yours. The first example waits for music, recalls a preset, then sets brightness to 30 percent before starting the output. SpinFX saves the change, so the value remains until you adjust it or recall another preset that includes brightness.

```yaml
alias: Start studio lighting with music
triggers:
  - trigger: state
    entity_id: binary_sensor.spinfx_audio_received
    from: "off"
    to: "on"
    for: "00:00:05"
conditions:
  - condition: state
    entity_id: switch.spinfx_studio
    state: "off"
actions:
  - action: select.select_option
    target:
      entity_id: select.spinfx_studio_preset
    data:
      option: Amber
  - action: number.set_value
    target:
      entity_id: number.spinfx_studio_brightness
    data:
      value: 30
  - action: switch.turn_on
    target:
      entity_id: switch.spinfx_studio
mode: single
```

To stop the same output automatically, use a second automation with **Audio received** going from **On** to **Off** for 45 seconds, then call **Switch → Turn off**. That grace period lets short track gaps pass.

This example waits for a confirmed controller warning to persist before creating one notification. Reusing the notification ID prevents duplicate messages.

```yaml
alias: Check studio lighting connection
triggers:
  - trigger: state
    entity_id: binary_sensor.spinfx_studio_latency_warning
    to: "on"
    for: "00:00:30"
actions:
  - action: persistent_notification.create
    data:
      notification_id: spinfx_studio_latency
      title: Studio lighting connection
      message: Open SpinFX Diagnostics and check the WLED link and frame gaps.
mode: single
```

## Troubleshooting and updates

- **Cannot connect.** Check that the app is running on this Home Assistant host, version 1.4.0 or later. Use the local engine address shown above. A dashboard URL, ingress link or controller IP will fail. **Reconfigure** lets you correct an existing entry. If Core runs in a separate network namespace, its loopback address cannot reach the engine.
- **All entities unavailable.** The app may be restarting. Allow a few refreshes. If the issue persists, check the app log, then reload the integration. The last switch value is never assumed to be current after a failed poll.
- **Only one output is unavailable.** Check its destination under **Outputs** and release WLED native mode if needed. Removed outputs become unavailable so that automations keep their original identities. Govee latency sensors stay unavailable.
- **Jerky motion.** Compare outgoing rate and gaps with latency. A stable sending rate alongside a confirmed latency warning suggests checking Wi-Fi signal and congestion at the controller. Try Ethernet where supported or reduce the target frame rate and compare again. A missing latency value can simply mean the controller does not answer ping.
- **Upgrading from a manually copied integration.** Back up Home Assistant and the existing `custom_components/spinfx` folder. Update the SpinFX app first. Keep your existing integration entry and replace the old component folder with the Marketplace version. Restart when prompted. The output switch, outgoing rate and enabled count retain their original unique IDs when the entry and output IDs are preserved.
- **Removing Companion.** Remove its entry under **Devices & services**, then uninstall it through Marketplace. The separate SpinFX app and its projects stay installed.

## Privacy and feedback

The runtime connection is local. The integration reads status, output and look names and measurements. It does not request audio samples, track titles, controller addresses or streaming credentials. Home Assistant may store entity states and names in its history. Keep the app's loopback control port private.

[Report a Companion issue or suggest an improvement](https://github.com/Him-696/SpinFX-Companion/issues/new/choose). Include the Home Assistant, SpinFX and Companion versions, the affected entity type, what you did and what you expected. Remove account names, tokens, addresses and identifying information. For effect rendering, playback or app problems, use the [SpinFX app tracker](https://github.com/Him-696/SpinFX/issues).

<!-- ha-marketplace:exclude-start -->

## Development

Use Python 3.14 in a fresh virtual environment. Run these commands from the repository root.

```sh
python -m pip install homeassistant==2026.12.4
python -m unittest discover -s tests -v
python tests/ha_runtime.py
```

The runtime test starts Home Assistant Core with a temporary configuration and a disposable HTTP fixture. It simulates the host's network adapter list and disables multicast discovery for the test. It exercises setup, app upgrades and rollbacks, device version refresh, duplicate prevention, entity state changes, five control actions, native mode, output discovery, app downtime, reload and unload. No lighting hardware is required. The workflow repeats the suite on 2026.11.0 and 2026.12.4 and runs Marketplace validation and Hassfest.

Distributed under the [GNU General Public License v3](LICENSE.txt).

<!-- ha-marketplace:exclude-end -->
