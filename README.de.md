# Wolf SmartSet (read/write) für Home Assistant

[English](README.md) · **Deutsch**

[![Marketplace](https://img.shields.io/badge/Marketplace-Community-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![GitHub Release](https://img.shields.io/github/v/release/tibuntu/homeassistant-wolf-smartset)](https://github.com/tibuntu/homeassistant-wolf-smartset/releases/latest)

[![Öffne deine Home-Assistant-Instanz und dieses Repository im Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=tibuntu&repository=homeassistant-wolf-smartset&category=integration)

Custom Integration für Wolf-Heizungen, die mit der Wolf-SmartSet-Cloud verbunden sind. Sie nutzt dieselbe inoffizielle Schnittstelle wie das SmartSet-Portal und die App. Sie liest jeden Parameter der Anlage und kann Einstellungen schreiben, etwa die Warmwassersolltemperatur, die Betriebsart oder „1x Warmwasser“. Geschrieben wird erst, wenn du den Probelauf ausschaltest.

Wolf unterstützt keinen Zugriff durch Dritte. Die Designentscheidungen stehen in [`docs/adr/`](docs/adr/) (auf Englisch).

## Installation

### Marketplace (empfohlen, Home Assistant 2026.11 und neuer)

HACS ist seit 2026.11 als [Marketplace](https://www.home-assistant.io/integrations/marketplace/) in Home Assistant eingebaut; du musst vorher nichts installieren.

1. Öffne Einstellungen › Marketplace oder nutze den Button oben.
2. Suche nach „Wolf SmartSet (read/write)“ und wähle *Installieren*. Die Einrichtung startet sofort, ohne Neustart.

Updates erscheinen im Marketplace; starte Home Assistant nach einem Update neu (eine Reparaturmeldung bietet das an).

Umstieg von HACS: Die installierte Integration wird beim ersten Start nach dem Upgrade in den Marketplace übernommen.

### HACS (Home Assistant 2026.10)

1. Stelle sicher, dass [HACS](https://hacs.xyz/) installiert ist.
2. Suche in HACS nach „Wolf SmartSet (read/write)“ und lade die Integration herunter.
3. Starte Home Assistant neu.

### Manuelle Installation

1. Lade `wolf_smartset.zip` aus dem [neuesten Release](https://github.com/tibuntu/homeassistant-wolf-smartset/releases/latest) herunter.
2. Entpacke die Datei nach `config/custom_components/wolf_smartset/`.
3. Starte Home Assistant neu.

### Integration hinzufügen

1. Ist die Core-Integration „Wolf SmartSet Service“ (`wolflink`) für dasselbe Konto eingerichtet, deaktiviere sie zuerst: Einstellungen › Geräte & Dienste › Wolf SmartSet Service › Drei-Punkte-Menü › *Deaktivieren*. Zwei Integrationen auf einem Konto melden sich von derselben IP-Adresse an, und nach zu vielen Anmeldungen sperrt Wolf die Adresse für bis zu eine Stunde. Die Sperre trifft auch die SmartSet-App.
2. Einstellungen › Geräte & Dienste › *Integration hinzufügen* › „Wolf SmartSet (read/write)“.

Icon und Logo von Wolf liegen der Integration in `brand/` bei; Home Assistant zeigt lokale Markenbilder seit 2026.3. [home-assistant/brands](https://github.com/home-assistant/brands) nimmt keine Custom Integrations mehr auf, und die Bilder sind der Wolf-Satz aus diesem Repository (`custom_integrations/wolf`).

## Einrichtung

Die Integration fragt nach Benutzername und Passwort deines Wolf-SmartSet-Kontos (das Passwort hat höchstens 30 Zeichen, längere kürzt das Portal stillschweigend). Sie listet die Anlagen des Kontos auf; bei mehr als einer wählst du aus, welche hinzugefügt werden. Ein Eintrag pro Konto; ein zweites Konto ist ein zweiter Eintrag.

Um die Auswahl später zu ändern, nutze *Neu konfigurieren* im Menü des Eintrags. Anlagen, die ausgewählt bleiben, behalten ihre Entitäts-IDs und ihren Verlauf; Geräte und Entitäten abgewählter Anlagen werden entfernt.

Lehnt das Portal das Passwort später ab, zeigt Home Assistant für den Eintrag eine Aufforderung zur erneuten Anmeldung.

## Optionen

Einstellungen › Geräte & Dienste › Wolf SmartSet › *Konfigurieren*:

| Option | Standard | Bedeutung |
|---|---|---|
| Abfrageintervall | 120 s | Sekunden zwischen zwei Abfragen, 60 bis 3600. Wolf erlaubt höchstens eine Abfrage pro Minute. |
| Probelauf | an | Solange aktiv, werden Änderungen nur auf INFO-Ebene mit Parameter, altem und neuem Wert protokolliert; an die Heizung wird nichts gesendet. |
| Maximale Schreibvorgänge pro Stunde | 20 | Gleitende Grenze für echte Schreibversuche, 1 bis 60. Fehlgeschlagene Schreibvorgänge zählen mit; übersprungene (Wert bereits gesetzt) und Probeläufe nicht. |

## Standardmäßig deaktivierte Entitäten

Manche Parameter stehen in jeder Beschreibung, tragen aber nur bei einigen Anlagen Daten. Die Wolf-Daten enthalten kein allgemeines Merkmal, um sie zu unterscheiden (siehe [ADR-Model-011](docs/adr/ADR-Model-011-parameter-model-entity-mapping-and-naming.md)), deshalb starten diese Entitäten deaktiviert. Aktiviere die, die zu deiner Anlage passen, unter Einstellungen › Geräte & Dienste › Wolf SmartSet › Entitäten.

| Gruppe | Beispiel | Warum deaktiviert |
|---|---|---|
| Fachmann-Parameter | Sparfaktor, Heizkurve | mehrere hundert Werte; bleiben eventuell nur mit Fachmann-Sitzung aktuell |
| Ports des Übersichtsschemas, die einen Parameter eines Reiters doppeln | Ausgang MKP (doppelt Mischerkreispumpe) | dieselbe Funktion unter einer anderen ID |
| Statistiken, die einen S0-Stromzähler brauchen (WP110) | Verbrauch …, JAZ, TAZ, MAZ | bleiben ohne Zähler 0 |
| Optionale Fühlereingänge | Raumtemperatur | kein Wert ohne Raumfühler am Bedienmodul |
| Netzwerk- und Identitätswerte | IP-Adresse, MAC-Adresse | nur zur Diagnose |

Die Einstellung greift nur, wenn eine Entität angelegt wird. Anlagen, die schon mit Version 0.1.0 liefen, behalten diese Entitäten aktiviert, bis du sie selbst deaktivierst.

## Störungs-Entitäten

Jedes Anlagengerät hat zwei Entitäten, die aus der Störungsliste des Portals gespeist werden; sie wird alle 10 Minuten gelesen (fest, unabhängig von der Werteabfrage; [ADR-Polling-019](docs/adr/ADR-Polling-019-fault-messages-read.md), [ADR-Polling-020](docs/adr/ADR-Polling-020-fault-read-never-logs-in.md)). Das Lesen der Störungen meldet sich nie selbst an; es nutzt Anmeldung und Sitzung der Werteabfrage und pausiert, solange diese gedrosselt ist oder das Konto eine erneute Anmeldung braucht. Die Entitäten:

- *Störung* (Binärsensor, Geräteklasse `problem`, Übersetzungsschlüssel `fault`): an, solange das Portal eine aktuelle Störung listet.
- *Störcode* (Sensor, Übersetzungsschlüssel `fault_code`): Wolfs Fehlercode der ersten aktuellen Störung, die das Portal listet, ohne Störung unbekannt. Dass dies die neueste ist, ist eine Annahme: Das Portal listet seinen Störungsverlauf mit der neuesten zuerst, aber eine aktuelle Störung ist dort noch nicht eingetragen. Die Attribute `description` und `occurred` enthalten Wolfs Störungstext und den Zeitpunkt, zu dem sie auftrat.

Störungen dauern oft nur ein bis drei Minuten, kürzer als das 10-Minuten-Intervall. Der Störcode-Sensor trägt deshalb auch den neuesten Eintrag des Störungsverlaufs als `last_fault_code`, `last_fault_description`, `last_fault_occurred` und `last_fault_ended`, sodass eine Störung, die zwischen zwei Abfragen kam und ging, trotzdem auftaucht. Zeiten sind die lokalen Zeiten des Portals, wie gesendet; `occurred` kann leer sein, wenn das Portal es weglässt. Schlägt das Lesen der Störungen fehl, werden nur diese beiden Entitäten nicht verfügbar.

## Übersetzungsschlüssel

Kuratierte Parameter tragen einen festen, sprachunabhängigen `translation_key` ([ADR-Model-016](docs/adr/ADR-Model-016-stable-translation-keys.md)). Dashboards und Karten finden eine Entität darüber unabhängig von Entitäts-ID, Gerätename und Sprache von Home Assistant, etwa mit einem Template über die Entitätsregistrierung oder mit dem `wolf`-Preset der Heat Pump Hydraulic Card. Die Schlüssel sind eine öffentliche Schnittstelle: Sie ändern sich nur durch Hinzufügen, ein Schlüssel wird nie umbenannt oder neu vergeben.

Die Tabelle unten ist die vollständige Liste. Die Schlüssel folgen den englischen Entitäts-ID-Endungen der Core-Integration `wolflink`, wo es denselben Wert dort gibt. Die Spalte Wolf-Parameter ist die deutsche Bezeichnung, die die Entität auf einem deutschen System zeigt; englische Systeme zeigen einen englischen Namen. Entitäts-IDs, Unique IDs und Zustandswerte ändern sich durch diese Funktion nicht. Parameter außerhalb der Tabelle verhalten sich wie bisher (Wolf-Bezeichnung, kein Schlüssel).

| Schlüssel | Wolf-Parameter | Plattform | Gerät | ParameterId |
|---|---|---|---|---|
| `day_temperature_heating` | Tagtemperatur (Heizung) (Gemeinsame Einstellungen) | number | Bedienmodul BM-2 | 36006800001 |
| `day_temperature_mixer_circuit_1` | Tagtemperatur (Heizung) (Mischerkreis 1) | number | Bedienmodul BM-2 | 36008400001 |
| `set_dhw_temperature` | Warmwassersolltemperatur eingestellt | number | System | 35000900000 |
| `setpoint_correction` | Sollwertkorrektur | number | System | 36002900001 |
| `program_dhw` | Programmwahl (Warmwasser) | select | System | 35001200000 |
| `program_heating` | Programmwahl (Heizung) | select | System | 36005100001 |
| `time_program_dhw` | Zeitprogramm (Warmwasser) | select | System | 35000400000 |
| `time_program_heating` | Zeitprogramm (Heizung) | select | System | 36001600001 |
| `3_way_diverter_valve_htg_clg` | 3-Wege-Umschaltventil HZ/K | sensor | Heizgerät | 27001400001 |
| `3_way_diverter_valve_htg_dhw` | 3-Wege-Umschaltventil HZ/WW | sensor | Heizgerät | 27001300001 |
| `average_outside_temperature` | Gemittelte Außentemperatur | sensor | Bedienmodul BM-2 | 36000100001 |
| `boiler_water_temperature` | Kesseltemperatur | sensor | Heizgerät | 27000600001 |
| `clg_energy_amount` | Energiemenge Kühl. | sensor | Heizgerät | 27006100001 |
| `compressor_frequency` | Verdichterfrequenz | sensor | Heizgerät | 27004800001 |
| `compressor_operating_hours` | Betriebsstunden Verdichter | sensor | Heizgerät | 27002700001 |
| `compressor_status` | Verdichterstatus | sensor | Heizgerät | 27005100001 |
| `consumption_current_month` | Verbrauch aktueller Monat | sensor | Heizgerät | 27016200001 |
| `consumption_current_year` | Verbrauch aktuelles Jahr | sensor | Heizgerät | 27016400001 |
| `consumption_previous_day` | Verbrauch Vortag | sensor | Heizgerät | 27017500001 |
| `consumption_previous_year` | Verbrauch Vorjahr | sensor | Heizgerät | 27016600001 |
| `consumption_year_before_last` | Verbrauch Vorvorjahr | sensor | Heizgerät | 27016800001 |
| `current_capacity_specification_compressor` | Aktuelle Leistungsvorgabe Verdichter | sensor | Heizgerät | 27001000001 |
| `current_secondary_power` | Aktuelle Sekundärleistung | sensor | Heizgerät | 27005800001 |
| `dhw_status` | Warmwasser Status | sensor | System | 35000100000 |
| `dhw_temperature` | Warmwassertemperatur | sensor | Heizgerät | 27000700001 |
| `e_heating_operating_hours` | Betriebsstunden E-Heizung | sensor | Heizgerät | 27003800001 |
| `electric_booster_heater` | E-Heizung | sensor | Heizgerät | 27001600001 |
| `energy_amount_dhw` | Energiemenge WW | sensor | Heizgerät | 27006000001 |
| `energy_amount_htg` | Energiemenge HZ | sensor | Heizgerät | 27005900001 |
| `feed_heating_circuit_pump` | Zubringer-/Heizkreispumpe | sensor | Heizgerät | 27001200001 |
| `flow_temperature` | Vorlauftemperatur | sensor | Bedienmodul BM-2 | 36001100001 |
| `hc_flow_rate` | Heizkreisdurchfluss | sensor | Heizgerät | 27002800001 |
| `header_temperature` | Sammlertemperatur | sensor | Heizgerät | 27002900001 |
| `heat_generated_current_month` | Erzeugte Wärmemenge aktueller Monat | sensor | Heizgerät | 27016300001 |
| `heat_generated_current_year` | Erzeugte Wärmemenge aktuelles Jahr | sensor | Heizgerät | 27016500001 |
| `heat_generated_previous_day` | Erzeugte Wärmemenge Vortag | sensor | Heizgerät | 27017600001 |
| `heat_generated_previous_year` | Erzeugte Wärmemenge Vorjahr | sensor | Heizgerät | 27016700001 |
| `heat_generated_year_before_last` | Erzeugte Wärmemenge Vorvorjahr | sensor | Heizgerät | 27016900001 |
| `heating_circuit_pump` | Heizkreispumpe | sensor | Heizgerät | 27001100001 |
| `jaz_current_year` | JAZ aktuelles Jahr | sensor | Heizgerät | 27017200001 |
| `jaz_previous_year` | JAZ Vorjahr | sensor | Heizgerät | 27017300001 |
| `jaz_year_before_last` | JAZ Vorvorjahr | sensor | Heizgerät | 27017400001 |
| `maz_current_month` | MAZ aktueller Monat | sensor | Heizgerät | 27017100001 |
| `mixer_circuit_demand` | Anforderung Mischerkreis | sensor | Bedienmodul BM-2 | 36000400001 |
| `mixer_circuit_pump` | Mischerkreispumpe | sensor | System | 4007000001 |
| `mixer_circuit_status` | Mischerkreis Status | sensor | Bedienmodul BM-2 | 36000500001 |
| `mixer_flow_sensor_vf` | MI72 Analogeingang Vorlauffühler VF | sensor | Mischermodul MM1 | 4002700001 |
| `mixer_motor` | Mischermotor | sensor | Mischermodul MM1 | 4000200001 |
| `mkp_mixer_circuit_pump` | Ausgang MKP | sensor | Mischermodul MM1 | 4000100001 |
| `operating_mode_heater` | Betriebsart Heizgerät | sensor | Heizgerät | 27005000001 |
| `outside_temperature` | Außentemperatur (Heizung) | sensor | Heizgerät | 27000500001 |
| `power_consumption_wp_ehz` | Leistungsaufnahme (WP + EHZ) | sensor | Heizgerät | 27004900001 |
| `return_temperature` | Rücklauftemperatur | sensor | Heizgerät | 27000900001 |
| `room_temperature` | Raumtemperatur | sensor | Bedienmodul BM-2 | 36000000001 |
| `set_boiler_temperature` | Kesselsolltemperatur | sensor | Heizgerät | 27000400001 |
| `set_dhw_temperature_adjusted` | Warmwassersolltemperatur | sensor | Heizgerät | 27000800001 |
| `system_pressure` | Anlagendruck | sensor | Heizgerät | 27003000001 |
| `taz_previous_day` | TAZ Vortag | sensor | Heizgerät | 27017700001 |
| `one_time_dhw_charge` | 1x Warmwasser | switch | System | 22004200000 |

Die Tabelle deckt eine CHA-Wärmepumpe mit BM-2 und MM1 (ein Mischerkreis) ab. Ein zweiter Mischerkreis oder ein zweites Modul bekommt eigene Zeilen mit der Endung `_mixer_circuit_2`, sobald eine Anlage die IDs liefert. Ein Schlüssel gilt nur auf der hier genannten Plattform; wird derselbe Parameter auf einer Anlage auf eine andere Plattform abgebildet (etwa ein schreibgeschütztes „1x Warmwasser“ als Sensor), behält die Entität die Wolf-Bezeichnung und hat keinen Schlüssel.

## Schreiben

Jeder Schreibvorgang landet im nichtflüchtigen Speicher (EEPROM) der Wolf-Regelung. Die Integration schickt deshalb jede Änderung durch eine Pipeline ([ADR-Writes-013](docs/adr/ADR-Writes-013-write-pipeline-with-explicit-confirmation.md)):

- **Probelauf, standardmäßig an.** Es wird nichts gesendet; die Entität springt auf den alten Wert zurück, die Ereignis-Entität *Schreibergebnis* meldet `dry_run` mit altem und neuem Wert, und eine INFO-Zeile wird protokolliert. Schalte ihn unter *Konfigurieren* aus, wenn du die Ereignisse geprüft hast und echt schreiben willst.
- **Keine doppelten Schreibvorgänge.** Ein Wert, der schon gesetzt ist, wird nicht erneut gesendet.
- **Prüfung** gegen Minimum, Maximum, Schrittweite und Auswahlliste aus der Wolf-Beschreibung; schreibgeschützte Parameter und Konten ohne Schreibrecht werden abgewiesen.
- **Schreiblimit**, standardmäßig 20 Schreibvorgänge pro Stunde, einstellbar.
- **Immer nur ein Schreibvorgang gleichzeitig.**
- **Optimistischer Zustand mit Bestätigung.** Der neue Wert erscheint sofort. Die erste Abfrage mindestens 30 s nach dem Schreiben, die den neuen Wert liest, bestätigt ihn (`confirmed: true` im Verlauf). Das Portal zeigt manche Werte erst Minuten später, deshalb zählt ein anderer Wert erst nach Ablauf des Wartefensters: ein Abfrageintervall plus 30 s, mindestens 5 Minuten (5 Minuten beim Standardintervall von 120 s). Nach einem Zurücksetzen oder Rückgängigmachen, während der erste Schreibvorgang noch unbestätigt ist, wartet auch ein Lesen des ursprünglichen Werts auf das Fenster, weil ein verspätetes Portal genau diesen Wert ebenfalls zeigt. Die erste Abfrage danach stellt den Wert wieder her, den die Regelung meldet (`confirmed: false`, eine Warnung im Log); bis dahin bleibt der geschriebene Wert stehen.
- **Ereignis Schreibergebnis.** Die Ereignis-Entität *Schreibergebnis* am Anlagengerät meldet jeden Versuch: `dry_run`, `rate_limited` oder `error` einmal; ein echter Schreibvorgang meldet `ok`, wenn er ans Portal gesendet wird, und später einmal `confirmed` oder `not_applied` (wann, steht oben). Ein Neustart von Home Assistant oder ein Neuladen des Eintrags, das jede Änderung der Optionen auslöst, verwirft die noch offenen Prüfungen; diese Schreibvorgänge melden kein zweites Ereignis und bleiben `confirmed: false` ohne zurückgelesenen Wert im Verlauf. Ein Schreibvorgang, den ein neuerer auf denselben Parameter ersetzt, bevor er geprüft wurde, meldet ebenfalls kein zweites Ereignis. Jedes Ereignis hat die Attribute `label`, `parameter_id`, `old`, `new`, `source` (`entity` oder `undo`) und, falls vorhanden, `error`. Ein bereits gesetzter Wert meldet nichts. Jedes Ereignis erscheint im Logbuch und kann eine Automation auslösen.
- **Verlauf** der letzten 200 Versuche in `.storage/wolf_smartset.<entry_id>.history`, die letzten 50 in den Diagnosedaten; dazu ein Button **Letzte Änderung rückgängig**.
- **Anmelde-Backoff.** Nach einer fehlgeschlagenen Anmeldung wartet die Integration fünf Minuten, verdoppelt bis zu einer Stunde, bevor sie sich erneut anmeldet. Die Sperre wird gespeichert und übersteht Neustarts von Home Assistant ([ADR-Client-015](docs/adr/ADR-Client-015-login-backoff-survives-restarts.md)). Ein falsches Passwort ist ausgenommen: Es öffnet stattdessen die Aufforderung zur erneuten Anmeldung.

Fachmann-Parameter sind schreibgeschützt. Bisher gibt es von keiner realen Anlage einen Beleg, dass die Regelung sie ohne Fachmann-Anmeldung übernimmt, und jeder Schreibvorgang würde im EEPROM landen. Falsche Einstellungen auf Benutzerebene können die Anlage trotzdem ineffizient oder unkomfortabel machen. Nutzung auf eigenes Risiko.

Die Integration schreibt nie von sich aus. Schreibvorgänge kommen von deinen Aktionen in der Oberfläche, von Automationen und vom Rückgängig-Button.

Beispiel: Benachrichtigung, wenn die Regelung einen Schreibvorgang nicht übernommen hat (ersetze die Entitäts-ID durch deine). `not_from` verhindert, dass ein Neustart oder Neuladen, das das letzte Ereignis wiederherstellt, die Benachrichtigung erneut sendet:

```yaml
automation:
  - alias: Wolf Schreibvorgang nicht übernommen
    triggers:
      - trigger: state
        entity_id: event.home_schreibergebnis
        not_from: [unavailable, unknown]
    conditions:
      - condition: state
        entity_id: event.home_schreibergebnis
        attribute: event_type
        state: not_applied
    actions:
      - action: notify.notify
        data:
          message: >-
            {{ state_attr('event.home_schreibergebnis', 'label') }} wurde als
            {{ state_attr('event.home_schreibergebnis', 'new') }} geschrieben, aber die Regelung hat den Wert nicht übernommen.
```

**Automationen.** Lass die Wochenzeitprogramme der Regelung den täglichen Wechsel zwischen Komfort und Sparen übernehmen und nutze Home Assistant für Ausnahmen: „Programmwahl“ auf *Sparen*, solange niemand zu Hause ist, „Zeitprogramm“ 2 oder 3 für den Urlaub, „1x Warmwasser“ bei PV-Überschuss, danach zurück auf *Auto*. Einen Zeitplan mit Automationen nachzubauen funktioniert, aber jeder Wechsel ist ein Schreibvorgang in die Regelung, und sind Home Assistant oder die Cloud zum Schaltzeitpunkt nicht erreichbar, bleibt die Heizung in der zuletzt geschriebenen Betriebsart. Das eigene Programm der Regelung läuft ohne beide weiter.

## Beispiele

### Stromverbrauch, Energie-Dashboard und COP ohne Stromzähler

Ohne S0-Stromzähler meldet das Portal „Verbrauch“, „JAZ“, „TAZ“ und „MAZ“ als 0. Der Live-Leistungssensor „Leistungsaufnahme (WP + EHZ)“ (`power_consumption_wp_ehz`) liefert trotzdem echte Werte, also kann Home Assistant ihn zu kWh aufintegrieren.

**Genauigkeit.** Das Ergebnis ist eine Schätzung mit ±15 bis 20 %: Die Regelung meldet die Leistung in Schritten von 0,1 kW, und Home Assistant tastet sie im Abfrageintervall ab. Zur Kontrolle ergab „Aktuelle Sekundärleistung“, auf dieselbe Weise integriert, über 14 Tage 16 % mehr Wärme als Wolfs eigener Zähler. Siehe die [Messung](docs/phase2-measurements.md#2026-11-20--electricity-estimate-and-cop-without-an-s0-meter-recorder-read-only) (auf Englisch). Nicht zur Abrechnung verwenden.

Entitäts-IDs unterscheiden sich je Anlage: Ersetze die `sensor.wolf_*`-IDs unten durch die IDs deiner Entitäten (du findest sie über die Wolf-Bezeichnung oder den [Übersetzungsschlüssel](#übersetzungsschlüssel)). Füge das YAML in die `configuration.yaml` (oder ein Package) ein und starte neu. Die Helfer „Integral“ und „Verbrauchszähler“ unter Einstellungen › Geräte & Dienste › Helfer liefern dasselbe Ergebnis ohne YAML.

**1. Stromschätzung** aus „Leistungsaufnahme (WP + EHZ)“ (`power_consumption_wp_ehz`, kW):

```yaml
sensor:
  - platform: integration
    source: sensor.wolf_power_consumption_hp_ehz
    name: Wolf Stromverbrauch berechnet
    unique_id: wolf_stromverbrauch_berechnet
    unit_time: h
    round: 3
    max_sub_interval: "00:10:00"
```

Die Quelle ist in kW und die Zeiteinheit in Stunden, also ist das Ergebnis in kWh. `max_sub_interval` lässt die Summe weiter wachsen, während sich der Leistungswert nicht ändert.

**2. Energie-Dashboard.** Einstellungen › Dashboards › Energie › *Einzelne Geräte* › *Gerät hinzufügen*, dann `sensor.wolf_stromverbrauch_berechnet` auswählen. Home Assistant 2026.10 nimmt ein einzelnes Gerät nur mit einem Energiesensor an (`stat_consumption`); ein Leistungssensor allein reicht nicht, deshalb kommt Schritt 1 zuerst. Optional nimmt der Geräteeintrag zusätzlich den Leistungssensor für die Live-Leistung.

**3. COP** = Wärme aus „Energiemenge HZ“ (`energy_amount_htg`) plus „Energiemenge WW“ (`energy_amount_dhw`), geteilt durch den geschätzten Strom im selben Zeitraum. Zwei tägliche Verbrauchszähler erfassen die Wärmedifferenz und den Strom, ein Template-Sensor teilt sie:

```yaml
utility_meter:
  wolf_strom_tag:
    source: sensor.wolf_stromverbrauch_berechnet
    cycle: daily
  wolf_waerme_hz_tag:
    source: sensor.wolf_energy_amount_htg
    cycle: daily
  wolf_waerme_ww_tag:
    source: sensor.wolf_energy_amount_dhw
    cycle: daily

template:
  - sensor:
      - name: Wolf COP (Tag)
        unique_id: wolf_cop_tag
        state_class: measurement
        availability: "{{ states('sensor.wolf_strom_tag') | float(0) > 0.5 }}"
        state: >
          {{ ((states('sensor.wolf_waerme_hz_tag') | float(0)
               + states('sensor.wolf_waerme_ww_tag') | float(0))
              / states('sensor.wolf_strom_tag') | float(1)) | round(2) }}
```

Der Sensor ist nicht verfügbar, bis die Tagesschätzung 0,5 kWh überschreitet. Ein Tageswert schwankt stark; nimm `cycle: weekly` oder `monthly` für eine ruhigere Zahl. In der 14-Tage-Messung lag der COP bei etwa 5,4.

### Dashboard-Abschnitt mit eingebauten Karten

Ein Abschnitt „Wolf Heizung“ für eine [Abschnittsansicht](https://www.home-assistant.io/dashboards/sections/), nur aus den eingebauten Karten `heading` und `tile`. Öffne das Dashboard, wechsle zu *Bearbeiten* › Drei-Punkte-Menü › *Raw-Konfigurationseditor* und füge den Abschnitt in die Liste `sections:` einer Ansicht mit `type: sections` ein.

Ersetze die `*.wolf_*`-Entitäts-IDs durch die IDs deiner Entitäten (du findest sie über die Wolf-Bezeichnung oder den [Übersetzungsschlüssel](#übersetzungsschlüssel)); die Kommentare nennen beides.

```yaml
- type: grid
  cards:
    - type: heading
      heading: Wolf Heizung
      heading_style: title
      icon: mdi:heat-pump
    # Warmwassertemperatur, dhw_temperature
    - type: tile
      entity: sensor.wolf_dhw_temperature
      name: Warmwasser
    # Warmwassersolltemperatur eingestellt, set_dhw_temperature (number, schreibt)
    - type: tile
      entity: number.wolf_set_dhw_temperature
      name: Warmwasser-Soll
    # 1x Warmwasser, one_time_dhw_charge (switch, schreibt)
    - type: tile
      entity: switch.wolf_one_time_dhw_charge
      name: 1x Warmwasser
    # Programmwahl (Heizung), program_heating (select, schreibt)
    - type: tile
      entity: select.wolf_program_heating
      name: Heizprogramm
    # Außentemperatur (Heizung), outside_temperature
    - type: tile
      entity: sensor.wolf_outside_temperature
      name: Außen
    # Vorlauftemperatur, flow_temperature
    - type: tile
      entity: sensor.wolf_flow_temperature
      name: Vorlauf
```

Eine Karte, deren Entität es auf deiner Anlage nicht gibt, zeigt „Entität nicht gefunden“; lösche diese Karte. Die Kacheln für number, switch und select schreiben wie jeder andere Schreibvorgang ins EEPROM der Regelung ([Schreiben](#schreiben)).

### Hydraulikschema-Karte

Die [Heat Pump Hydraulic Card](https://github.com/sturmi77/heatpump-hydraulic-card) (ein eigenständiges Projekt) zeigt die Wärmepumpe als animiertes Hydraulikschema: PV-, Batterie- und Netzleistung, Umschaltventil, Warmwasserspeicher, Heizkreis und Räume. Ihr Preset `wolf` findet die Entitäten dieser Integration über den [Übersetzungsschlüssel](#übersetzungsschlüssel), Entitäts-IDs und Sprache spielen also keine Rolle. Installiere die Karte wie in ihrer README beschrieben und füge sie dann einem Dashboard hinzu:

```yaml
type: custom:heatpump-hydraulic-card
preset: wolf
```

Lass `device:` leer. Das Preset braucht 0.3.0 oder neuer, die Störungsanzeige 0.8.1 oder neuer. Die [Wolf-Preset-Seite](https://github.com/sturmi77/heatpump-hydraulic-card/blob/main/docs/presets/wolf.md) der Karte listet die zugeordneten Entitäten und was nicht abgebildet ist (Pufferspeicher, ein zweiter Mischerkreis).

### Blueprint: Warmwasserladung bei PV-Überschuss

Der Blueprint schaltet „1x Warmwasser“ (`one_time_dhw_charge`) einmal pro PV-Überschussphase ein. Er schaltet den Schalter nie aus: Die Regelung beendet die Ladung selbst, normalerweise nach etwa einer Stunde, auch wenn die Solltemperatur nicht erreicht ist. Sie kann früher enden; ein früher Test endete nach etwa 16 Minuten ([Messungen](docs/phase2-measurements.md#2026-12-22-to-2027-01-01--duration-of-1x-warmwasser-recorder-read-only); [Discovery](docs/discovery.md), Abschnitte 14 und 15). Das Wochenprogramm der Regelung bleibt die Grundlage; dies ist eine Ausnahme obendrauf.

Den Blueprint gibt es mit deutschen Texten (Button unten) und mit englischen ([englische README](README.md#blueprint-hot-water-charge-on-pv-surplus)); beide verhalten sich gleich.

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Ftibuntu%2Fhomeassistant-wolf-smartset%2Fmain%2Fblueprints%2Fautomation%2Fwolf_smartset%2Fdhw_charge_on_pv_surplus_de.yaml)

Der Marketplace (oder HACS) installiert nur die Integration, importiere den Blueprint also über den Button. Die Automation startet, wenn der Überschuss die Haltezeit lang über der Schwelle geblieben ist (ein Start pro Überschreiten), und prüft dann die Bedingungen unten. Eingaben:

| Eingabe | Standard | Bedeutung |
|---|---|---|
| PV-Überschussleistung | keiner | Leistungssensor in W, positiv bei Einspeisung ins Netz. |
| Überschuss-Schwelle | 1500 W | Überschuss, ab dem die Ladung startet. |
| Haltezeit | 10 min | Wie lange der Überschuss über der Schwelle bleiben muss. |
| Warmwassertemperatur | keiner | Temperatursensor des Speichers. |
| Warmwasser-Temperaturgrenze | 45 °C | Keine Ladung ab dieser Temperatur. |
| Sperrzeit | 180 min | Mindestzeit seit dem letzten Lauf der Automation. |
| Schalter für einmalige Warmwasserladung | keiner | Der Schalter „1x Warmwasser“ (angeboten werden nur Schalter dieser Integration). |

Die Bedingungen sind: Warmwassertemperatur unter der Grenze, der Schalter ist aus, und der letzte Lauf liegt länger zurück als die Sperrzeit. Jeder Lauf ist ein Schreibvorgang in die Regelung ([Schreiben](#schreiben)); mit aktivem Probelauf, dem Standard, läuft die Automation, nichts erreicht die Wärmepumpe und der Schalter springt zurück. Schalte den Probelauf nur aus, wenn du echte Ladungen willst.

Die Automation löst aus, wenn der Überschuss die Schwelle überschreitet. Verhindert eine Bedingung den Lauf in diesem Moment (warmer Speicher, Sperrzeit, Schalter schon an), wartet sie auf das nächste Überschreiten. Überschusssensor und Schwelle müssen dieselbe Einheit haben (standardmäßig W); bei einem kW-Sensor stellst du die Schwelle in kW ein.

### Blueprint: Warmwasserladung bis zur Zieltemperatur

Die Regelung beendet „1x Warmwasser“ (`one_time_dhw_charge`) nach etwa einer Stunde, auch wenn die Solltemperatur nicht erreicht ist ([Messungen](docs/phase2-measurements.md#2026-12-22-to-2027-01-01--duration-of-1x-warmwasser-recorder-read-only)). Dieser Blueprint startet die Ladung erneut, bis der Speicher warm ist, zum Beispiel um einen kalten Speicher in einem Zug aufzuheizen. Du startest und stoppst ihn mit einem Schalter-Helfer. Warum das ein Blueprint ist und nicht Teil der Integration: [ADR-Integration-022](docs/adr/ADR-Integration-022-dhw-charge-to-target-as-blueprint.md).

Den Blueprint gibt es mit deutschen Texten (Button unten) und mit englischen ([englische README](README.md#blueprint-hot-water-charge-to-target-temperature)); beide verhalten sich gleich.

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Ftibuntu%2Fhomeassistant-wolf-smartset%2Fmain%2Fblueprints%2Fautomation%2Fwolf_smartset%2Fdhw_charge_to_target_de.yaml)

1. Lege den Schalter-Helfer an: Einstellungen › Geräte & Dienste › Helfer › *Helfer erstellen* › *Schalter* (`input_boolean`). Nutze ihn nur für diese Automation.
2. Importiere den Blueprint über den Button und erstelle daraus eine Automation.
3. Schalte den Helfer ein, um einen Lauf zu starten.

| Eingabe | Standard | Bedeutung |
|---|---|---|
| Schalter-Helfer | keiner | Ein startet einen Lauf, Aus stoppt ihn und beendet die Ladung. |
| Schalter für einmalige Warmwasserladung | keiner | Der Schalter „1x Warmwasser“ (angeboten werden nur Schalter dieser Integration). |
| Warmwassertemperatur | keiner | Temperatursensor des Speichers. |
| Warmwasser-Solltemperatur | keiner | „Warmwassersolltemperatur eingestellt“ (`set_dhw_temperature`). Wird laufend gelesen, eine Änderung während eines Laufs zählt also. |
| Störungssensor | keiner | Der Binärsensor *Störung* (`fault`) dieser Integration. Eine Störung beendet den Lauf. |
| Toleranz | 0,5 K | Das Ziel gilt ab Solltemperatur minus diesem Wert als erreicht. Der Speicher kann knapp unter der Solltemperatur stehen bleiben, 0 wird also womöglich nie erreicht. |
| Maximale Anzahl Ladungen | 3 | Nach so vielen Ladungen endet der Lauf ohne Erfolg. Eine Ladung, die beim Einschalten des Helfers schon läuft, zählt als erste. |
| Aktionen am Ende eines Laufs | keine | Zum Beispiel eine Benachrichtigung. Sie laufen nicht, wenn du den Helfer selbst ausschaltest. |

Ein Lauf endet, wenn das Ziel erreicht ist, nach der maximalen Anzahl Ladungen oder bei einer Störung. Er führt dann deine Aktionen aus und schaltet den Helfer aus, was auch eine noch laufende Ladung beendet. Die Aktionen haben 5 Minuten Zeit; danach geht der Helfer aus, auch wenn sie fehlgeschlagen sind oder noch laufen. Sie können diese Variablen nutzen:

| Variable | Wert |
|---|---|
| `result` | `reached` (erreicht), `fault` (Störung) oder `not_reached` (nicht erreicht) |
| `tank_temperature` | Speichertemperatur am Ende, `none` solange nicht verfügbar |
| `target_temperature` | Solltemperatur minus Toleranz, `none` solange nicht verfügbar |

```yaml
- action: notify.notify
  data:
    message: "Warmwasser: {{ result }}, {{ tank_temperature }} °C (Ziel {{ target_temperature }} °C)"
```

Grenzen:

- Jeder Start und jedes vorzeitige Beenden ist ein Schreibvorgang in die Regelung ([Schreiben](#schreiben)). Ein Lauf verursacht höchstens so viele Schreibvorgänge wie die maximale Anzahl Ladungen plus einen.
- Mit aktivem Probelauf, dem Standard, springt der Schalter zurück. Der Blueprint versucht es dann erneut und meldet `not_reached` nach etwa 3 Minuten pro Versuch.
- Die Störungsliste wird nur alle 10 Minuten gelesen, eine Störung kann den Lauf also verspätet beenden.
- Nach einem Neustart von Home Assistant mit eingeschaltetem Helfer geht der Lauf weiter, die Ladungen werden aber neu gezählt.
- Änderst du die Automation während eines Laufs oder lädst sie neu, endet der Lauf, der Helfer bleibt aber an. Schalte den Helfer dann aus und wieder ein.
- Ein Schreibvorgang dauert bis zu etwa 20 Sekunden. Schaltest du den Helfer aus, während der Start noch gesendet wird, kann die Ladung trotzdem starten; schalte „1x Warmwasser“ dann aus, sobald der Schalter „ein“ zeigt.
- Andere Automationen, die die Solltemperatur ändern oder denselben Schalter nutzen, etwa eine Legionellenschaltung oder der PV-Überschuss-Blueprint, können dazwischenfunken. Der Blueprint stimmt sich nicht mit ihnen ab.

## Entfernen

Einstellungen › Geräte & Dienste › Wolf SmartSet › Drei-Punkte-Menü › *Löschen*. Das entfernt den Eintrag, seine Geräte und Entitäten. Der Schreibverlauf `.storage/wolf_smartset.<entry_id>.history` bleibt liegen; lösche ihn von Hand, wenn er weg soll. Aktiviere danach die Core-Integration „Wolf SmartSet Service“ wieder, falls du sie noch brauchst.

## Bekannte Einschränkungen

- Zeitprogramme: Die Auswahl des aktiven Wochenprogramms (1, 2 oder 3) ist ein `select`. Tagespläne, Daten, Uhrzeiten, Party- und Urlaubsmodus sind noch nicht abgebildet ([Konzept](docs/time-programs.md)).
- Entitätsnamen sind Wolfs deutsche Bezeichnungen, dieselben wie in der SmartSet-App und den Anleitungen. Kuratierte Parameter (siehe [Übersetzungsschlüssel](#übersetzungsschlüssel)) sind übersetzt und zeigen auf nicht deutschen Systemen englische Namen.
- Die Schnittstelle ist inoffiziell. Wolf ändert den Anmeldeablauf mehrmals im Jahr; eine kaputte Anmeldung erscheint als „Portal nicht erreichbar“, bis eine Korrektur veröffentlicht ist.
- Bisher ist nur eine Anlage getestet (Wolf-CHA-Wärmepumpe mit BM-2 und MM1, Gateway Link home).
- Jede Abfrage aktiviert ihre Bundles neu (`GuiIdChanged: true`). Ohne das fror das Gateway nach vielen Neustarts Werte der Benutzerebene für etwa 70 Minuten ein und Fachmann-Werte bis zur nächsten täglichen Aktualisierung der Beschreibung. Seit 0.6.1 aktualisieren sich beide bei jeder Abfrage ([Messung](docs/phase2-measurements.md)).

## Fehlerbehebung

- **Reparaturmeldung „drosselt … oder blockiert die Anmeldung“**: Das Portal hat mehrere Abfragen mit Drosselung oder leeren Antworten beantwortet, oder die Anmeldung ist nach wiederholten Fehlern gesperrt (fünf Minuten, verdoppelt bis zu einer Stunde). Die Integration fragt seltener ab, bis das Portal wieder antwortet. Die Sperre gilt auch über Neustarts von Home Assistant hinweg, ein Neustart beschleunigt also nichts. Prüfe, ob sich ein anderer Client mit diesem Konto aus deinem Netz anmeldet.
- **Alle Entitäten nicht verfügbar**: Prüfe den Diagnosesensor *Konnektivität* am Anlagengerät. `off` heißt, das Gateway ist offline (Strom, Netzwerk zu Hause); `unavailable` heißt, das Portal selbst hat nicht geantwortet (Drosselung, Anmeldung, Wartung).
- **Reparaturmeldung „Core-Integration … ist aktiv“**: Deaktiviere die Core-Integration für dasselbe Konto (siehe Installation).
- **Aufforderung zur erneuten Anmeldung**: Das Portal hat das Passwort abgelehnt. Gib das aktuelle ein. Stimmt es, siehe den nächsten Punkt.
- **„Ungültiger Benutzername oder ungültiges Passwort“, obwohl App und Portal die Zugangsdaten annehmen**: Melde dich einmal im Browser auf [wolf-smartset.com](https://www.wolf-smartset.com) an. Fordert das Portal dich auf, geänderte Nutzungsbedingungen zu akzeptieren (oder zeigt es eine andere Abfrage), bestätige sie und füge die Integration danach erneut hinzu oder schließe die erneute Anmeldung ab. Eine solche Seite zeigt nach der Anmeldung wieder ein Formular, und die Integration kann sie nicht von einem abgelehnten Passwort unterscheiden ([#112](https://github.com/tibuntu/homeassistant-wolf-smartset/issues/112)). Das Log von Home Assistant zeigt `login form shown again (…)` mit der Portalseite, ihrem Titel und der Meldung des Portals; daran siehst du, welche Seite das Portal stattdessen gezeigt hat (für einen bereits eingerichteten Eintrag seit 0.9.0, beim Hinzufügen der Integration oder bei der erneuten Anmeldung seit 0.9.1).
- **Diagnosedaten**: Einstellungen › Geräte & Dienste › Wolf SmartSet › Drei-Punkte-Menü › *Diagnosedaten herunterladen*. Die Datei enthält Anmeldestatistiken, den Schreibverlauf und pro Anlage das ausgewertete Parametermodell, die rohe Parameterbeschreibung und die aktuellen Werte (etwa 0,7 MB). Zugangsdaten, Anlagen- und Gateway-IDs, der Anlagenname und persönliche Felder sind unkenntlich gemacht; die Werte von Seriennummern, IP- und MAC-Adressen, Datumsangaben, Uhrzeiten und Schaltzeiten sind geleert. Ein Maintainer kann aus der Datei eine Test-Fixture für deine Anlage machen.
- **Ein Schreibvorgang zeigt „nicht übernommen“**: Die Regelung meldete nach Ablauf des Wartefensters (ein Abfrageintervall plus 30 s, mindestens 5 Minuten) noch einen anderen Wert; die Ereignis-Entität *Schreibergebnis* meldet `not_applied`, und eine Warnung wird protokolliert. Eine abhängige Einstellung in der Regelung kann den Parameter begrenzen.
