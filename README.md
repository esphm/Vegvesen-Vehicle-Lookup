# 🚗 Vegvesen Vehicle Lookup - Custom Home Assistant Integration

[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Validate](https://github.com/esphm/Vegvesen-Vehicle-Lookup/actions/workflows/validate.yml/badge.svg)](https://github.com/esphm/Vegvesen-Vehicle-Lookup/actions/workflows/validate.yml)
[![GitHub release](https://img.shields.io/github/v/release/esphm/Vegvesen-Vehicle-Lookup)](https://github.com/esphm/Vegvesen-Vehicle-Lookup/releases)

A Home Assistant custom integration for looking up Norwegian vehicle technical data from [Statens vegvesen](https://www.vegvesen.no/) using the **Autosys enkeltoppslag** API.

Enter a registration number → get 106 vehicle attributes as sensor entities.

---

## ✨ Features

- **106 vehicle attributes** — make, model, fuel type, engine specs, weights, dimensions, CO₂/WLTP/NEDC emissions, noise levels, inspection dates, and more
- **24 sensors enabled by default** — enable any of the remaining 82 from the HA entity UI
- **Track several vehicles** — add each vehicle as its own device that refreshes automatically (default every 24 hours)
- **On-demand lookups** — the registration-number text entity looks up on text change, button press, action call, or HA restart
- **Smart debounce** — configurable delay with fallback timeout for rapid edits
- **Diagnostic sensors** — lookup status, timestamp, and raw JSON response

## ⚠️ Limitations

- Only **technical vehicle data** is returned — no owner information
- Registration number validation expects `2 letters + 5 digits` (e.g. `AB12345` or `AB 12345`)
- API rate limit: **50,000 calls/day** per key

---

<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Marketplace (Home Assistant 2026.11 and newer)

Starting with Home Assistant 2026.11, HACS is built in as the **Marketplace**.

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=esphm&repository=Vegvesen-Vehicle-Lookup&category=integration)

Or add it by hand:

1. Go to **Settings** → **Marketplace** → **Add from link** (connect GitHub when asked)
2. Enter `esphm/Vegvesen-Vehicle-Lookup` and select **Add**
3. Open the repository and select **Install**

No restart is needed for a first install; the setup page opens right away.

### HACS (Home Assistant 2026.10 and older)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=esphm&repository=Vegvesen-Vehicle-Lookup&category=integration)

1. Open **HACS** → ⋮ → **Custom repositories**
2. Add `https://github.com/esphm/Vegvesen-Vehicle-Lookup` as **Integration**
3. Install and restart Home Assistant

If you upgrade to 2026.11 later, the Marketplace takes over the installation
automatically, including the update entity.

### Updating

New versions are published as GitHub releases and show up under
**Settings** → **Updates**. Install the update and restart Home Assistant when the
repair asks you to.

This repository is added from a link (it is not in the default catalog yet), so the
Marketplace checks it for updates through the GitHub API every 48 hours, and only
while GitHub is connected. Keep the GitHub connection under
**Settings** → **Devices & services** → **Marketplace** → **Reconfigure**.

### Manual

Copy `custom_components/vegvesen_vehicle_lookup/` to your HA `config/custom_components/` and restart.
<!-- ha-marketplace:exclude-end -->

---

## ⚙️ Setup

[![Open your Home Assistant instance and start setting up Vegvesen Vehicle Lookup.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=vegvesen_vehicle_lookup)

1. **Settings** → **Devices & Services** → **Add Integration** → search **Vegvesen Vehicle Lookup**
2. Enter your Statens vegvesen API key ([apply here](https://www.vegvesen.no/dinside/data-og-api-er/tilgang-til-api-for-kjoretoyopplysninger/vis))
3. Optionally adjust these options under **Configure**:
   - `debounce_seconds` (default `15`) — delay before lookup after text change
   - `fallback_lookup_seconds` (default `60`) — max wait during rapid edits
   - `vehicle_update_hours` (default `24`) — how often tracked vehicles are looked up again
   - `lookup_device` — show the manual lookup device (text entity, button and sensors below).
     By default it is shown only while no vehicles are added.

### Track your own vehicles

Open the integration and select **Add vehicle** for each vehicle you want to keep
an eye on. Enter the registration number and an optional name (for example
"Car"). Each vehicle gets its own device with the same sensors as below, plus a
**Lookup Now** button, and is looked up again automatically every
`vehicle_update_hours`. Use them in automations and dashboards, for example
`sensor.car_next_inspection_date` for the EU inspection deadline. Delete the
vehicle from the integration page to remove its device. Once a vehicle is added,
the manual lookup device below is removed unless you turn on `lookup_device`.

---

## 🔍 Usage

Vehicles you have added are looked up automatically (see above). For one-off
lookups, use the manual lookup device (shown while no vehicles are added, or
when `lookup_device` is on):

1. Set the **Vehicle Registration Number** text entity to a registration number
2. Wait for the debounce timer, or press **Lookup Now**
3. Sensor entities populate with vehicle data

### Action

```yaml
action: vegvesen_vehicle_lookup.lookup
data:
  regnr: "AB12345"
```

Omit `regnr` to use the currently entered registration number. An invalid or
missing registration number raises an error in the UI or automation trace. The
action uses the manual lookup device, so it raises an error while that device is
turned off.

### Automation example

```yaml
alias: "Look up vehicle on NFC tag scan"
triggers:
  - trigger: tag
    tag_id: my_nfc_tag
actions:
  - action: vegvesen_vehicle_lookup.lookup
    data:
      regnr: "AB12345"
```

---

## 📊 Entities

| Entity | Type | Description |
|---|---|---|
| Vehicle Registration Number | `text` | Editable registration number input |
| Lookup Now | `button` | Trigger an immediate lookup |
| *(106 attribute sensors)* | `sensor` | See [full list](#-supported-attributes) below |
| Last Lookup Status | `sensor` | 🔧 Diagnostic — success / not_found / error |
| Last Updated | `sensor` | 🔧 Diagnostic — timestamp of last lookup |
| Raw Response | `sensor` | 🔧 Diagnostic — raw JSON (disabled by default, not stored in history) |

Each tracked vehicle has the same sensors and a **Lookup Now** button on its own
device (no text entity).

---

## 📋 Supported Attributes

106 attributes from the API. **24 enabled by default** (✅). Enable the rest from **Settings** → **Entities**.

<details>
<summary>Show all 106 attributes</summary>

| Key | Name | Unit | On |
|---|---|---|:---:|
| `registration_number` | Registration Number | | ✅ |
| `chassis_number` | Chassis Number (VIN) | | ✅ |
| `make` | Make | | ✅ |
| `make_code` | Make Code | | |
| `model` | Model | | ✅ |
| `type_designation` | Type Designation | | |
| `manufacturer_name` | Manufacturer Name | | |
| `color` | Color | | ✅ |
| `body_type` | Body Type | | ✅ |
| `body_art` | Body Art | | |
| `steering_side` | Steering Side | | ✅ |
| `num_doors` | Number of Doors | | ✅ |
| `bus_category` | Bus Category | | |
| `vehicle_group` | Vehicle Group | | ✅ |
| `vehicle_category_code` | Vehicle Category Code | | |
| `vehicle_subcategory_code` | Vehicle Subcategory Code | | |
| `vehicle_tax_code` | Vehicle Tax Code | | |
| `special_characteristics` | Special Characteristics | | |
| `type_approval_conformity` | Type Approval Conformity | | |
| `ef_type_approval_number` | EF Type Approval Number | | |
| `registration_status` | Registration Status | | ✅ |
| `first_registration_date` | First Registration Date | | ✅ |
| `first_technical_approval_date` | First Technical Approval Date | | |
| `driving_purpose` | Driving Purpose | | |
| `industry_code_description` | Industry Code Description | | |
| `deregistered_since_date` | Deregistered Since Date | | |
| `import_country` | Import Country | | |
| `odometer_at_import` | Odometer at Import | km | |
| `previous_foreign_plate` | Previous Foreign Plate | | |
| `num_cylinders` | Number of Cylinders | | |
| `displacement_cc` | Engine Displacement | cm³ | |
| `engine_code` | Engine Code | | |
| `engine_working_principle` | Engine Working Principle | | ✅ |
| `cylinder_arrangement` | Cylinder Arrangement | | |
| `supercharged` | Supercharged (Turbo) | | |
| `catalytic_converter` | Catalytic Converter | | |
| `motor_fuel_type` | Motor Fuel Type | | ✅ |
| `engine_power_kw` | Engine Power | kW | ✅ |
| `max_power_at_rpm` | Max Power at RPM | rpm | |
| `max_rpm` | Max RPM | rpm | |
| `voltage` | Voltage | V | |
| `gearbox_type` | Gearbox Type | | |
| `num_gears` | Number of Gears | | |
| `num_reverse_gears` | Number of Reverse Gears | | |
| `hybrid_electric_vehicle` | Hybrid Electric Vehicle | | |
| `hybrid_category` | Hybrid Category | | |
| `exclusively_electric_drive` | Exclusively Electric Drive | | |
| `max_speed` | Max Speed | km/h | |
| `max_speed_measured` | Max Speed (Measured) | km/h | |
| `obd_equipped` | OBD Equipped | | |
| `curb_weight` | Curb Weight | kg | |
| `curb_weight_min` | Curb Weight (Min) | kg | |
| `curb_weight_max` | Curb Weight (Max) | kg | |
| `gross_weight` | Permitted Total Weight | kg | |
| `technical_gross_weight` | Technical Total Weight | kg | |
| `technical_gross_weight_road` | Technical Total Weight (Road) | kg | |
| `payload` | Payload | kg | ✅ |
| `trailer_weight_braked` | Trailer Weight (Braked) | kg | ✅ |
| `trailer_weight_unbraked` | Trailer Weight (Unbraked) | kg | ✅ |
| `roof_load` | Permitted Roof Load | kg | |
| `vertical_coupling_load` | Vertical Coupling Load | kg | |
| `train_weight` | Permitted Train Weight | kg | |
| `train_weight_road` | Permitted Train Weight (Road) | kg | |
| `length_mm` | Length | mm | ✅ |
| `width_mm` | Width | mm | ✅ |
| `height_mm` | Height | mm | ✅ |
| `num_seats` | Number of Seats | | ✅ |
| `front_seats` | Front Seats | | ✅ |
| `standing_places` | Standing Places | | |
| `wheelchair_places` | Wheelchair Places | | |
| `fuel_type` | Fuel Type | | ✅ |
| `euro_class` | Euro Emission Class | | |
| `eco_innovation` | Eco Innovation | | |
| `nedc_co2_combined` | CO₂ Combined (NEDC) | g/km | |
| `nedc_co2_city` | CO₂ City (NEDC) | g/km | |
| `nedc_co2_highway` | CO₂ Highway (NEDC) | g/km | |
| `nedc_fuel_combined` | Fuel Consumption Combined (NEDC) | l/100km | |
| `nedc_fuel_city` | Fuel Consumption City (NEDC) | l/100km | |
| `nedc_fuel_highway` | Fuel Consumption Highway (NEDC) | l/100km | |
| `nox_mg_per_km` | NOx Emissions | mg/km | |
| `particles_mg_per_km` | Particle Emissions | mg/km | |
| `nedc_electric_range` | Electric Range (NEDC) | km | |
| `nedc_el_energy_consumption` | El. Energy Consumption (NEDC) | Wh/km | |
| `particle_filter_factory` | Particle Filter (Factory-fitted) | | |
| `wltp_co2_combined` | CO₂ Combined (WLTP) | g/km | |
| `wltp_co2_low` | CO₂ Low (WLTP) | g/km | |
| `wltp_co2_medium` | CO₂ Medium (WLTP) | g/km | |
| `wltp_co2_high` | CO₂ High (WLTP) | g/km | |
| `wltp_co2_extra_high` | CO₂ Extra High (WLTP) | g/km | |
| `wltp_co2_weighted_combined` | CO₂ Weighted Combined (WLTP) | g/km | |
| `wltp_fuel_combined` | Fuel Consumption Combined (WLTP) | l/100km | |
| `wltp_fuel_low` | Fuel Consumption Low (WLTP) | l/100km | |
| `wltp_fuel_high` | Fuel Consumption High (WLTP) | l/100km | |
| `wltp_fuel_weighted_combined` | Fuel Consumption Weighted Combined (WLTP) | l/100km | |
| `wltp_electric_range_mixed` | Electric Range Mixed (WLTP) | km | |
| `wltp_electric_range_city` | Electric Range City (WLTP) | km | |
| `wltp_el_energy_consumption` | El. Energy Consumption (WLTP) | Wh/km | |
| `noise_driving` | Driving Noise | dB | |
| `noise_stationary` | Stationary Noise | dB | |
| `noise_interior` | Interior Noise | dB | |
| `abs` | ABS | | |
| `brake_system` | Brake System | | |
| `num_axles` | Number of Axles | | |
| `next_inspection_date` | Next Inspection Date | | ✅ |
| `last_inspection_date` | Last Inspection Date | | |
| `vehicle_remarks` | Vehicle Remarks | | |

</details>

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| `invalid_auth` during setup | Verify your API key — it may have been revoked or expired |
| `not_found` status | Registration number doesn't exist or wrong format |
| `connection_error` | Check HA internet connectivity |
| Sensors show `None` | Field doesn't exist for this vehicle type (e.g. EVs have no cylinder count) |
| Sensors missing | Most are disabled by default — enable them from the device page |

<details>
<summary>🔧 Debug logging</summary>

```yaml
logger:
  default: warning
  logs:
    custom_components.vegvesen_vehicle_lookup: debug
```

</details>

<details>
<summary>🧪 Test with curl</summary>

```bash
curl -s \
  -H "Accept: application/json" \
  -H "SVV-Authorization: Apikey YOUR_API_KEY" \
  "https://www.vegvesen.no/ws/no/vegvesen/kjoretoy/felles/datautlevering/enkeltoppslag/kjoretoydata?kjennemerke=AB12345" \
  | python3 -m json.tool
```

</details>

---

## 📚 API Reference

| | |
|---|---|
| **Endpoint** | `https://www.vegvesen.no/ws/no/vegvesen/kjoretoy/felles/datautlevering/enkeltoppslag/kjoretoydata` |
| **Method** | GET |
| **Query param** | `kjennemerke` (registration number) |
| **Headers** | `Accept: application/json` · `SVV-Authorization: Apikey {key}` |
| **Docs** | [API UI](https://autosys-kjoretoy-api.atlas.vegvesen.no/api-ui/index-enkeltoppslag.html) · [OpenAPI spec](https://akfell-datautlevering.atlas.vegvesen.no/v3/api-docs/Default) |

---

## 📄 License

[MIT](LICENSE)
