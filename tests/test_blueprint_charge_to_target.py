"""The charge-to-target blueprint repeats "1x Warmwasser" until the tank is warm."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta
from pathlib import Path
import shutil
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml
import pytest
from pytest_homeassistant.common import async_fire_time_changed, async_mock_service

RELATIVE = Path("blueprints/automation/wolf_smartset/dhw_charge_to_target.yaml")
BLUEPRINT = Path(__file__).parent.parent / RELATIVE
BLUEPRINT_DE = BLUEPRINT.with_name("dhw_charge_to_target_de.yaml")

TOGGLE = "input_boolean.charge"
SWITCH = "switch.wolf_one_time_dhw_charge"
TANK = "sensor.dhw_temp"
SETPOINT = "number.wolf_set_dhw_temperature"
FAULT = "binary_sensor.wolf_fault"
INPUTS = {
    "toggle": TOGGLE,
    "dhw_switch": SWITCH,
    "dhw_temperature_sensor": TANK,
    "dhw_setpoint": SETPOINT,
    "fault_sensor": FAULT,
}
DEFAULTS = {"tolerance": 0.5, "max_charges": 3, "finish_actions": []}
REPORT = {
    "action": "test.report",
    "data": {
        "result": "{{ result }}",
        "tank": "{{ tank_temperature }}",
        "target": "{{ target_temperature }}",
    },
}


@pytest.mark.parametrize("path", [BLUEPRINT, BLUEPRINT_DE], ids=["en", "de"])
def test_blueprint_schema(path: Path) -> None:
    """The file passes Home Assistant's blueprint schema and declares what the README lists."""
    data = load_yaml(str(path))
    BLUEPRINT_SCHEMA(data)
    blueprint = Blueprint(data, expected_domain="automation", schema=BLUEPRINT_SCHEMA)
    assert set(blueprint.inputs) == {*INPUTS, *DEFAULTS}
    inputs = data["blueprint"]["input"]
    assert {k: v["default"] for k, v in inputs.items() if "default" in v} == DEFAULTS
    for key, domain in (
        ("dhw_switch", "switch"),
        ("dhw_setpoint", "number"),
        ("fault_sensor", "binary_sensor"),
    ):
        entity = selector.validate_selector(inputs[key]["selector"])["entity"]
        assert entity["integration"] == "wolf_smartset"
        assert entity["domain"] == [domain]
    assert data["blueprint"]["source_url"].endswith(path.name)


class Rig:
    """The automation with a real toggle helper and a fake "1x Warmwasser" switch."""

    def __init__(self, hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
        """Register the fakes; the switch follows its services like the real one."""
        self.hass = hass
        self.freezer = freezer
        self.writes: list[str] = []
        self.applied = True  # False: dry run, the switch stays as it is
        self.error: Exception | None = None
        self.reports = async_mock_service(hass, "test", "report")
        hass.services.async_register("switch", "turn_on", self._write)
        hass.services.async_register("switch", "turn_off", self._write)
        self.set(SWITCH, "off")
        self.set(TANK, "25")
        self.set(SETPOINT, "48")
        self.set(FAULT, "off")

    async def _write(self, call: ServiceCall) -> None:
        assert call.data["entity_id"] == [SWITCH]
        self.writes.append(call.service)
        if self.error:
            raise self.error
        if self.applied:
            self.set(SWITCH, call.service.removeprefix("turn_"))

    def set(self, entity_id: str, state: str) -> None:
        """Set a fake entity's state."""
        self.hass.states.async_set(entity_id, state)

    def state(self, entity_id: str) -> str:
        """Return the state of an entity."""
        state = self.hass.states.get(entity_id)
        assert state
        return state.state

    async def settle(self) -> None:
        """Let the loop run; async_block_till_done would wait for the running delay."""
        for _ in range(100):
            await asyncio.sleep(0)

    async def change(self, entity_id: str, state: str) -> None:
        """Set a state and let the automation react."""
        self.set(entity_id, state)
        await self.settle()

    async def toggle(self, state: str) -> None:
        """Turn the helper on or off as the user does."""
        await self.hass.services.async_call(
            "input_boolean", f"turn_{state}", {"entity_id": TOGGLE}, blocking=True
        )
        await self.settle()

    async def minutes(self, count: int) -> None:
        """Move the time minute by minute."""
        for _ in range(count):
            self.freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(self.hass)
            await self.settle()

    async def charge(self, tank: str) -> None:
        """Let a charge run for an hour and end it as the controller does."""
        await self.minutes(60)
        await self.change(TANK, tank)
        await self.change(SWITCH, "off")

    def assert_finished(self, result: str) -> None:
        """One report with this result, toggle and charge off."""
        assert [call.data["result"] for call in self.reports] == [result]
        assert self.state(TOGGLE) == "off"
        assert self.state(SWITCH) == "off"


Setup = Callable[..., Awaitable[Rig]]


@pytest.fixture
def setup(hass: HomeAssistant, freezer: FrozenDateTimeFactory, tmp_path: Path) -> Setup:
    """Return a function that instantiates the blueprint, with optional inputs."""

    async def _setup(*, toggle: bool = False, **inputs: Any) -> Rig:
        target = tmp_path / RELATIVE
        target.parent.mkdir(parents=True)
        shutil.copy(BLUEPRINT, target)
        hass.config.config_dir = str(tmp_path)
        rig = Rig(hass, freezer)
        assert await async_setup_component(
            hass, "input_boolean", {"input_boolean": {"charge": {"initial": toggle}}}
        )
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "use_blueprint": {
                        "path": "wolf_smartset/dhw_charge_to_target.yaml",
                        "input": {**INPUTS, "finish_actions": [REPORT], **inputs},
                    }
                }
            },
        )
        await hass.async_block_till_done()
        return rig

    return _setup


async def test_second_charge_reaches_the_target(setup: Setup) -> None:
    """A charge that ends below the target is started again; the target ends the run."""
    rig = await setup()
    await rig.toggle("on")
    assert rig.writes == ["turn_on"]
    await rig.charge("44.7")
    assert rig.writes == ["turn_on", "turn_on"]

    await rig.minutes(20)
    await rig.change(TANK, "47.4")
    assert not rig.reports
    await rig.change(TANK, "47.5")
    rig.assert_finished("reached")
    assert rig.reports[0].data == {"result": "reached", "tank": 47.5, "target": 47.5}
    assert rig.writes == ["turn_on", "turn_on", "turn_off"]

    await rig.minutes(120)
    assert len(rig.writes) == 3


async def test_setpoint_is_read_live(setup: Setup) -> None:
    """A setpoint lowered during the run ends it."""
    rig = await setup(tolerance=1)
    await rig.toggle("on")
    await rig.change(TANK, "44")
    await rig.minutes(10)
    assert not rig.reports
    await rig.change(SETPOINT, "45")
    rig.assert_finished("reached")
    assert rig.writes == ["turn_on", "turn_off"]


@pytest.mark.parametrize("elapsed", [1, 30], ids=["in the delay", "in the wait"])
async def test_user_stops_the_run(setup: Setup, elapsed: int) -> None:
    """Toggle off ends the charge once, without finish actions or later writes."""
    rig = await setup()
    await rig.toggle("on")
    await rig.minutes(elapsed)
    await rig.toggle("off")
    assert rig.writes == ["turn_on", "turn_off"]
    await rig.minutes(120)
    assert rig.writes == ["turn_on", "turn_off"]
    assert not rig.reports


async def test_target_never_reached(setup: Setup) -> None:
    """The run gives up after the maximum number of charges."""
    rig = await setup(max_charges=2)
    await rig.toggle("on")
    await rig.charge("35")
    await rig.charge("40")
    rig.assert_finished("not_reached")
    assert rig.writes == ["turn_on", "turn_on"]


async def test_running_charge_is_adopted(setup: Setup) -> None:
    """A charge that is already on is not started again."""
    rig = await setup()
    await rig.change(SWITCH, "on")
    await rig.toggle("on")
    await rig.minutes(10)
    assert not rig.writes
    await rig.change(TANK, "48")
    rig.assert_finished("reached")
    assert rig.writes == ["turn_off"]


@pytest.mark.parametrize("order", [(TANK, SWITCH), (SWITCH, TANK)], ids=["tank", "switch"])
async def test_target_and_end_in_one_poll(setup: Setup, order: tuple[str, str]) -> None:
    """The controller ends the charge in the poll that reaches the target: no further write."""
    rig = await setup()
    await rig.toggle("on")
    await rig.minutes(30)
    # Like a poll: the coordinator updates all entities before the automation runs.
    for entity_id in order:
        rig.set(entity_id, {TANK: "47.7", SWITCH: "off"}[entity_id])
    await rig.settle()
    rig.assert_finished("reached")
    await rig.minutes(10)
    assert rig.writes == ["turn_on"]


async def test_warm_tank_writes_nothing(setup: Setup) -> None:
    """A tank at the target needs no charge."""
    rig = await setup()
    await rig.change(TANK, "47.9")
    await rig.toggle("on")
    rig.assert_finished("reached")
    assert not rig.writes


@pytest.mark.parametrize("gone", [(SWITCH, TANK, SETPOINT, FAULT), (TANK,), (SETPOINT,)])
async def test_unavailable_entities(setup: Setup, gone: tuple[str, ...]) -> None:
    """Entities that drop out during a charge cause no write and no false success."""
    rig = await setup()
    await rig.toggle("on")
    await rig.minutes(10)
    before = {entity_id: rig.state(entity_id) for entity_id in gone}
    for entity_id in gone:
        await rig.change(entity_id, "unavailable")
    await rig.minutes(10)
    for entity_id, state in before.items():
        await rig.change(entity_id, state)
    await rig.minutes(10)
    assert rig.writes == ["turn_on"]
    assert not rig.reports
    await rig.change(TANK, "48")
    rig.assert_finished("reached")
    assert rig.writes == ["turn_on", "turn_off"]


async def test_entities_never_available(setup: Setup) -> None:
    """Without values the run ends as not reached, with empty temperatures and no write."""
    rig = await setup(max_charges=1)
    for entity_id in (SWITCH, TANK, SETPOINT):
        rig.set(entity_id, "unavailable")
    await rig.toggle("on")
    await rig.minutes(30 + 3 + 75)
    assert rig.reports[0].data == {"result": "not_reached", "tank": None, "target": None}
    assert rig.state(TOGGLE) == "off"
    assert not rig.writes


async def test_fault_ends_the_run(setup: Setup) -> None:
    """A fault ends the charge and is reported."""
    rig = await setup()
    await rig.toggle("on")
    await rig.minutes(10)
    await rig.change(FAULT, "on")
    rig.assert_finished("fault")
    assert rig.writes == ["turn_on", "turn_off"]


@pytest.mark.parametrize("error", [HomeAssistantError("rate limit"), ValueError("bug")])
async def test_failing_write(setup: Setup, error: Exception) -> None:
    """A turn_on that raises does not abort the run."""
    rig = await setup()
    rig.error = error
    await rig.toggle("on")
    assert rig.state(TOGGLE) == "on"
    await rig.minutes(3)
    assert rig.writes == ["turn_on"] * 2
    await rig.minutes(6)
    rig.assert_finished("not_reached")
    assert rig.writes == ["turn_on"] * 3


async def test_dry_run(setup: Setup) -> None:
    """With dry run the switch stays off: one attempt every 3 minutes, then the run ends."""
    rig = await setup()
    rig.applied = False
    await rig.toggle("on")
    await rig.minutes(8)
    assert not rig.reports
    await rig.minutes(1)
    rig.assert_finished("not_reached")
    assert rig.writes == ["turn_on"] * 3


@pytest.mark.parametrize("running", [True, False])
async def test_resumes_after_restart(hass: HomeAssistant, setup: Setup, running: bool) -> None:
    """Home Assistant starts with the toggle on: the run waits for the entities and goes on."""
    hass.set_state(CoreState.not_running)
    rig = await setup(toggle=True)
    for entity_id in (SWITCH, TANK, SETPOINT, FAULT):
        rig.set(entity_id, "unavailable")
    await hass.async_start()
    await rig.settle()
    await rig.minutes(2)
    assert not rig.writes

    rig.set(FAULT, "off")
    rig.set(SETPOINT, "48")
    rig.set(SWITCH, "on" if running else "off")
    await rig.change(TANK, "30")
    assert rig.writes == ([] if running else ["turn_on"])
    await rig.minutes(10)
    await rig.change(TANK, "48")
    rig.assert_finished("reached")


async def test_start_with_toggle_off(hass: HomeAssistant, setup: Setup) -> None:
    """Home Assistant starts with the toggle off: nothing happens."""
    hass.set_state(CoreState.not_running)
    rig = await setup()
    await hass.async_start()
    await rig.settle()
    await rig.minutes(5)
    assert not rig.writes
    assert not rig.reports


async def test_no_finish_actions(setup: Setup) -> None:
    """The default, no finish actions, works."""
    rig = await setup(finish_actions=[])
    await rig.change(TANK, "48")
    await rig.toggle("on")
    assert rig.state(TOGGLE) == "off"


@pytest.mark.parametrize(
    "action",
    [
        {"action": "test.fails"},
        {"action": "test.report", "data": {"x": "{{ 1 / 0 }}"}},
        {"condition": "template", "value_template": "{{ result == 'fault' }}"},
    ],
    ids=["error", "template error", "false condition"],
)
async def test_finish_action_ends_early(hass: HomeAssistant, setup: Setup, action: dict) -> None:
    """A failing finish action or a false condition does not delay the reset."""
    async_mock_service(hass, "test", "fails", raise_exception=HomeAssistantError("offline"))
    rig = await setup(finish_actions=[action, REPORT])
    await rig.change(SWITCH, "on")
    await rig.change(TANK, "48")
    await rig.toggle("on")
    assert not rig.reports
    assert rig.state(TOGGLE) == "off"
    assert rig.writes == ["turn_off"]


@pytest.mark.parametrize(
    "action",
    [
        {"action": "notify.no_such_phone"},
        {"stop": "done"},
        {"stop": "broken", "error": True},
        {"delay": {"hours": 1}},
    ],
    ids=["unknown action", "stop", "stop with error", "too long"],
)
async def test_finish_action_breaks_the_run(
    hass: HomeAssistant, setup: Setup, action: dict
) -> None:
    """What continue_on_error does not cover resets the toggle after 5 minutes."""
    # The reset cancels the run before Home Assistant collects the error of the broken
    # branch; asyncio then reports it as never retrieved, which fails the hass fixture.
    hass.loop.set_exception_handler(lambda _loop, _context: None)
    rig = await setup(finish_actions=[action])
    await rig.change(SWITCH, "on")
    await rig.change(TANK, "48")
    await rig.toggle("on")
    await rig.minutes(4)
    assert rig.state(TOGGLE) == "on"
    await rig.minutes(1)
    assert rig.state(TOGGLE) == "off"
    assert rig.writes == ["turn_off"]
