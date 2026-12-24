"""AgentDecision-4B, served locally — and the measured reason it cannot be served on this box.

WHY THIS FILE REFUSES INSTEAD OF TRYING
---------------------------------------
The bake-off must never hang. A 4B model loaded on a machine without a GPU and with 0.32 GB of
free RAM does not fail — it swaps, then thrashes, then times out an hour later with no useful
number. So `preflight()` measures the machine, computes what the model needs, and raises
`ModelUnavailable` with the shortfall as arithmetic the reader can check.

The measurement is deliberately conservative and explicit:

    bf16 weights  = params_b * 2 bytes/param
    q8 weights    = params_b * 1
    q4 weights    = params_b * 0.55   (4-bit plus scales/zeros, measured on GGUF files)
    runtime       = 1.5 GB           (tokeniser, activations, KV cache for a 4k context)
    need          = weights + runtime
    GPU path needs need <= VRAM; CPU path needs need <= AVAILABLE RAM (not total)

`estimate_tokens_per_s` is labelled an estimate: without weights on disk it cannot be measured,
and pretending otherwise would be the exact failure mode this rig exists to catch.

NOTHING HERE IS A SILENT FALLBACK. If the hardware were sufficient but the runtime packages were
missing, that is also `ModelUnavailable` — not a shrug, not a rule-scorer answer wearing the 4B's
name.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from dataclasses import dataclass, field
from typing import Any, Mapping

try:  # package import
    from ..protocol import ModelError, ModelUnavailable
except ImportError:  # direct execution
    from pathlib import Path as _Path

    for _parent in _Path(__file__).resolve().parents:
        if (_parent / "_warehouse" / "tools" / "jev" / "bakeoff" / "protocol.py").exists():
            sys.path.insert(0, str(_parent))
            break
    from _warehouse.tools.jev.bakeoff.protocol import ModelError, ModelUnavailable  # type: ignore[no-redef]

GB = 1024 ** 3
#: bytes per parameter by quantisation, plus a fixed runtime allowance.
BYTES_PER_PARAM = {"bf16": 2.0, "fp16": 2.0, "q8": 1.0, "int8": 1.0, "q4": 0.55, "int4": 0.55}
RUNTIME_GB = 1.5
#: Rough CPU throughput for a 4B q4 model on one modern core; scales sub-linearly with cores.
TOKENS_PER_S_PER_CORE = 0.8


@dataclass(frozen=True)
class Hardware:
    """What this machine actually has. Every field measured, none assumed."""

    total_ram_gb: float
    available_ram_gb: float
    cpu_cores: int
    cuda_available: bool
    gpu_name: str | None = None
    vram_gb: float | None = None
    torch_version: str | None = None
    disk_free_gb: float = 0.0
    platform: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_ram_gb": round(self.total_ram_gb, 2),
            "available_ram_gb": round(self.available_ram_gb, 2),
            "cpu_cores": self.cpu_cores,
            "cuda_available": self.cuda_available,
            "gpu_name": self.gpu_name,
            "vram_gb": None if self.vram_gb is None else round(self.vram_gb, 2),
            "torch_version": self.torch_version,
            "disk_free_gb": round(self.disk_free_gb, 1),
            "platform": self.platform,
        }


def _windows_memory() -> tuple[float, float]:
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.ullTotalPhys / GB, status.ullAvailPhys / GB


def _ram_gb() -> tuple[float, float]:
    """(total, available) in GB. psutil first, then platform APIs, then /proc."""
    try:
        import psutil  # type: ignore

        mem = psutil.virtual_memory()
        return mem.total / GB, mem.available / GB
    except Exception:  # noqa: BLE001 - fall through to platform-specific readers
        pass
    if os.name == "nt":
        try:
            return _windows_memory()
        except Exception:  # noqa: BLE001
            pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            values = {}
            for line in handle:
                key, _, rest = line.partition(":")
                values[key.strip()] = float(rest.strip().split()[0])  # kB
        return values.get("MemTotal", 0.0) / (1024 ** 2), values.get("MemAvailable", 0.0) / (1024 ** 2)
    except Exception:  # noqa: BLE001
        return 0.0, 0.0


def probe_hardware() -> Hardware:
    """Measure the machine. Never raises: an unmeasurable field becomes 0/None and is reported."""
    total_ram, available_ram = _ram_gb()
    cuda, gpu_name, vram, torch_version = False, None, None, None
    if importlib.util.find_spec("torch") is not None:
        try:
            import torch  # type: ignore

            torch_version = str(getattr(torch, "__version__", "unknown"))
            cuda = bool(torch.cuda.is_available())
            if cuda:
                gpu_name = str(torch.cuda.get_device_name(0))
                vram = torch.cuda.get_device_properties(0).total_memory / GB
        except Exception:  # noqa: BLE001 - a broken torch install is "no GPU", not a crash
            cuda = False
    try:
        disk_free = shutil.disk_usage(os.path.expanduser("~")).free / GB
    except Exception:  # noqa: BLE001
        disk_free = 0.0
    return Hardware(
        total_ram_gb=total_ram, available_ram_gb=available_ram, cpu_cores=os.cpu_count() or 1,
        cuda_available=cuda, gpu_name=gpu_name, vram_gb=vram, torch_version=torch_version,
        disk_free_gb=disk_free, platform=sys.platform,
    )


@dataclass(frozen=True)
class Requirement:
    """What the model needs, and the shortfall against what exists. All GB."""

    params_b: float
    quant: str
    weights_gb: float
    runtime_gb: float
    need_gb: float
    path: str            # "gpu" | "cpu"
    available_gb: float
    shortfall_gb: float
    estimated_tokens_per_s: float | None

    @property
    def feasible(self) -> bool:
        return self.shortfall_gb <= 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "params_b": self.params_b, "quant": self.quant,
            "weights_gb": round(self.weights_gb, 2), "runtime_gb": self.runtime_gb,
            "need_gb": round(self.need_gb, 2), "path": self.path,
            "available_gb": round(self.available_gb, 2),
            "shortfall_gb": round(self.shortfall_gb, 2), "feasible": self.feasible,
            "estimated_tokens_per_s": self.estimated_tokens_per_s,
            "estimate_note": "throughput is estimated from cores; not measured, no weights present",
        }


def assess(hardware: Hardware, *, params_b: float = 4.0, quant: str = "bf16") -> Requirement:
    """Arithmetic, stated so it can be argued with. Prefers GPU when VRAM allows."""
    per_param = BYTES_PER_PARAM.get(quant.lower(), 2.0)
    weights_gb = params_b * 1e9 * per_param / GB
    need_gb = weights_gb + RUNTIME_GB
    if hardware.cuda_available and hardware.vram_gb is not None:
        available, path = hardware.vram_gb, "gpu"
        tokens = None
    else:
        available, path = hardware.available_ram_gb, "cpu"
        tokens = round(hardware.cpu_cores * TOKENS_PER_S_PER_CORE, 2)
    return Requirement(params_b=params_b, quant=quant.lower(), weights_gb=weights_gb,
                       runtime_gb=RUNTIME_GB, need_gb=need_gb, path=path,
                       available_gb=available, shortfall_gb=need_gb - available,
                       estimated_tokens_per_s=tokens)


RUNTIME_PACKAGES = ("torch", "transformers", "safetensors")


def missing_packages(packages: tuple[str, ...] = RUNTIME_PACKAGES) -> list[str]:
    return [name for name in packages if importlib.util.find_spec(name) is None]


def refusal_message(hardware: Hardware, requirement: Requirement, missing: list[str]) -> str:
    """One paragraph an operator can act on, with the numbers inline."""
    where = (f"GPU {hardware.gpu_name} with {hardware.vram_gb:.1f} GB VRAM" if requirement.path == "gpu"
             else f"CPU only ({hardware.cpu_cores} cores, {hardware.total_ram_gb:.1f} GB RAM, "
                  f"{hardware.available_ram_gb:.2f} GB available)")
    return (
        f"cannot serve a {requirement.params_b:g}B model at {requirement.quant} on this machine: "
        f"{where}. It needs ~{requirement.need_gb:.2f} GB "
        f"({requirement.weights_gb:.2f} GB weights + {requirement.runtime_gb:.1f} GB runtime) and "
        f"{requirement.available_gb:.2f} GB is available, a shortfall of "
        f"{requirement.shortfall_gb:.2f} GB. "
        + (f"Runtime packages missing: {', '.join(missing)}. " if missing else "")
        + ("At an estimated {:.1f} tok/s on CPU, 83 cases would take hours even if it fitted."
           .format(requirement.estimated_tokens_per_s) if requirement.estimated_tokens_per_s else "")
    ).strip()


@dataclass
class AgentDecisionLocalModel:
    """Local HF serving for `JevAgentHarness/AgentDecision-4B`. Refuses politely when it cannot."""

    model_id: str = "AgentDecision-4B"
    kind: str = "local_hf"
    repo_id: str = "JevAgentHarness/AgentDecision-4B"
    params_b: float = 4.0
    quant: str = "bf16"
    device: str = "auto"
    hardware: Hardware | None = None

    def __post_init__(self) -> None:
        self.hardware = self.hardware or probe_hardware()

    def measurement(self) -> dict[str, Any]:
        requirement = assess(self.hardware, params_b=self.params_b, quant=self.quant)
        missing = missing_packages()
        return {
            "hardware": self.hardware.to_dict(),
            "requirement": requirement.to_dict(),
            "missing_packages": missing,
            "model": {"repo_id": self.repo_id, "params_b": self.params_b, "quant": self.quant},
        }

    def preflight(self) -> dict[str, Any]:
        """Raise ModelUnavailable with the measured shortfall, or report readiness."""
        hardware = self.hardware or probe_hardware()
        requirement = assess(hardware, params_b=self.params_b, quant=self.quant)
        missing = missing_packages()
        if not requirement.feasible:
            raise ModelUnavailable(
                self.model_id,
                refusal_message(hardware, requirement, missing),
                remedy=(f"run this adapter where {requirement.need_gb:.1f} GB of "
                        f"{'VRAM' if requirement.path == 'gpu' else 'free RAM'} exists, or drop the "
                        f"model to AgentDecision-0.8B (~{assess(hardware, params_b=0.8, quant='q4').need_gb:.1f} GB)"),
                measurements=self.measurement(),
            )
        if missing:
            raise ModelUnavailable(
                self.model_id,
                f"hardware is sufficient but the runtime is not installed (missing: {', '.join(missing)})",
                remedy="pip install torch transformers safetensors; no GPU is required for the CPU path",
                measurements=self.measurement(),
            )
        return {"model_id": self.model_id, "ready": True, **self.measurement()}

    def score(self, state: dict, question: str, options: list[str]) -> dict:
        self.preflight()  # raises with measurements; never hangs, never guesses
        raise ModelError(
            self.model_id,
            "serving is not implemented in this rig: weights are not downloaded and the request "
            "path for the local HF server has not been exercised on this machine",
        )
