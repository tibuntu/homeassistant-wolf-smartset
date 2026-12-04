"""Setup, entities and polling (ADR-Polling-003)."""

import copy
from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.wolf_smartset.api import (
    AuthError,
    LoginFailed,
    ParameterReadError,
    SystemState,
    TooManyRequests,
    Value,
)
from custom_components.wolf_smartset.const import DESCRIPTION_MAX_AGE, DOMAIN


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entity_id(hass: HomeAssistant, domain: str, parameter_id: int | str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"1234_{parameter_id}")
    assert entity_id
    return entity_id


async def test_entities_and_devices(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """User-level parameters enabled, expert ones disabled; one device per submenu."""
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    registry = er.async_get(hass)
    dhw = registry.async_get(_entity_id(hass, "switch", 22004200000))
    sparfaktor = registry.async_get(_entity_id(hass, "sensor", 36000600001))
    assert dhw and not dhw.disabled
    assert sparfaktor and sparfaktor.disabled_by is er.RegistryEntryDisabler.INTEGRATION

    assert hass.states.get(dhw.entity_id).state == "off"  # seeded from the description
    setpoint = hass.states.get(_entity_id(hass, "number", 35000900000))
    assert (setpoint.state, setpoint.attributes["min"], setpoint.attributes["max"]) == (
        "50.0",
        25.0,
        65.0,
    )
    assert hass.states.get(_entity_id(hass, "select", 36005100001)).state == "Auto"

    devices = {
        d.name
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), mock_config_entry.entry_id)
    }
    assert devices == {"Home", "Heizgerät", "Bedienmodul BM-2 0", "Mischermodul MM1", "ISM"}


async def test_poll_only_enabled_parameters(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Expert bundles are not requested while their entities are disabled."""
    await _setup(hass, mock_config_entry)
    mock_client.get_values.reset_mock(side_effect=True)
    mock_client.get_values.return_value = [Value(22004200000, "1", 1)]
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    bundles = {call.args[1] for call in mock_client.get_values.call_args_list}
    assert bundles == {1000}
    assert hass.states.get(_entity_id(hass, "switch", 22004200000)).state == "on"


async def test_offline_makes_entities_unavailable(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An offline gateway skips value requests."""
    await _setup(hass, mock_config_entry)
    mock_client.get_values.reset_mock()
    mock_client.get_system_state.return_value = SystemState(False, 4)
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "switch", 22004200000)).state == STATE_UNAVAILABLE
    mock_client.get_values.assert_not_called()
    assert hass.states.get(_entity_id(hass, "binary_sensor", "connectivity")).state == "off"


async def test_connectivity_unknown_while_portal_fails(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Online after setup; unavailable when the system state request itself fails."""
    await _setup(hass, mock_config_entry)
    connectivity = _entity_id(hass, "binary_sensor", "connectivity")
    assert hass.states.get(connectivity).state == "on"
    mock_client.get_system_state.side_effect = TooManyRequests("x")
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(connectivity).state == STATE_UNAVAILABLE


async def test_throttling_backs_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Throttling doubles the interval, raises a repair issue, success resets it."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    mock_client.get_values.side_effect = TooManyRequests("x")
    for _ in range(3):
        freezer.tick(coordinator.update_interval)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert coordinator.update_interval == timedelta(seconds=960)
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"throttled_{mock_config_entry.entry_id}_1234"
    )

    mock_client.get_values.side_effect = None
    mock_client.get_values.return_value = [Value(22004200000, "0", 1)]
    freezer.tick(coordinator.update_interval)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert coordinator.update_interval == timedelta(seconds=120)
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"throttled_{mock_config_entry.entry_id}_1234"
    )


async def test_auth_error_starts_reauth(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A rejected password during setup starts the reauth flow."""
    mock_client.get_description.side_effect = AuthError("x")
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_unload_closes_session(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """Unload releases the portal session."""
    await _setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    mock_client.close.assert_awaited_once()


async def test_late_setup_failure_closes_session(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A failure after the first refresh must not leave the portal session open."""
    with patch(
        "custom_components.wolf_smartset.WriteManager.async_load", side_effect=OSError("disk")
    ):
        await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    mock_client.close.assert_awaited_once()


async def test_stop_closes_session(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """HA stop does not unload entries; an open session froze the values after a restart."""
    await _setup(hass, mock_config_entry)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    mock_client.close.assert_awaited_once()


async def test_device_change_keeps_entity(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A new device assignment moves the entity; unique_id and entity_id stay."""
    mock_config_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    system = device_registry.async_get_or_create(
        config_entry_id=mock_config_entry.entry_id, identifiers={(DOMAIN, "1234")}
    )
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "1234_27004800001",
        config_entry=mock_config_entry,
        device_id=system.id,
        suggested_object_id="home_verdichterfrequenz",
    )

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    new = registry.async_get(old.entity_id)
    assert new is not None
    assert (new.id, new.unique_id, new.entity_id) == (old.id, old.unique_id, old.entity_id)
    heat_generator = dr.async_get_device_id_by_identifier(
        hass, (DOMAIN, "1234_heizgerat"), config_entry_id=mock_config_entry.entry_id
    )
    assert new.device_id == heat_generator != system.id


async def test_blocked_login_retries_setup(
    hass: HomeAssistant, mock_client: MagicMock, mock_config_entry: MockConfigEntry
) -> None:
    """A blocked login is temporary: setup retry, no reauth flow."""
    mock_client.get_description.side_effect = LoginFailed("blocked")
    await _setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress()


async def test_blocked_login_backs_off(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """LoginFailed during a poll doubles the interval like throttling."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    mock_client.get_system_state.side_effect = LoginFailed("blocked")
    freezer.tick(coordinator.update_interval)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert coordinator.update_interval == timedelta(seconds=240)


async def test_unreadable_value_is_isolated(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A bundle read error is retried per value; a value never read is skipped from then on."""
    bad = 35000900000  # DHW setpoint

    def read(system: Any, bundle: int, ids: list[int], first: bool = False) -> list[Value]:
        if bad in ids:
            raise ParameterReadError("internal msg: ReadParameterValues error")
        return [Value(i, "1", 1) for i in ids]

    mock_client.get_values.side_effect = read
    await _setup(hass, mock_config_entry)

    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    assert coordinator.unreadable == {bad}
    assert f"Value {bad} cannot be read" in caplog.text
    assert hass.states.get(_entity_id(hass, "switch", 22004200000)).state == "on"

    mock_client.get_values.reset_mock()
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mock_client.get_values.call_args_list
    assert all(bad not in call.args[2] for call in mock_client.get_values.call_args_list)


def _read_error(system: Any, bundle: int, ids: list[int], first: bool = False) -> list[Value]:
    raise ParameterReadError("internal msg: ReadParameterValues error")


async def test_read_error_on_values_read_before_marks_none(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Gateway or portal trouble: the poll fails after one probe and polling resumes."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    healthy = mock_client.get_values.side_effect
    mock_client.get_values.side_effect = _read_error
    mock_client.get_values.reset_mock()
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert not coordinator.last_update_success
    assert coordinator.unreadable == set()
    # The bundle, then one value the last poll could read; not one request per value.
    assert mock_client.get_values.call_count == 2

    mock_client.get_values.side_effect = healthy
    mock_client.get_values.reset_mock()
    freezer.tick(coordinator.update_interval)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert coordinator.last_update_success
    assert len(mock_client.get_values.call_args.args[2]) > 40


async def test_read_errors_on_every_value_mark_none(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No value was ever read and none can be: nothing is skipped, the poll backs off."""
    healthy = mock_client.get_values.side_effect
    mock_client.get_values.side_effect = _read_error
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    assert not coordinator.last_update_success
    assert coordinator.unreadable == set()
    assert coordinator.backoff_steps == 1

    mock_client.get_values.side_effect = healthy
    mock_client.get_values.reset_mock()
    freezer.tick(coordinator.update_interval)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert coordinator.last_update_success
    assert len(mock_client.get_values.call_args.args[2]) > 40


async def test_value_turned_unreadable_is_skipped_after_the_daily_refresh(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A value that was readable fails the poll; the daily refresh lets it be isolated."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data.coordinators[1234]
    bad = 35000900000  # DHW setpoint

    def read(system: Any, bundle: int, ids: list[int], first: bool = False) -> list[Value]:
        if bad in ids:
            raise ParameterReadError("internal msg: ReadParameterValues error")
        return [Value(i, "1", 1) for i in ids]

    mock_client.get_values.side_effect = read
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not coordinator.last_update_success
    assert coordinator.unreadable == set()

    freezer.tick(DESCRIPTION_MAX_AGE + timedelta(seconds=130))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert coordinator.last_update_success
    assert coordinator.unreadable == {bad}


async def test_every_poll_activates_the_bundle(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Later reads must activate the bundle too; without it values froze after a restart."""
    await _setup(hass, mock_config_entry)
    mock_client.get_values.reset_mock()
    freezer.tick(timedelta(seconds=120))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    calls = mock_client.get_values.call_args_list
    assert calls
    assert all(call.kwargs["first"] for call in calls)


async def test_description_is_reloaded_daily(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a day the description is fetched again; an unchanged one reloads nothing."""
    await _setup(hass, mock_config_entry)
    mock_client.get_description.reset_mock()
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        freezer.tick(DESCRIPTION_MAX_AGE + timedelta(seconds=130))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert mock_client.get_description.await_count == 1
    reload.assert_not_called()


async def test_changed_description_reloads_the_entry(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    description: dict[str, Any],
) -> None:
    """A description with other parameters schedules a config entry reload.

    Setup and the daily reload both keep the raw description for the diagnostics.
    """
    await _setup(hass, mock_config_entry)
    coordinator = next(iter(mock_config_entry.runtime_data.coordinators.values()))
    assert coordinator.raw_description is description
    changed = copy.deepcopy(description)
    changed["MenuItems"][0]["TabViews"] = [
        tab for tab in changed["MenuItems"][0]["TabViews"] if tab["TabName"] != "Warmwasser"
    ]
    mock_client.get_description.return_value = changed
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        freezer.tick(DESCRIPTION_MAX_AGE + timedelta(seconds=130))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    reload.assert_called_once_with(mock_config_entry.entry_id)
    assert coordinator.raw_description is changed


@pytest.mark.parametrize(
    ("state", "expected"),
    [(ConfigEntryState.LOADED, True), (ConfigEntryState.NOT_LOADED, False)],
)
async def test_wolflink_issue_while_core_is_loaded(
    hass: HomeAssistant,
    mock_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    state: ConfigEntryState,
    expected: bool,
) -> None:
    """Only the entry state counts; the core entry's account data is never read."""
    wolflink = MockConfigEntry(domain="wolflink", data={})
    wolflink.add_to_hass(hass)
    wolflink.mock_state(hass, state)
    await _setup(hass, mock_config_entry)
    assert bool(ir.async_get(hass).async_get_issue(DOMAIN, "wolflink_active")) is expected
    # The core integration is not installed; teardown must not try to unload it.
    wolflink.mock_state(hass, ConfigEntryState.NOT_LOADED)
