No Hassle AV HDMI Matrix
============
The nohassle_hdmi_matrix platform allows you to control [No Hassle AV 8x8 HDMI Matrix Switch](https://www.amazon.com/HDMI-Matrix-Switcher-18GBPS-Ultra/dp/B01GKFQNG8) by polling its webui. My matrix didn't play nicely with UDP packages in the beginning so that's why I went with this method. I may rewrite this to use UDP in a later revision if I see any benefit of doing so, but for the moment I see this as the best solution as the integration can read the current status of the matrix as well as change inputs.

## Installation using HACS (Recommended)
1. Navigate to HACS and add a custom repository  
    **URL:** https://github.com/IDmedia/hass-nohassle_hdmi_matrix  
    **Category:** Integration
2. Install module as usual
3. Restart Home Assistant

## Configuration
Go to **Settings > Devices & services > Add integration** and pick **No Hassle AV HDMI Matrix**. Enter the IP address of the matrix, then name the outputs (zones) and inputs (sources) you use. Leave the others empty.

The matrix is added as one device, with a media player per zone named after the zone (for example `media_player.main_tv_source`). The `output` attribute shows which output a zone is. Click **Configure** on the integration to rename, add or remove zones and sources. Use **Reconfigure** to change the IP address.

## Migrating from YAML
You don't need to do anything right away. On the next restart, your `media_player: - platform: nohassle_hdmi_matrix` setup is imported into the UI with the same zone and source names, and the zones keep their entity ids. Then remove the YAML entry and restart to clear the repair notice.

## Usage
Pick a source with the standard `media_player.select_source` action:
```
action: media_player.select_source
target:
  entity_id: media_player.main_tv_source
data:
  source: Xbox 360
```

The old `media_player.hdmi_matrix_set_zone` action still works, so existing scripts and cards don't break:
```
action: media_player.hdmi_matrix_set_zone
data:
  entity_id: media_player.main_tv_source
  source: Xbox 360
```

Lovelace example:
Replace with your media_player-entity and source name. Requires the awesome [button-card](https://github.com/custom-cards/button-card)
```
  - type: grid
    columns: 2
    square: false
    cards:
      - type: custom:button-card
        entity: media_player.main_tv_source
        icon: mdi:laptop
        name: PC A
        color_type: card
        color: var(--disabled-text-color)
        styles:
          card:
            - height: 60px
            - color: white
        tap_action:
          action: call-service
          service: media_player.hdmi_matrix_set_zone
          service_data:
            entity_id: media_player.main_tv_source
            source: PC A
        state:
          - operator: template
            value: >
              [[[
                return states['media_player.main_tv_source'].attributes.source == 'PC A'
              ]]]
            color: rgb(27, 70, 99)
          - operator: default
            color: rgb(200, 200, 200)

      - type: custom:button-card
        entity: media_player.main_tv_source
        icon: mdi:laptop
        name: PC B
        color_type: card
        color: var(--disabled-text-color)
        styles:
          card:
            - height: 60px
            - color: white
        tap_action:
          action: call-service
          service: media_player.hdmi_matrix_set_zone
          service_data:
            entity_id: media_player.main_tv_source
            source: PC B
        state:
          - operator: template
            value: >
              [[[
                return states['media_player.main_tv_source'].attributes.source == 'PC B'
              ]]]
            color: rgb(27, 70, 99)
          - operator: default
            color: rgb(200, 200, 200)
```
