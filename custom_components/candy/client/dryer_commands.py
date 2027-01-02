"""Command builders for Candy and Hoover tumble dryers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

# Confirmed via CandyTumbleDryerDualTechAxi.isAxiBianca (classes4.dex).
# Scoped to TD_SMARTPRO_* initially; other tdlibrary prefixes can be appended later.
MODERN_DRYER_PREFIXES: tuple[str, ...] = ("TD_SMARTPRO_",)

# Confirmed via DryerModel.createDryerModelFromInterfaceType & supportsDelayHalfHaour (classes2.dex)
_HALF_HOUR_DELAY_AESTHETICS: frozenset[str] = frozenset(
    {"SMARTPRO", "RAPIDO", "XCARE", "NEXT", "NEXI", "HDRY500"}
)

# Confirmed via com.candy.tdlibrary.utils.ConversionUtils (classes2.dex:41-60)
TD_TIME_KEY_TO_MINUTES: dict[int, int] = {
    1: 30,
    2: 45,
    3: 59,
    5: 70,
    6: 80,
    7: 90,
    8: 100,
    9: 110,
    10: 120,
    11: 130,
    12: 140,
    13: 150,
    14: 160,
    15: 170,
    16: 180,
    17: 190,
    18: 200,
    19: 210,
    20: 220,
}
TD_MINUTES_TO_TIME_KEY: dict[int, int] = {
    minutes: key for key, minutes in TD_TIME_KEY_TO_MINUTES.items()
}

# Confirmed via com.candy.tdlibrary.models.DryerProgramUIType (classes2.dex)
TD_RECIPE_UI_STANDARD = 1
TD_RECIPE_UI_TIMED = 2
TD_RECIPE_UI_EXTRA = 3

# Confirmed via com.candy.tdlibrary.realm.RecipeIdEncodings (classes2.dex:15-18)
_BASE62_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_RECIPE_REFERENCE_DATE = 25612719


def encode_dryer_recipe_id(
    ui_type: int, position_or_id: int, target_dt: datetime
) -> str:
    """Encode a tdlibrary RecipeId as Base62.

    Confirmed via com.candy.tdlibrary.realm.RecipeIdEncodings.encodeRecipeId
    (classes2.dex:109-119).
    """
    shifted_minutes = max(0, int(target_dt.timestamp()) // 60 - _RECIPE_REFERENCE_DATE)
    combined = int(f"{ui_type}{position_or_id:02d}{shifted_minutes:07d}")
    if combined == 0:
        return "0"
    digits: list[str] = []
    while combined > 0:
        digits.append(_BASE62_ALPHABET[combined % 62])
        combined //= 62
    return "".join(reversed(digits))


def decode_dryer_recipe_id(recipe_id: str | None) -> tuple[int, int] | None:
    """Decode a tdlibrary Base62 RecipeId into (ui_type, position_or_id).

    Confirmed via com.candy.tdlibrary.realm.RecipeIdEncodings.dryerProgramFromRecipeId
    (classes2.dex:121-138). Returns None if recipe_id is empty, '0', 'NULL', or
    does not decode to a 10-digit tdlibrary payload.
    """
    if not recipe_id or recipe_id in ("0", "NULL"):
        return None
    dec = 0
    for ch in recipe_id:
        idx = _BASE62_ALPHABET.find(ch)
        if idx < 0:
            return None
        dec = dec * 62 + idx
    dec_str = str(dec)
    if len(dec_str) != 10:
        return None
    ui_type = int(dec_str[0])
    if ui_type not in (TD_RECIPE_UI_STANDARD, TD_RECIPE_UI_TIMED, TD_RECIPE_UI_EXTRA):
        return None
    return ui_type, int(dec_str[1:3])


def compute_dryer_opt_mask(
    program_mask1: int, anticrease: bool, best_ironing: bool
) -> int:
    """Compute tdlibrary OptMsk register value for a dryer program.

    Confirmed via DryerProgram.Options & buildOptionMask (classes2.dex:326-332, 657-671):
    0 = NoOptions (when program mask1 == 0), 1 = NotUsed (mask1 != 0 and none enabled),
    4 = BestIroning, 16 = AntiCrease.
    """
    if program_mask1 == 0:
        return 0
    mask = 0
    if anticrease and (program_mask1 & 16):
        mask |= 16
    if best_ironing and (program_mask1 & 4):
        mask |= 4
    return mask if mask > 0 else 1


class DryerCommandBuilder(ABC):
    """Abstract interface for tumble dryer write command builders."""

    @abstractmethod
    def build_standard_start(
        self, selector_position: int, dry_level: int
    ) -> dict[str, str | int]:
        """Build parameters to start a standard drying cycle."""

    @abstractmethod
    def build_timed_start(
        self, selector_position: int, time_minutes: int
    ) -> dict[str, str | int]:
        """Build parameters to start a timed drying cycle."""

    @abstractmethod
    def build_rapid_start(
        self, selector_position: int, rapid_level: int
    ) -> dict[str, str | int]:
        """Build parameters to start a rapid drying cycle."""

    @abstractmethod
    def build_rapid_delay_start(
        self, selector_position: int, rapid_level: int, delay_minutes: int
    ) -> dict[str, str | int]:
        """Build parameters to schedule a delayed start for a rapid cycle."""

    @abstractmethod
    def build_delay_start(
        self, selector_position: int, dry_level: int, delay_minutes: int
    ) -> dict[str, str | int]:
        """Build parameters to schedule a delayed start for a standard cycle."""

    @abstractmethod
    def build_timed_delay_start(
        self, selector_position: int, time_minutes: int, delay_minutes: int
    ) -> dict[str, str | int]:
        """Build parameters to schedule a delayed start for a timed cycle."""

    @abstractmethod
    def build_stop(self, current_program: int) -> dict[str, str | int]:
        """Build parameters to stop or cancel the running cycle."""

    @abstractmethod
    def build_pause(self) -> dict[str, str | int]:
        """Build parameters to pause the active cycle."""

    @abstractmethod
    def build_resume(self) -> dict[str, str | int]:
        """Build parameters to resume a paused cycle."""

    @abstractmethod
    def build_cancel_anticrease(self) -> dict[str, str | int]:
        """Build parameters to cancel post-cycle anti-crease tumbling."""

    @abstractmethod
    def build_checkup_start(self) -> dict[str, str | int]:
        """Build parameters to start appliance diagnostic checkup."""

    @abstractmethod
    def build_checkup_reset(self) -> dict[str, str | int]:
        """Build parameters to reset appliance diagnostic checkup."""

    @abstractmethod
    def build_reset_warnings(self) -> dict[str, str | int]:
        """Build parameters to clear warning alerts on the appliance."""


class DualTechDryerCommandBuilder(DryerCommandBuilder):
    """Command builder for DualTech tumble dryers (TD_DIGIT_*, TD_LED_*)."""

    def build_standard_start(
        self, selector_position: int, dry_level: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "DryLev": dry_level,
            "StSt": 1,
        }

    def build_timed_start(
        self, selector_position: int, time_minutes: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "Time": time_minutes,
            "StSt": 1,
        }

    def build_rapid_start(
        self, selector_position: int, rapid_level: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "Rapido": rapid_level,
            "StSt": 1,
        }

    def build_rapid_delay_start(
        self, selector_position: int, rapid_level: int, delay_minutes: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "Rapido": rapid_level,
            "DelMd": 1,
            "DelVl": delay_minutes,
        }

    def build_delay_start(
        self, selector_position: int, dry_level: int, delay_minutes: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "DryLev": dry_level,
            "DelMd": 1,
            "DelVl": delay_minutes,
        }

    def build_timed_delay_start(
        self, selector_position: int, time_minutes: int, delay_minutes: int
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "Pa": 0,
            "Sel": 0,
            "PrNm": selector_position,
            "Time": time_minutes,
            "DelMd": 1,
            "DelVl": delay_minutes,
        }

    def build_stop(self, current_program: int) -> dict[str, str | int]:
        return {
            "Write": 1,
            "StSt": 0,
            "DelMd": 0,
            "PrNm": current_program,
        }

    def build_pause(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "SetPauseDryMgr": 1,
        }

    def build_resume(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "SetRestartDryMgr": 1,
        }

    def build_cancel_anticrease(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "DontTumbling": 1,
        }

    def build_checkup_start(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "CheckUpState": 1,
        }

    def build_checkup_reset(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "CheckUpState": 0,
        }

    def build_reset_warnings(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "ResetWarnings": 1,
        }


class ModernDryerCommandBuilder(DryerCommandBuilder):
    """Command builder for modern com.candy.tdlibrary tumble dryers (TD_SMARTPRO_*).

    Confirmed via DryerProgram.java (classes2.dex:600-699) and APIAccessor.java (455-496).
    """

    def build_standard_start(
        self,
        selector_position: int,
        dry_level: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "PrNm": selector_position,
            "DryLev": dry_level,
            "OptMsk": opt_mask,
            "RecipeId": recipe_id,
            "PrStr": pr_str,
            "StSt": 1,
        }

    def build_timed_start(
        self,
        selector_position: int,
        time_minutes: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        time_key = TD_MINUTES_TO_TIME_KEY.get(time_minutes)
        if time_key is None or time_key < 5:
            raise ValueError(
                f"Unsupported modern dryer timed duration: {time_minutes} minutes"
            )
        return {
            "Write": 1,
            "PrNm": selector_position,
            "Time": time_key,
            "OptMsk": opt_mask,
            "RecipeId": recipe_id,
            "PrStr": pr_str,
            "StSt": 1,
        }

    def build_rapid_start(
        self,
        selector_position: int,
        rapid_level: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        return {
            "Write": 1,
            "PrNm": selector_position,
            "Rapido": rapid_level,
            "OptMsk": opt_mask,
            "RecipeId": recipe_id,
            "PrStr": pr_str,
            "StSt": 1,
        }

    def build_delay_start(
        self,
        selector_position: int,
        dry_level: int,
        delay_minutes: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        params = self.build_standard_start(
            selector_position,
            dry_level,
            opt_mask=opt_mask,
            recipe_id=recipe_id,
            pr_str=pr_str,
        )
        params["DelMd"] = 1
        params["DelVl"] = delay_minutes
        return params

    def build_timed_delay_start(
        self,
        selector_position: int,
        time_minutes: int,
        delay_minutes: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        params = self.build_timed_start(
            selector_position,
            time_minutes,
            opt_mask=opt_mask,
            recipe_id=recipe_id,
            pr_str=pr_str,
        )
        params["DelMd"] = 1
        params["DelVl"] = delay_minutes
        return params

    def build_rapid_delay_start(
        self,
        selector_position: int,
        rapid_level: int,
        delay_minutes: int,
        *,
        opt_mask: int = 0,
        recipe_id: str = "",
        pr_str: str = "",
    ) -> dict[str, str | int]:
        params = self.build_rapid_start(
            selector_position,
            rapid_level,
            opt_mask=opt_mask,
            recipe_id=recipe_id,
            pr_str=pr_str,
        )
        params["DelMd"] = 1
        params["DelVl"] = delay_minutes
        return params

    def build_extra_start(
        self,
        selector_position: int,
        dry_level: int | None,
        time_key: int | None,
        rapid_level: int | None,
        opt_mask: int,
        recipe_id: str,
        pr_str: str,
    ) -> dict[str, str | int]:
        """Build parameters to start a downloadable extra drying cycle.

        Confirmed via DryerProgram.paramsStartExtraProgram (classes2.dex:673-693).
        """
        params: dict[str, str | int] = {"Write": 1}
        if dry_level is not None:
            params["DryLev"] = dry_level
        params["PrNm"] = selector_position
        if rapid_level is not None:
            params["Rapido"] = rapid_level
        if time_key is not None:
            params["Time"] = time_key
        params["OptMsk"] = opt_mask
        params["RecipeId"] = recipe_id
        params["PrStr"] = pr_str
        params["StSt"] = 1
        return params

    def build_extra_delay_start(
        self,
        selector_position: int,
        dry_level: int | None,
        time_key: int | None,
        rapid_level: int | None,
        delay_minutes: int,
        opt_mask: int,
        recipe_id: str,
        pr_str: str,
    ) -> dict[str, str | int]:
        """Build parameters to schedule a delayed downloadable extra drying cycle.

        Confirmed via DryerProgram.setDelayedStartParams & APIAccessor.startProgram
        (classes2.dex:600-618, 535-541).
        """
        params = self.build_extra_start(
            selector_position,
            dry_level,
            time_key,
            rapid_level,
            opt_mask,
            recipe_id,
            pr_str,
        )
        params["DelMd"] = 1
        params["DelVl"] = delay_minutes
        return params

    def build_stop(self, current_program: int) -> dict[str, str | int]:
        return {
            "Write": 1,
            "StSt": 0,
            "PrNm": current_program,
        }

    def build_pause(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "SetPauseDryMgr": 1,
        }

    def build_resume(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "SetRestartDryMgr": 1,
        }

    def build_cancel_anticrease(self) -> dict[str, str | int]:
        raise NotImplementedError(
            "Modern tdlibrary tumble dryers do not support DontTumbling"
        )

    def build_checkup_start(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "CheckUpState": 1,
        }

    def build_checkup_reset(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "CheckUpState": 0,
        }

    def build_reset_warnings(self) -> dict[str, str | int]:
        return {
            "Write": 1,
            "ResetWarnings": 1,
        }


def is_dualtech_dryer_interface(interface_type: str | None) -> bool:
    """Return True if interface_type corresponds to a DualTech tumble dryer."""
    if not interface_type:
        return False
    upper = interface_type.upper()
    return upper.startswith(("TD_DIGIT_", "TD_LED_")) or "DUAL" in upper


def is_modern_dryer_interface(interface_type: str | None) -> bool:
    """Return True if interface_type corresponds to a modern tdlibrary tumble dryer."""
    if not interface_type:
        return False
    return interface_type.upper().startswith(MODERN_DRYER_PREFIXES)


def is_supported_dryer_interface(interface_type: str | None) -> bool:
    """Return True if interface_type is a supported Full Control tumble dryer."""
    return is_dualtech_dryer_interface(interface_type) or is_modern_dryer_interface(
        interface_type
    )


def dryer_supports_half_hour_delay(interface_type: str | None) -> bool:
    """Return True if tumble dryer supports 30-minute delayed start steps.

    Confirmed via DryerModel.createDryerModelFromInterfaceType & supportsDelayHalfHaour
    (classes2.dex:50-122): format TD_<AESTHETIC>_<ELECTRONIC>_<TECH>_<TANK>.
    """
    if not interface_type:
        return False
    parts = interface_type.upper().split("_")
    return (
        len(parts) >= 3
        and parts[0] == "TD"
        and parts[1] in _HALF_HOUR_DELAY_AESTHETICS
        and parts[2] == "5D"
    )


def get_dryer_command_builder(interface_type: str) -> DryerCommandBuilder:
    """Return command builder instance matching the tumble dryer interface type."""
    if is_modern_dryer_interface(interface_type):
        return ModernDryerCommandBuilder()
    if is_dualtech_dryer_interface(interface_type):
        return DualTechDryerCommandBuilder()
    raise ValueError(f"Unsupported tumble dryer interface type: {interface_type}")
