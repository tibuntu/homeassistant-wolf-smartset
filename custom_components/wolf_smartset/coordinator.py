"""One DataUpdateCoordinator per SmartSet system (ADR-Polling-003, -021)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
import hashlib
from typing import TYPE_CHECKING, Any, override

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.httpx_client import SERVER_SOFTWARE, USER_AGENT
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.ssl import client_context
import httpx

from .api import (
    STATE_ERROR,
    STATE_OK,
    STATE_TIMEOUT,
    AuthError,
    LoginFailed,
    NoSession,
    ParameterReadError,
    PortalUnavailable,
    System,
    TooManyRequests,
    Value,
    WolfClient,
    WolfError,
    get_login_backoff,
    restore_login_backoff,
)
from .const import (
    BACKOFF_ISSUE_STEPS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DESCRIPTION_MAX_AGE,
    DOMAIN,
    FAULT_INTERVAL,
    LOGGER,
    MAX_BACKOFF,
)
from .model import Description, parse_description

if TYPE_CHECKING:
    from .write import WriteManager


def create_http_client() -> httpx.AsyncClient:
    """Own HTTP client with HA's SSL context and user agent.

    HA's shared or created httpx clients must not be closed by integrations, and
    their cookie jars are not ours alone. The login cookies belong to one account,
    so each config entry and each config flow gets its own client and closes it.
    """
    return httpx.AsyncClient(
        verify=client_context(), headers={USER_AGENT: SERVER_SOFTWARE}, timeout=30
    )


LOGIN_BACKOFF_STORE = f"{DOMAIN}.login_backoff"


async def async_login_backoff_hook(hass: HomeAssistant, username: str) -> Callable[[], None]:
    """Restore this account's login block and return the callback that persists it.

    The block survives restarts, so a restart during a portal block does not log in
    again (ADR-Client-015). Accounts are stored as SHA-256 of the lower-cased username.
    """
    if LOGIN_BACKOFF_STORE not in hass.data:
        store: Store[dict[str, list[float]]] = Store(hass, 1, LOGIN_BACKOFF_STORE)
        hass.data[LOGIN_BACKOFF_STORE] = (store, await store.async_load() or {})
    store, data = hass.data[LOGIN_BACKOFF_STORE]
    key = hashlib.sha256(username.lower().encode()).hexdigest()
    if key in data:
        until, failures = data[key]
        restore_login_backoff(username, until, int(failures))

    @callback
    def persist() -> None:
        state = get_login_backoff(username)
        if state is None:
            data.pop(key, None)
        else:
            data[key] = list(state)
        store.async_delay_save(lambda: data, 0)

    return persist


@dataclass
class WolfRuntimeData:
    """Shared HTTP client and API client plus one coordinator per selected system."""

    http: httpx.AsyncClient
    client: WolfClient
    coordinators: dict[int, WolfSystemCoordinator]
    writer: WriteManager
    faults: dict[int, WolfFaultCoordinator]


type WolfConfigEntry = ConfigEntry[WolfRuntimeData]

# value_id -> raw value string (None = unknown)
type WolfData = dict[int, str | None]


class WolfSystemCoordinator(DataUpdateCoordinator[WolfData]):
    """Poll the values of all enabled entities of one system."""

    config_entry: WolfConfigEntry
    description: Description
    # Unredacted GetGuiDescriptionForGateway response; the diagnostics redact it.
    raw_description: dict[str, Any]

    def __init__(
        self, hass: HomeAssistant, entry: WolfConfigEntry, client: WolfClient, system: System
    ) -> None:
        """Interval from the options; entities register their ParameterId as context."""
        self._interval = timedelta(
            seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            # HA's own debug logs repeat the name; the system name stays out (rule 2).
            name=DOMAIN,
            update_interval=self._interval,
        )
        self.client = client
        self.system = system
        self.access_level: int | None = None
        # Gateway online flag of the last system state, None when the portal did not answer.
        self.online: bool | None = None
        self.unreadable: set[int] = set()
        # Value ids read with State OK by the last successful poll.
        self.polled: set[int] = set()
        self.backoff_steps = 0
        self._description_loaded = dt_util.utcnow()

    @override
    async def _async_setup(self) -> None:
        try:
            raw = await self.client.get_description(self.system)
        except AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except WolfError as err:
            raise UpdateFailed(f"Cannot load the parameter description: {err}") from err
        self.raw_description = raw
        self.description = parse_description(raw)
        self._description_loaded = dt_util.utcnow()
        # Values embedded in the description seed the entities until the first poll.
        self.data = {p.value_id: p.value for p in self.description.parameters.values()}

    @override
    async def _async_update_data(self) -> WolfData:
        try:
            data = await self._poll()
        except AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (TooManyRequests, PortalUnavailable, LoginFailed) as err:
            self._back_off()
            raise UpdateFailed(
                f"Wolf SmartSet throttles requests or blocks the login: {err}"
            ) from err
        except WolfError as err:
            raise UpdateFailed(f"Error communicating with Wolf SmartSet: {err}") from err
        if self.backoff_steps:
            self.backoff_steps = 0
            self.update_interval = self._interval
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
        return data

    async def _poll(self) -> WolfData:
        self.online = None
        state = await self.client.get_system_state(self.system)
        self.online = state.online
        if not state.online:
            raise UpdateFailed("The Wolf system is offline")
        self.access_level = state.access_level
        if dt_util.utcnow() - self._description_loaded > DESCRIPTION_MAX_AGE:
            await self._refresh_description()

        parameters = self.description.parameters
        bundles: dict[int, list[int]] = {}
        for parameter_id in set(self.async_contexts()):
            parameter = parameters.get(parameter_id)
            if parameter and parameter.value_id not in self.unreadable:
                bundles.setdefault(parameter.bundle_id, []).append(parameter.value_id)

        data = dict(self.data or {})
        polled: set[int] = set()
        failed: set[int] = set()
        received = False
        for bundle_id, value_ids in bundles.items():
            for value in await self._read_bundle(bundle_id, sorted(value_ids), failed):
                received = True
                if value.state == STATE_OK and value.value is not None:
                    data[value.value_id] = value.value
                    polled.add(value.value_id)
                elif value.state in (STATE_TIMEOUT, STATE_ERROR):
                    data[value.value_id] = None
        if bundles and not received:
            # ioBroker saw throttling as empty answers rather than errors. Read errors on
            # every value are not about a value either: none is skipped (ADR-Polling-021).
            raise TooManyRequests("no value request returned a value")
        for value_id in sorted(failed):
            LOGGER.warning("Value %s cannot be read and is skipped from now on", value_id)
        self.unreadable |= failed
        self.polled = polled
        return data

    async def _read_bundle(
        self, bundle_id: int, value_ids: list[int], failed: set[int]
    ) -> list[Value]:
        """Read one bundle; values that fail alone and were never read are added to `failed`."""
        try:
            # Every read re-activates the bundle: after a restart the gateway sometimes
            # answers later reads with the values of the activating read (~70 min).
            return await self.client.get_values(self.system, bundle_id, value_ids, first=True)
        except ParameterReadError:
            if len(value_ids) == 1:
                if value_ids[0] in self.polled:
                    # Readable a poll ago: the error is not about this value, so the poll
                    # fails instead of freezing the value (ADR-Polling-021).
                    raise
                failed.add(value_ids[0])
                return []
        # One read per value finds the ones behind the error. Values the last poll read go
        # first, so gateway or portal trouble ends the poll after a single extra request.
        isolated: list[Value] = []
        for value_id in sorted(value_ids, key=lambda i: i not in self.polled):
            isolated += await self._read_bundle(bundle_id, [value_id], failed)
        return isolated

    async def _refresh_description(self) -> None:
        """Daily reload; a changed parameter set reloads the config entry."""
        raw = await self.client.get_description(self.system)
        new = parse_description(raw)
        self._description_loaded = dt_util.utcnow()
        # Once a day a value that stopped being readable may be isolated and skipped; until
        # then it fails the poll (ADR-Polling-021).
        self.polled = set()

        def shape(description: Description) -> set:
            return {
                (p.parameter_id, p.kind, p.bundle_id, p.device)
                for p in description.parameters.values()
            }

        if shape(new) != shape(self.description):
            LOGGER.info("Parameter description changed, reloading")
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
        self.raw_description = raw
        self.description = new

    @property
    def _issue_id(self) -> str:
        return f"throttled_{self.config_entry.entry_id}_{self.system.id}"

    def _back_off(self) -> None:
        self.backoff_steps += 1
        self.update_interval = min(self._interval * 2**self.backoff_steps, MAX_BACKOFF)
        LOGGER.warning(
            "Wolf SmartSet throttles the account or blocks its login, next poll in %s",
            self.update_interval,
        )
        if self.backoff_steps >= BACKOFF_ISSUE_STEPS:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="throttled",
                translation_placeholders={"system": self.system.name},
            )


class WolfFaultCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Read ReadFaultMessages of one system every 10 minutes (ADR-Polling-019).

    Separate from the value coordinator: a failed fault read makes only the fault
    entities unavailable. Data is the unredacted response; the diagnostics redact it.
    """

    config_entry: WolfConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: WolfConfigEntry, values: WolfSystemCoordinator
    ) -> None:
        """Fixed cadence, not an option (owner decision 2026-11-21)."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_faults",
            update_interval=FAULT_INTERVAL,
        )
        self.values = values

    @override
    async def _async_update_data(self) -> dict[str, Any]:
        if self.values.backoff_steps:
            # The value poll backs off from throttling or a login block; add no request.
            raise UpdateFailed("Fault read paused while Wolf SmartSet throttles the account")
        if isinstance(self.values.last_exception, ConfigEntryAuthFailed) or any(
            self.config_entry.async_get_active_flows(self.hass, {SOURCE_REAUTH})
        ):
            # HA stops the value poll after an auth failure; send nothing until reauth.
            raise UpdateFailed("Fault read paused until the account is re-authenticated")
        try:
            return await self.values.client.read_fault_messages(self.values.system)
        except NoSession as err:
            # The token expired since the last value poll, which renews it on its next
            # tick (ADR-Polling-020: the fault read never logs in). Keep the last result
            # while the value poll is healthy; it renews the token within one interval.
            if self.data is not None and self.values.last_update_success:
                LOGGER.debug("Fault read skipped until the value poll renews the session")
                return self.data
            raise UpdateFailed(f"Cannot read the fault messages: {err}") from err
        except WolfError as err:
            raise UpdateFailed(f"Cannot read the fault messages: {err}") from err
