"""Wolf SmartSet (read/write) integration."""

from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    CONF_PASSWORD,
    CONF_USERNAME,
    EVENT_HOMEASSISTANT_STOP,
    Platform,
)
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import httpx

from .api import System, WolfClient
from .const import CONF_SYSTEMS, DOMAIN, LOGGER
from .coordinator import (
    WolfConfigEntry,
    WolfFaultCoordinator,
    WolfRuntimeData,
    WolfSystemCoordinator,
    async_login_backoff_hook,
    create_http_client,
)
from .entity import system_device_fields
from .model import PLATFORMS as MODEL_PLATFORMS
from .write import WriteManager

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: WolfConfigEntry) -> bool:
    """One login for the account, one coordinator per selected system."""
    http = create_http_client()
    username = entry.data[CONF_USERNAME]
    client = WolfClient(
        http,
        username,
        entry.data[CONF_PASSWORD],
        on_login_backoff=await async_login_backoff_hook(hass, username),
    )
    try:
        await _async_setup(hass, entry, http, client)
    except Exception:
        # Wherever setup fails: a session left open freezes the values of the next start.
        await client.close()
        await http.aclose()
        raise
    # ponytail: HA 2026.11 wants None here and in async_unload_entry, but 2026.10
    # (hacs.json minimum) fails setup on None; 2026.11.3 ignores a bool from custom
    # integrations. Switch both to None when the minimum reaches 2026.11.
    return True


async def _async_setup(
    hass: HomeAssistant, entry: WolfConfigEntry, http: httpx.AsyncClient, client: WolfClient
) -> None:
    coordinators: dict[int, WolfSystemCoordinator] = {}
    for stored in entry.data[CONF_SYSTEMS]:
        coordinator = WolfSystemCoordinator(hass, entry, client, System(**stored))
        await coordinator.async_config_entry_first_refresh()
        coordinators[coordinator.system.id] = coordinator

    device_registry = dr.async_get(hass)
    for coordinator in coordinators.values():
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, **system_device_fields(coordinator)
        )
    # Systems dropped by the reconfigure flow: remove their devices (and with them
    # their entities). Identifiers are "<system id>" or "<system id>_<device>".
    selected = {str(i) for i in coordinators}
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if not any(i.split("_")[0] in selected for d, i in device.identifiers if d == DOMAIN):
            device_registry.async_remove_device(device.id)
    _check_wolflink(hass)

    writer = WriteManager(hass, entry)
    await writer.async_load()
    for coordinator in coordinators.values():
        # After each poll: confirm written values or correct them (ADR-Writes-013).
        entry.async_on_unload(
            coordinator.async_add_listener(partial(writer.async_check_pending, coordinator))
        )

    async def _close_session(_: Event) -> None:
        await client.close()

    # HA stop does not unload entries. A session left open keeps the gateway's push
    # bundles, and the next start reads frozen values for ~70 min until it expires.
    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _close_session))
    # Own 10-minute cadence per system; a failure leaves setup and value entities alone.
    # The coordinators stop with the entry (config_entry.async_on_unload in HA's base class).
    faults = {i: WolfFaultCoordinator(hass, entry, c) for i, c in coordinators.items()}
    for fault_coordinator in faults.values():
        await fault_coordinator.async_refresh()
    entry.runtime_data = WolfRuntimeData(http, client, coordinators, writer, faults)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _remove_stale_entities(hass, entry)
    # The first refresh ran before any entity was listening; poll the enabled
    # parameters now instead of waiting a full interval with unknown states.
    for coordinator in coordinators.values():
        await coordinator.async_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: WolfConfigEntry) -> bool:
    """Release the portal session and the HTTP client."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.close()
        await entry.runtime_data.http.aclose()
    return unloaded


def _remove_stale_entities(hass: HomeAssistant, entry: WolfConfigEntry) -> None:
    """Drop the number and select entries 0.6.0 left behind for expert parameters.

    0.6.0 made expert parameters read-only sensors. An entry is stale only when it is a
    number or select, its parameter is an expert parameter the current description maps
    to a sensor, and a sensor entry with the same unique ID exists. This is narrower
    than "the platform changed": the kind of a writable parameter can flip when the
    portal returns a partial description (a missing tab, IsReadOnly or limits), and that
    must not delete a live, user-renamed entity. Expert parameters are read-only by
    design (ExpertLogin is never called), so a hiccup cannot flip theirs. Parameters
    missing from the description stay too.

    The user's customisation moves to the sensor where the sensor has none, and an
    enabled stale entry enables a sensor the integration disabled (never one the user
    disabled). Enabling makes HA reload the entry ~30 s later; the stale entry is gone
    by then, so the reload finds nothing to do.
    """
    registry = er.async_get(hass)
    coordinators = entry.runtime_data.coordinators
    for stale in er.async_entries_for_config_entry(registry, entry.entry_id):
        if stale.domain not in ("number", "select"):
            continue
        system_id, _, parameter_id = stale.unique_id.partition("_")
        if not (system_id.isdigit() and parameter_id.isdigit()):
            continue
        coordinator = coordinators.get(int(system_id))
        parameter = coordinator and coordinator.description.parameters.get(int(parameter_id))
        if not (
            parameter
            and parameter.expert
            and parameter.kind
            and MODEL_PLATFORMS[parameter.kind] == "sensor"
        ):
            continue
        sibling_id = registry.async_get_entity_id("sensor", DOMAIN, stale.unique_id)
        sibling = sibling_id and registry.async_get(sibling_id)
        if not sibling:
            continue
        changes: dict[str, Any] = {
            field: getattr(stale, field)
            for field in ("name", "icon", "area_id")
            if getattr(stale, field) is not None and getattr(sibling, field) is None
        }
        if stale.labels and not sibling.labels:
            changes["labels"] = stale.labels
        # A new entry's aliases are [COMPUTED_NAME]; only text aliases are the user's.
        if _user_aliases(stale) and not _user_aliases(sibling):
            changes["aliases"] = stale.aliases
        if stale.hidden_by is er.RegistryEntryHider.USER and sibling.hidden_by is None:
            changes["hidden_by"] = er.RegistryEntryHider.USER
        if not stale.disabled_by and sibling.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            changes["disabled_by"] = None
        if changes:
            registry.async_update_entity(sibling.entity_id, **changes)
        # Entity and unique IDs carry the system name or ID; the ParameterId does not.
        LOGGER.info("Expert parameter %s moved from %s to sensor", parameter_id, stale.domain)
        registry.async_remove(stale.entity_id)


def _user_aliases(entry: er.RegistryEntry) -> bool:
    return any(isinstance(alias, str) for alias in entry.aliases)


def _check_wolflink(hass: HomeAssistant) -> None:
    """Warn while core wolflink is loaded (ADR-Integration-000).

    Only the entry state is used; another integration's stored data is not ours to read.
    """
    if any(
        e.state is ConfigEntryState.LOADED for e in hass.config_entries.async_entries("wolflink")
    ):
        ir.async_create_issue(
            hass,
            DOMAIN,
            "wolflink_active",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="wolflink_active",
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, "wolflink_active")
