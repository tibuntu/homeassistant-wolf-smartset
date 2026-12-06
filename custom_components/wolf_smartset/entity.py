"""Base entity for Wolf SmartSet parameters."""

from collections.abc import Iterable
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import WolfConfigEntry, WolfSystemCoordinator
from .model import Kind, Parameter

_EMPTY = {"", "-", "--", "---", "----"}


def system_device_fields(coordinator: WolfSystemCoordinator) -> dict[str, Any]:
    """Fields of the SmartSet system device, as device registry keyword arguments.

    A plain dict, not a DeviceInfo: Home Assistant 2026.12 made DeviceInfo a
    dataclass and deprecated unpacking it, while 2026.10 lacks its as_dict().
    """
    return {
        "identifiers": {(DOMAIN, str(coordinator.system.id))},
        "name": coordinator.system.name,
        "manufacturer": MANUFACTURER,
        "model": "SmartSet system",
        "configuration_url": "https://www.wolf-smartset.com/",
    }


def system_device_info(coordinator: WolfSystemCoordinator) -> DeviceInfo:
    """Device for the SmartSet system itself (gateway level)."""
    return DeviceInfo(**system_device_fields(coordinator))


def current_faults(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """CurrentMessages of a ReadFaultMessages response.

    Assumption: newest first, like the recorded history (Index 0 = newest). No current
    entry has been recorded yet (docs/discovery.md, 17.6), so CurrentMessages[0] being
    the newest fault is inferred, not measured.
    """
    return (data or {}).get("CurrentMessages") or []


def parse_number(raw: str | None) -> float | None:
    """Portal values are strings with '.' or ',' as the decimal separator."""
    if raw is None:
        return None
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return None


class WolfEntity(CoordinatorEntity[WolfSystemCoordinator]):
    """One parameter; its ParameterId is the coordinator context (ADR-Polling-003)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WolfSystemCoordinator, parameter: Parameter) -> None:
        """Name, IDs and device from the parameter model."""
        super().__init__(coordinator, context=parameter.parameter_id)
        self.parameter = parameter
        system_id = coordinator.system.id
        self._attr_unique_id = f"{system_id}_{parameter.parameter_id}"
        # Curated parameters are named through translations (ADR-Model-016); a name
        # attribute would win over the translation, so it is only set for the rest.
        if parameter.translation_key:
            self._attr_translation_key = parameter.translation_key
        else:
            self._attr_name = parameter.label
        self._attr_entity_registry_enabled_default = parameter.enabled_by_default
        # Curated controls are primary entities, other writable inputs are
        # configuration (ADR-Model-017).
        if (
            parameter.writable
            and parameter.kind in (Kind.NUMBER, Kind.SELECT)
            and not parameter.translation_key
        ):
            self._attr_entity_category = EntityCategory.CONFIG
        if parameter.device:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, f"{system_id}_{parameter.device}")},
                name=coordinator.description.devices[parameter.device],
                manufacturer=MANUFACTURER,
                via_device_id=dr.async_get_device_id_by_identifier(
                    coordinator.hass,
                    (DOMAIN, str(system_id)),
                    config_entry_id=coordinator.config_entry.entry_id,
                ),
            )
        else:
            self._attr_device_info = system_device_info(coordinator)

    @property
    def raw_value(self) -> str | None:
        """Last raw value string, None when unknown."""
        raw = (self.coordinator.data or {}).get(self.parameter.value_id)
        return None if raw is None or raw.strip() in _EMPTY else raw

    async def _async_write(self, target: str) -> None:
        """Every entity write goes through the pipeline (ADR-Writes-013)."""
        writer = self.coordinator.config_entry.runtime_data.writer
        await writer.async_write(
            self.coordinator, self.parameter, target, source="entity", entity=self
        )


def add_entities(
    entry: WolfConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    kinds: Iterable[Kind],
    factory: type[WolfEntity],
) -> None:
    """Create one entity per parameter of the given kinds, for every system."""
    wanted = set(kinds)
    async_add_entities(
        factory(coordinator, parameter)
        for coordinator in entry.runtime_data.coordinators.values()
        for parameter in coordinator.description.parameters.values()
        if parameter.kind in wanted
    )
