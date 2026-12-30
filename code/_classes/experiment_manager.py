#!/usr/bin/env python3
"""
Experiment Manager for FCCee Collective Effects Simulation.

Handles experiment lifecycle:
- Experiment ID generation and folder creation
- Configuration persistence (config.json)
- Metadata tracking (metadata.json)
- Checkpoint management (checkpoint.npz)
- Resume from checkpoint capability

Storage split:
- PBS: Lightweight files (config, metadata, checkpoint) - limited storage
- SPS: Heavy data (HDF5 statistics, figures) - large storage
"""

import os
import sys
import json
import time
import signal
import datetime
import hashlib
import subprocess
import numpy as np
from typing import Dict, Any, Optional, Tuple
from pathlib import Path


def code_version() -> Dict[str, str]:
    """Branch, `git describe` (vN.M-k-gHASH[-dirty]) and commit of the running code; "unknown" outside git."""
    here = os.path.dirname(os.path.abspath(__file__))

    def git(*args):
        try:
            return subprocess.run(["git", "-C", here, *args], capture_output=True,
                                  text=True, timeout=10, check=True).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return "unknown"

    return {
        "code_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "code_version": git("describe", "--tags", "--always", "--dirty"),
        "code_commit": git("rev-parse", "HEAD"),
    }


ENV_PACKAGES = ("xtrack", "xpart", "xfields", "xobjects", "xdeps", "xwakes", "numpy", "scipy", "mpi4py", "h5py")


def env_version() -> Dict[str, str]:
    """Environment of the running code: lock hash and image (container sites, set by _job_env.sh),
    Python prefix, and the versions of the packages the physics depends on."""
    from importlib.metadata import version, PackageNotFoundError

    def v(p):
        try:
            return version(p)
        except PackageNotFoundError:
            return "absent"

    return {
        "env_hash": os.environ.get("XSH_ENV_HASH", "none"),
        "env_image": os.environ.get("XSH_IMAGE", "none"),
        "env_prefix": sys.prefix,
        **{f"env_{p}": v(p) for p in ENV_PACKAGES},
    }


def host_record() -> Dict[str, Any]:
    """Node of this job (rank 0): name, CPU model, logical CPUs, threads per core and memory. The energy estimate
    needs the CPU model and the threads per core (power per allocated CPU); the scheduler records allocations,
    not the hardware."""
    info = {}
    try:
        with open("/proc/cpuinfo") as f:
            for l in f:
                k, _, v = l.partition(":")
                info.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    model = info.get("model name", "unknown")
    try:
        tpc = int(info["siblings"]) // int(info["cpu cores"])
    except (KeyError, ValueError, ZeroDivisionError):
        tpc = None
    try:
        mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError):
        mem = None
    return {"host_node": os.uname().nodename, "host_cpu_model": model,
            "host_cpus": os.cpu_count(), "host_threads_per_core": tpc, "host_mem_gib": round(mem, 1) if mem else None}


def site_roots() -> Tuple[str, str]:
    """Run-state and results roots of the current site: XSH_RUN_STATE and XSH_RESULTS from sites/<site>.env."""
    missing = [v for v in ("XSH_RUN_STATE", "XSH_RESULTS") if not os.environ.get(v)]
    if missing:
        raise RuntimeError(f"{', '.join(missing)} not set: submit with tools/xsh-submit, "
                           "or export them from sites/<site>.env")
    return os.environ["XSH_RUN_STATE"], os.environ["XSH_RESULTS"]


def job_id() -> str:
    """Scheduler job id (Slurm, or HTCondor cluster.proc), exported by _job_env.sh; "local" outside a job."""
    return os.environ.get("XSH_JOB_ID") or os.environ.get("SLURM_JOB_ID", "local")


def upstream_source(path: str) -> Optional[Dict[str, str]]:
    """Upstream entry of an input file in _inputs/provenance.json, None when it has none."""
    prov_file = Path("_inputs/provenance.json")
    prov = json.loads(prov_file.read_text()) if prov_file.exists() else {}
    return next((e for e in prov.values()
                 if path in (e.get("local_path"), *e.get("extracted_files", []))), None)


def input_record(files: Dict[str, str]) -> Dict[str, Dict[str, str]]:
    """Path, sha256 and upstream source of each input file, by role.

    The input files are tracked in git, so code_commit pins them; sha256 catches local edits.
    Upstream comes from _inputs/provenance.json ("local" when the file has no entry there).
    """
    def upstream(path):
        e = upstream_source(path)
        return f'{e["repo"]}@{e["branch"]}:{e["commit"]}' if e else "local"

    def sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        return h.hexdigest()

    return {role: {"path": p, "sha256": sha256(p), "upstream": upstream(p)} for role, p in files.items()}


class ExperimentManager:
    """Manages experiment lifecycle with PBS/SPS storage split."""

    # Checkpoint interval in seconds (default: 2 hours)
    DEFAULT_CHECKPOINT_INTERVAL = 7200

    # The run stops at the first chunk end with less than the margin
    # left before the job limit. Margin: MARGIN_FACTOR times the longest
    # chunk plus the longest write and checkpoint measured in this job,
    # so that one more chunk and its write end before the limit.
    # Floor: the lead of the scheduler warning (signal=B:USR1@300 in the
    # submit scripts).
    DEFAULT_TIMEOUT_MARGIN = 300
    MARGIN_FACTOR = 2

    def __init__(
        self,
        exp_id: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        comp: str = "local",
        checkpoint_interval: int = DEFAULT_CHECKPOINT_INTERVAL,
        rank: int = 0,
        size: int = 1,
        timeout_margin: int = DEFAULT_TIMEOUT_MARGIN
    ):
        """
        Initialize experiment manager.

        Args:
            exp_id: Existing experiment ID for resume, or None to create new
            config: Simulation configuration dict (required for new experiments)
            comp: Site name (sites/<comp>.env), recorded in the config
            checkpoint_interval: Seconds between checkpoints (default 2h)
            rank: MPI rank (only rank 0 handles I/O)
            size: MPI world size
            timeout_margin: Floor [s] of the margin before the job limit
                (see DEFAULT_TIMEOUT_MARGIN)
        """
        self.rank = rank
        self.size = size
        self.comp = comp
        self.PBS_BASE, self.SPS_BASE = site_roots()
        self.checkpoint_interval = checkpoint_interval
        self._last_checkpoint_time = time.time()
        self._timeout_received = False

        # Time limit of the job from tools/xsh-submit, its start from _job_env.sh;
        # no limit outside a job
        limit = os.environ.get("XSH_TIME_S")
        job_wall_time = int(limit) if limit else None
        self._job_start_time = float(os.environ.get("XSH_JOB_START") or time.time())
        self._job_wall_time = job_wall_time

        self._margin_floor = timeout_margin
        self._longest_chunk = 0.0
        self._longest_write = 0.0

        # Setup signal handler for SLURM timeout warning (backup method)
        if self.rank == 0:
            signal.signal(signal.SIGUSR1, self._handle_timeout_signal)

        if exp_id is not None:
            # Resume mode: load existing experiment
            self.exp_id = exp_id
            self._setup_paths()
            self.config = self._load_config()
            self.metadata = self._load_metadata()
            self.is_resumed = True
            if self.rank == 0:
                print(f"Resuming experiment: {self.exp_id}")
                print(f"  Completed turns: {self.metadata.get('completed_turns', 0)}")
        else:
            # New experiment mode
            if config is None:
                raise ValueError("config is required for new experiments")
            self.config = config
            # One id for all ranks: each rank's clock can cross a second during start-up.
            self.exp_id = self._generate_exp_id() if rank == 0 else None
            if size > 1:
                from mpi4py import MPI
                self.exp_id = MPI.COMM_WORLD.bcast(self.exp_id, root=0)
            self._setup_paths()
            self.metadata = self._init_metadata()
            self.is_resumed = False

            # Create directories (rank 0 only)
            if self.rank == 0:
                self._create_directories()
                self._save_config()
                self._save_metadata()
                print(f"Created new experiment: {self.exp_id}")

    def _handle_timeout_signal(self, signum, frame):
        """Handle SLURM timeout warning signal."""
        print(f"\n{'='*60}")
        print("TIMEOUT WARNING: Received SIGUSR1 from SLURM")
        print("Preparing for graceful shutdown...")
        print(f"{'='*60}\n")
        self._timeout_received = True

    def record_chunk(self, seconds: float):
        """Time of one chunk (tracking and statistics), for the margin."""
        self._longest_chunk = max(self._longest_chunk, seconds)

    def record_write(self, seconds: float):
        """Time of one write and checkpoint, for the margin."""
        self._longest_write = max(self._longest_write, seconds)

    @property
    def _timeout_margin(self) -> float:
        """Margin [s] before the job limit, at most half the limit so
        that a short job can run."""
        margin = max(self._margin_floor, self.MARGIN_FACTOR
                     * (self._longest_chunk + self._longest_write))
        if self._job_wall_time is not None:
            margin = min(margin, 0.5 * self._job_wall_time)
        return margin

    def _check_wall_time_timeout(self) -> bool:
        """Check if we're approaching job wall time limit."""
        if self._job_wall_time is None:
            return False

        elapsed = time.time() - self._job_start_time
        remaining = self._job_wall_time - elapsed

        if remaining <= self._timeout_margin:
            if not self._timeout_received:
                print(f"\n{'='*60}")
                print(f"TIMEOUT WARNING: Wall time limit approaching")
                print(f"  Elapsed: {elapsed/3600:.2f}h / {self._job_wall_time/3600:.2f}h")
                print(f"  Remaining: {remaining/60:.1f} minutes, margin "
                      f"{self._timeout_margin/60:.1f} (longest chunk "
                      f"{self._longest_chunk:.0f} s, write "
                      f"{self._longest_write:.0f} s)")
                print("Preparing for graceful shutdown...")
                print(f"{'='*60}\n")
                self._timeout_received = True
            return True
        return False

    def timeout_received(self) -> bool:
        """Check if timeout signal was received or wall time limit approaching."""
        # Check wall-clock time (more reliable with MPI)
        self._check_wall_time_timeout()
        return self._timeout_received

    def get_remaining_time(self) -> Optional[float]:
        """Get remaining wall time in seconds, or None if not tracking."""
        if self._job_wall_time is None:
            return None
        elapsed = time.time() - self._job_start_time
        return max(0, self._job_wall_time - elapsed)

    def _generate_exp_id(self) -> str:
        """Generate unique experiment ID from config.
        v22 format: {scen}_w{wake}_i{ibs}_d{damper}_sc{sc}_c{chroma}_{jitter_tag}[_r1][_f{MHz}]_{np_tag}_{origin}_{mode}_{ts}[_{seed6}]_{job}
        seed6: last 6 hex digits of the run seed. job: scheduler job id, so that jobs started in the same second get
        distinct ids also with the same seed (the id does not hold every setting: particles, cycle file).
        """
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        scenario   = self.config.get('scenario', 'run')[:4]   # tmci/inpl/ramp/sc
        wake       = int(self.config.get('wake', 0))
        ibs        = int(self.config.get('ibs', 0))
        damper     = int(self.config.get('transverse_damper', 0))
        sc         = int(self.config.get('space_charge', 0))
        chroma     = int(self.config.get('chromaticity', 1))  # 1=natural, 0=zero
        ramp       = int(self.config.get('ramp', 0))
        jl         = int(self.config.get('jitter_l', 0))
        jt         = int(self.config.get('jitter_t', 0))
        jd         = int(self.config.get('jitter_d', 0))
        origin     = self.config.get('origin', 'unk')
        mode       = self.config.get('mode', 'z')
        np_override = self.config.get('Np_override', None)
        if np_override is None:
            np_tag = "nD"
        else:
            n10 = np_override / 1e10   # integer multiples keep the v21 form (n5); others: n0p25, n1p5
            np_tag = f"n{int(round(n10))}" if abs(n10 - round(n10)) < 1e-9 else "n" + f"{n10:g}".replace(".", "p")

        # jitter tag: 'j00' = none, 'j10' = long only, 'j01' = trans only, 'j11' = both; 'd' = energy error
        jitter_tag = f"j{jl}{jt}" + ("d" if jd else "")
        ramp_tag   = f"_r{ramp}" if ramp else ""
        rf_freq    = self.config.get('rf_freq_override', None)
        rf_tag     = f"_f{int(round(rf_freq / 1e6))}" if rf_freq is not None else ""

        seed = self.config.get('seed')
        seed_tag = f"_{seed & 0xffffff:06x}" if seed is not None else ""
        return (f"{scenario}_w{wake}_i{ibs}_d{damper}_sc{sc}_c{chroma}"
                f"_{jitter_tag}{ramp_tag}{rf_tag}_{np_tag}_{origin}_{mode}_{timestamp}{seed_tag}_{job_id().replace('.', 'p')}")

    def _setup_paths(self):
        """Setup all experiment paths."""
        # PBS paths (lightweight)
        self.pbs_dir = os.path.join(self.PBS_BASE, self.exp_id)
        self.config_file = os.path.join(self.pbs_dir, "config.json")
        self.metadata_file = os.path.join(self.pbs_dir, "metadata.json")
        self.checkpoint_file = os.path.join(self.pbs_dir, "checkpoint.npz")
        self.checkpoint_prev_file = os.path.join(self.pbs_dir, "checkpoint.prev.npz")
        self.logs_dir = os.path.join(self.pbs_dir, "logs")

        # Heavy data under the site's results root
        self.sps_dir = os.path.join(self.SPS_BASE, self.exp_id)

        self.data_dir = os.path.join(self.sps_dir, "data")
        self.fig_dir = os.path.join(self.sps_dir, "figures")
        self.output_file = os.path.join(self.data_dir, "output_combined.h5")

    def _create_directories(self):
        """Create all required directories."""
        os.makedirs(self.pbs_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        os.makedirs(self.sps_dir, exist_ok=True)
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.fig_dir, exist_ok=True)

        print(f"  PBS dir: {self.pbs_dir}")
        print(f"  SPS dir: {self.sps_dir}")

    def _init_metadata(self) -> Dict[str, Any]:
        """Initialize metadata for new experiment."""
        return {
            "exp_id": self.exp_id,
            "created_at": datetime.datetime.now().isoformat(),
            "updated_at": datetime.datetime.now().isoformat(),
            "status": "initialized",
            "slurm_job_id": job_id(),
            "slurm_job_name": os.environ.get("XSH_JOB_NAME") or os.environ.get("SLURM_JOB_NAME", "local"),
            "hostname": os.environ.get("SLURM_NODELIST", os.uname().nodename),
            "mpi_size": self.size,
            "total_turns": self.config.get("n_turns", 0),
            "completed_turns": 0,
            "output_paths": {
                "pbs_dir": self.pbs_dir,
                "sps_dir": self.sps_dir,
                "data_file": self.output_file,
            },
            "checkpoints": [],
            "job_history": [{
                "job_id": job_id(),
                "started_at": datetime.datetime.now().isoformat(),
                "action": "created"
            }],
            "errors": []
        }

    def _save_config(self):
        """Save configuration to JSON file."""
        # Convert any non-serializable types
        config_serializable = {}
        for k, v in self.config.items():
            if isinstance(v, (bool, int, float, str, list, dict, type(None))):
                config_serializable[k] = v
            else:
                config_serializable[k] = str(v)

        # Atomic for the same reason as _save_metadata: never leave a 0-byte
        # config.json behind on ENOSPC/SIGKILL.
        tmp = self.config_file + ".tmp"
        with open(tmp, 'w') as f:
            json.dump(config_serializable, f, indent=2, default=str)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.config_file)

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        if not os.path.exists(self.config_file):
            raise FileNotFoundError(f"Config file not found: {self.config_file}")
        with open(self.config_file, 'r') as f:
            return json.load(f)

    def _save_metadata(self):
        """Save metadata to JSON file.

        Atomic write (tmp + os.replace): a plain open('w') truncates first, so a
        SIGKILL or ENOSPC mid-write leaves a 0-byte metadata.json that breaks
        every later resume (2026-06-29 disk-full event poisoned 20 experiments).
        """
        self.metadata["updated_at"] = datetime.datetime.now().isoformat()
        self._save_metadata_dict(self.metadata)

    def _load_metadata(self) -> Dict[str, Any]:
        """Load metadata from JSON file.

        An empty/corrupt metadata.json (legacy non-atomic write hit by ENOSPC or
        SIGKILL) is recoverable: everything essential lives in config.json and
        checkpoint.npz, so rebuild a minimal metadata dict instead of crashing
        the whole MPI job at resume.
        """
        # NOTE: a missing file is handled like a corrupt one. config.json was
        # already loaded successfully (a bad exp_id fails there first), and in
        # MPI resume every rank runs this concurrently — rank 0 renaming the
        # corrupt file must not turn into FileNotFoundError on the other ranks.
        try:
            with open(self.metadata_file, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError) as e:
            if self.rank == 0:
                print(f"⚠️  metadata.json is corrupt or missing ({e}); rebuilding "
                      f"a minimal one from config.json "
                      f"(backup: metadata.json.corrupt-bak)")
                try:
                    os.replace(self.metadata_file, self.metadata_file + ".corrupt-bak")
                except OSError:
                    pass
            metadata = self._init_metadata()
            metadata["status"] = "interrupted"
            metadata["job_history"].append({
                "job_id": job_id(),
                "started_at": datetime.datetime.now().isoformat(),
                "action": "metadata rebuilt after corruption"
            })
            if self.rank == 0:
                self._save_metadata_dict(metadata)
            return metadata

    def _save_metadata_dict(self, metadata: Dict[str, Any]):
        """Atomically write an explicit metadata dict (used during rebuild)."""
        tmp = self.metadata_file + ".tmp"
        with open(tmp, 'w') as f:
            json.dump(metadata, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.metadata_file)

    def update_status(self, status: str, completed_turns: Optional[int] = None):
        """Update experiment status."""
        if self.rank != 0:
            return

        self.metadata["status"] = status
        if completed_turns is not None:
            self.metadata["completed_turns"] = completed_turns
        self._save_metadata()

    def should_checkpoint(self) -> bool:
        """Check if it's time to save a checkpoint based on elapsed time."""
        if self._timeout_received:
            return True
        elapsed = time.time() - self._last_checkpoint_time
        return elapsed >= self.checkpoint_interval

    def save_checkpoint(self, particles_dict: Dict[str, np.ndarray], current_turn: int,
                        rng_states: Optional[list], mpi_size: int):
        """Write the checkpoint at current_turn (rank 0).

        particles_dict: particles of all ranks (particles.to_dict()); rng_states: IBS
        random generator state of each rank, None without IBS. Written to a temporary
        file then renamed; the previous checkpoint is kept as checkpoint.prev.npz.
        """
        if self.rank != 0:
            return
        timestamp = datetime.datetime.now().isoformat()
        data = {
            "current_turn": np.array(current_turn),
            "mpi_size": np.array(mpi_size),
            "rng_states": np.array(json.dumps(rng_states)),
            **{f"particles_{k}": np.asarray(v) for k, v in particles_dict.items()},
        }
        tmp = self.checkpoint_file + ".tmp"
        with open(tmp, "wb") as f:
            np.savez_compressed(f, **data)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(self.checkpoint_file):
            os.replace(self.checkpoint_file, self.checkpoint_prev_file)
        os.replace(tmp, self.checkpoint_file)

        self._last_checkpoint_time = time.time()
        self.metadata["completed_turns"] = current_turn
        self.metadata["checkpoints"].append({
            "turn": current_turn,
            "timestamp": timestamp,
            "reason": "timeout" if self._timeout_received else "interval"
        })
        self._save_metadata()
        print(f"Checkpoint saved: turn {current_turn}, "
              f"{os.path.getsize(self.checkpoint_file) / 1e6:.1f} MB")

    def load_checkpoint(self) -> Optional[Dict[str, Any]]:
        """The latest readable checkpoint: checkpoint.npz, else checkpoint.prev.npz.

        Returns a dict with current_turn, mpi_size, rng_states and particles_dict, or
        None when the run has no checkpoint. Raises when checkpoint files exist and none
        can be read: a resume never restarts a run from turn 0 silently.
        """
        errors = []
        for path in (self.checkpoint_file, self.checkpoint_prev_file):
            if not os.path.exists(path):
                continue
            try:
                # np.load is lazy: corrupt members raise when read, inside this try
                with np.load(path) as data:
                    result = {
                        "current_turn": int(data["current_turn"]),
                        "mpi_size": int(data["mpi_size"]),
                        "rng_states": json.loads(str(data["rng_states"])),
                        "particles_dict": {k[10:]: data[k] for k in data.files
                                           if k.startswith("particles_")},
                    }
            except Exception as e:
                errors.append(f"{os.path.basename(path)}: {e}")
                if self.rank == 0:
                    print(f"Checkpoint {path} unreadable: {e}")
                continue
            if self.rank == 0:
                print(f"Checkpoint {os.path.basename(path)}: resuming from turn {result['current_turn']}")
            return result
        if errors:
            raise RuntimeError(f"no readable checkpoint ({'; '.join(errors)})")
        return None

    def resume_refusal(self, mpi_size: int, input_files: Dict[str, str]) -> list:
        """Reasons this job cannot resume the run ([] when it can).

        Refused when the run is completed, or when the MPI rank count, the code commit,
        the environment or an input file differs from the job that started the run: a
        run is tracked with one code, environment, input set and rank split.
        """
        if self.metadata.get("status") == "completed":
            return ["the run is completed"]
        start = next((j for j in self.metadata.get("job_history", []) if "code_commit" in j), None)
        if start is None:
            return ["the run has no record of its code (created before v22.1)"]
        now = {**code_version(), **env_version()}
        reasons = []
        if self.metadata.get("mpi_size") != mpi_size:
            reasons.append(f"MPI ranks: run {self.metadata.get('mpi_size')}, job {mpi_size}")
        for key in ("code_commit", "env_hash"):
            if start.get(key) != now[key]:
                reasons.append(f"{key}: run {start.get(key)}, job {now[key]}")
        for k, v in (("run", start.get("code_version", "")), ("job", now["code_version"])):
            if v.endswith("-dirty"):
                reasons.append(f"{k} code has uncommitted changes ({v})")
        recorded = {role: r["sha256"] for role, r in start.get("input_files", {}).items()}
        current = {role: r["sha256"] for role, r in input_record(input_files).items()}
        for role in sorted(set(recorded) | set(current)):
            if recorded.get(role) != current.get(role):
                reasons.append(f"input {role}: run sha256 {recorded.get(role)}, job {current.get(role)}")
        return reasons

    def has_checkpoint(self) -> bool:
        """Check if a checkpoint exists."""
        return os.path.exists(self.checkpoint_file) or os.path.exists(self.checkpoint_prev_file)

    def _write_status_file(self, status: str):
        """
        Write status file in data directory for easy filtering.
        Uses filename-based status: .running, .completed, .failed, .interrupted
        """
        if self.rank != 0:
            return

        # Remove old status files
        for old_status in ['running', 'completed', 'failed', 'interrupted']:
            old_file = os.path.join(self.data_dir, f'.{old_status}')
            if os.path.exists(old_file):
                try:
                    os.remove(old_file)
                except:
                    pass

        # Create new status file (empty file, status is in filename)
        status_file = os.path.join(self.data_dir, f'.{status}')
        try:
            with open(status_file, 'w'):
                pass  # Empty file
        except Exception as e:
            print(f"Warning: Could not write status file: {e}")

    def _get_slurm_info(self) -> dict:
        """Get SLURM job information for compute metadata."""
        return {
            "job_id": job_id(),
            "job_name": os.environ.get("XSH_JOB_NAME") or os.environ.get("SLURM_JOB_NAME", "unknown"),
            "partition": os.environ.get("SLURM_JOB_PARTITION", "unknown"),
            "nodes": os.environ.get("SLURM_JOB_NUM_NODES", "1"),
            "ntasks": os.environ.get("SLURM_NTASKS", "1"),
            "cpus_per_task": os.environ.get("SLURM_CPUS_PER_TASK", "1"),
            "mem_per_node": os.environ.get("SLURM_MEM_PER_NODE", "unknown"),
            "nodelist": os.environ.get("SLURM_JOB_NODELIST", "local"),
        }

    def mark_running(self):
        """Mark experiment as running."""
        if self.rank != 0:
            return
        self.metadata["status"] = "running"
        self.metadata["job_history"].append({
            "job_id": job_id(),
            "started_at": datetime.datetime.now().isoformat(),
            "action": "resumed" if self.is_resumed else "started",
            # per job: a resume may run different code, or on different hardware, than the start
            **code_version(),
            **env_version(),
            **host_record(),
        })
        self._save_metadata()
        self._write_status_file("running")

    def record_inputs(self, files: Dict[str, str]):
        """Add the input files of this job (see input_record) to its job_history entry."""
        if self.rank != 0:
            return
        self.metadata["job_history"][-1]["input_files"] = input_record(files)
        self._save_metadata()

    def mark_completed(self, final_turn: int):
        """Mark experiment as completed with compute metadata."""
        if self.rank != 0:
            return

        self.metadata["status"] = "completed"
        self.metadata["completed_turns"] = final_turn
        self.metadata["completed_at"] = datetime.datetime.now().isoformat()

        # Add compute metadata
        self.metadata["compute"] = self._get_slurm_info()
        if "created_at" in self.metadata:
            try:
                start = datetime.datetime.fromisoformat(self.metadata["created_at"])
                end = datetime.datetime.now()
                self.metadata["compute"]["total_runtime_seconds"] = (end - start).total_seconds()
            except:
                pass

        self._save_metadata()
        self._write_status_file("completed")

        print(f"\n{'='*60}")
        print("EXPERIMENT COMPLETED")
        print(f"  Experiment ID: {self.exp_id}")
        print(f"  Total turns: {final_turn}")
        print(f"  Output: {self.output_file}")
        print(f"{'='*60}\n")

    def mark_interrupted(self, current_turn: int):
        """Mark experiment as interrupted (for auto-resume) with compute metadata."""
        if self.rank != 0:
            return

        self.metadata["status"] = "interrupted"
        self.metadata["completed_turns"] = current_turn
        self.metadata["interrupted_at"] = datetime.datetime.now().isoformat()

        # Add compute metadata
        self.metadata["compute"] = self._get_slurm_info()
        if "created_at" in self.metadata:
            try:
                start = datetime.datetime.fromisoformat(self.metadata["created_at"])
                end = datetime.datetime.now()
                self.metadata["compute"]["runtime_this_job_seconds"] = (end - start).total_seconds()
            except:
                pass

        self._save_metadata()
        self._write_status_file("interrupted")

        print(f"\n{'='*60}")
        print("EXPERIMENT INTERRUPTED")
        print(f"  Experiment ID: {self.exp_id}")
        print(f"  Completed turns: {current_turn}")
        print(f"  Resume with: --resume {self.exp_id}")
        print(f"{'='*60}\n")

    def mark_failed(self, error: str):
        """Mark experiment as failed with error message and compute metadata."""
        if self.rank != 0:
            return

        self.metadata["status"] = "failed"
        self.metadata["errors"].append({
            "timestamp": datetime.datetime.now().isoformat(),
            "error": str(error)
        })

        # Add compute metadata
        self.metadata["compute"] = self._get_slurm_info()

        self._save_metadata()
        self._write_status_file("failed")

    def get_paths(self) -> Dict[str, str]:
        """
        Get all experiment paths for use by simulation code.

        Returns dict compatible with existing code structure.
        """
        return {
            "exp_id": self.exp_id,
            "pbs_dir": self.pbs_dir,
            "sps_dir": self.sps_dir,
            "res_directory": self.sps_dir,  # Compatibility with existing code
            "data_directory": self.data_dir,
            "fig_directory": self.fig_dir,
            "output_statistics_file": self.output_file,
            "checkpoint_file": self.checkpoint_file,
            "config_file": self.config_file,
            "metadata_file": self.metadata_file,
        }

    def print_summary(self):
        """Print experiment summary (for job completion email)."""
        if self.rank != 0:
            return

        print("\n" + "="*60)
        print("EXPERIMENT SUMMARY")
        print("="*60)
        print(json.dumps({
            "exp_id": self.exp_id,
            "status": self.metadata.get("status"),
            "total_turns": self.metadata.get("total_turns"),
            "completed_turns": self.metadata.get("completed_turns"),
            "checkpoints": len(self.metadata.get("checkpoints", [])),
            "output_file": self.output_file,
            "config_file": self.config_file,
        }, indent=2))
        print("="*60 + "\n")

    def __repr__(self):
        return f"ExperimentManager(exp_id='{self.exp_id}', status='{self.metadata.get('status', 'unknown')}')"


def list_experiments(status: Optional[str] = None, limit: int = 20) -> list:
    """
    List all experiments, optionally filtered by status.

    Args:
        status: Filter by status (running, completed, failed, interrupted)
        limit: Maximum number of experiments to return

    Returns:
        List of experiment info dicts
    """
    experiments = []
    pbs_base = site_roots()[0]

    if not os.path.exists(pbs_base):
        return experiments

    for exp_id in os.listdir(pbs_base):
        metadata_file = os.path.join(pbs_base, exp_id, "metadata.json")
        if os.path.exists(metadata_file):
            try:
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
                if status is None or metadata.get("status") == status:
                    experiments.append({
                        "exp_id": exp_id,
                        "status": metadata.get("status"),
                        "created_at": metadata.get("created_at"),
                        "completed_turns": metadata.get("completed_turns", 0),
                        "total_turns": metadata.get("total_turns", 0),
                        "progress": f"{metadata.get('completed_turns', 0)}/{metadata.get('total_turns', 0)}"
                    })
            except (json.JSONDecodeError, IOError):
                pass

    # Sort by creation date, newest first
    experiments.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return experiments[:limit]
