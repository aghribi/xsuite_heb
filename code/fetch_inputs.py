#!/usr/bin/env python3
"""
fetch_inputs.py — Download and version-lock upstream input files.

Reads _inputs/upstream.yaml, fetches files from upstream sources, runs
format validation, and writes _inputs/provenance.json with full traceability
(repo, branch, commit hash, SHA-256, fetch timestamp).

Strategy:
  - GitLab sources  → git archive --remote (uses git protocol, bypasses SSO)
  - GitHub sources  → HTTPS raw download (public repos, no auth needed)

If git archive fails (network/auth), files can be placed manually in _inputs/
and registered with --register-local.

Usage:
    python fetch_inputs.py                    # fetch all sources
    python fetch_inputs.py --source wake      # one source only
    python fetch_inputs.py --dry-run          # show plan, no download
    python fetch_inputs.py --register-local   # validate + record locally-placed files
    python fetch_inputs.py --check            # compare provenance vs upstream HEAD

GitLab auth (PAT must have read_repository scope):
    echo 'glpat-...' > code/.gitlab_token     # or export CERN_GITLAB_TOKEN=...
"""

import io
import os
import sys
import json
import shutil
import tarfile
import hashlib
import datetime
import argparse
import tempfile
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML not found: pip install pyyaml")


# ── token ────────────────────────────────────────────────────────────────────

_SCRIPT_DIR = Path(__file__).parent
_TOKEN_FILES = [
    _SCRIPT_DIR / '.gitlab_token',
    Path.home() / '.cern_gitlab_token',
]

def resolve_token(auth_env: str) -> str:
    if not auth_env:
        return ''
    token = os.environ.get(auth_env, '').strip()
    if token:
        return token
    for tf in _TOKEN_FILES:
        if tf.exists():
            token = tf.read_text().strip()
            if token:
                print(f"  (token from {tf})")
                return token
    return ''


# ── helpers ───────────────────────────────────────────────────────────────────

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def parse_repo_url(url: str):
    """Return (host, owner_or_None, project_path, repo_type='gitlab'|'github')."""
    url = url.rstrip('/').removesuffix('.git')
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc
    path = parsed.path.lstrip('/')
    if host == 'github.com':
        owner, repo = path.split('/', 1)
        return host, owner, repo, 'github'
    return host, None, path, 'gitlab'


def _auth_url(repo_url: str, token: str) -> str:
    """Embed oauth2 token into https URL for git operations."""
    return repo_url.replace('https://', f'https://oauth2:{token}@') if token else repo_url


# ── GitLab via git archive ────────────────────────────────────────────────────

def gitlab_commit(repo_url: str, branch: str, token: str) -> str:
    """Get HEAD commit hash via git ls-remote."""
    url = _auth_url(repo_url, token)
    env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
    r = subprocess.run(
        ['git', 'ls-remote', url, f'refs/heads/{branch}'],
        capture_output=True, text=True, timeout=30, env=env
    )
    if r.returncode == 0 and r.stdout:
        return r.stdout.split()[0]
    raise RuntimeError(
        f"git ls-remote failed: {r.stderr.strip()}\n"
        f"  Ensure PAT has 'read_repository' scope and port 443 is reachable.\n"
        f"  Fallback: place files manually in _inputs/ then run --register-local"
    )


def gitlab_git_fetch(repo_url: str, branch: str, token: str,
                     remote_paths: list, dry_run: bool = False) -> bytes:
    """
    Fetch specific files from a GitLab repo as a tar stream via git archive.
    Returns raw tar bytes.
    """
    url = _auth_url(repo_url, token)
    if dry_run:
        print(f"  [dry-run] git archive --remote {repo_url} {branch}")
        for p in remote_paths:
            print(f"    {p}")
        return b''
    env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}
    r = subprocess.run(
        ['git', 'archive', f'--remote={url}', branch] + remote_paths,
        capture_output=True, timeout=300, env=env
    )
    if r.returncode != 0:
        raise RuntimeError(f"git archive failed: {r.stderr.decode().strip()}")
    return r.stdout


def process_gitlab_source(source: dict, source_name: str, script_dir: Path,
                           validation_rules: dict, provenance: dict,
                           dry_run: bool = False, register_local: bool = False,
                           inspect: bool = False):
    """Fetch all files for one GitLab source via git archive, extract 7z, validate."""
    repo_url = source['repo']
    branch = source['branch']
    token = resolve_token(source.get('auth_env', ''))
    file_entries = [e for e in source.get('files', [])
                    if e.get('remote', 'TBD').upper() != 'TBD']

    commit = 'register-local'

    if not register_local:
        # ── git ls-remote for commit hash ──────────────────────────────────
        if not dry_run:
            print(f"  Running git ls-remote...")
            try:
                commit = gitlab_commit(repo_url, branch, token)
                print(f"  Commit: {commit[:16]}...")
            except RuntimeError as e:
                print(f"  ✗ {e}")
                return

        # ── git archive ────────────────────────────────────────────────────
        remote_paths = [e['remote'] for e in file_entries]
        print(f"  Fetching {len(remote_paths)} file(s) via git archive...")
        try:
            tar_bytes = gitlab_git_fetch(repo_url, branch, token, remote_paths, dry_run)
        except RuntimeError as e:
            print(f"  ✗ {e}")
            return

        if dry_run:
            return

        # ── unpack tar into _inputs/ ───────────────────────────────────────
        with tempfile.TemporaryDirectory() as tmpdir:
            with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tar:
                tar.extractall(path=tmpdir)

            for entry in file_entries:
                remote = entry['remote']
                local_rel = entry['local']
                local_path = script_dir / local_rel
                tmp_file = Path(tmpdir) / remote

                if not tmp_file.exists():
                    print(f"\n  ⚠ {remote} missing from git archive")
                    continue

                local_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tmp_file, local_path)
                print(f"\n  File: {local_path.name} ({local_path.stat().st_size/1e3:.1f} kB)")

    # ── extract 7z archives + validate + record provenance ─────────────────
    for entry in file_entries:
        local_rel = entry['local']
        local_path = script_dir / local_rel
        extracted_files = []

        if not local_path.exists():
            # Maybe it was already extracted (json present, 7z gone)
            if entry.get('extract'):
                extract_to = script_dir / entry.get('extract_to', '_inputs/')
                already = [extract_to / n for n in entry.get('rename_extracted', {}).values()]
                if already and all(f.exists() for f in already):
                    print(f"\n  File: {local_path.name} — 7z already extracted")
                    extracted_files = [str(f.relative_to(script_dir)) for f in already]
                else:
                    print(f"\n  ⚠ {local_rel} not found — skipping")
                    continue
            else:
                if register_local:
                    print(f"\n  ⚠ {local_rel} not found — place it in _inputs/ first")
                continue
        else:
            if entry.get('extract'):
                extract_to = script_dir / entry.get('extract_to', '_inputs/')
                renames = entry.get('rename_extracted', {})
                print(f"\n  File: {local_path.name} — extracting 7z...")
                try:
                    for name in extract_archive(str(local_path), str(extract_to)):
                        src = extract_to / name
                        dst = src.with_name(renames.get(name, name))
                        src.replace(dst)
                        extracted_files.append(str(dst.relative_to(script_dir)))
                    os.remove(str(local_path))
                    print(f"    (7z removed — keeping extracted files only)")
                except RuntimeError as e:
                    print(f"    ✗ Extraction failed: {e}")
                    continue
            elif register_local:
                print(f"\n  File: {local_path.name} ({local_path.stat().st_size/1e3:.1f} kB)")

        # Inspect
        if inspect and local_path.suffix in ('.csv', '.txt', '.dat') and local_path.exists():
            _inspect_head(str(local_path))

        # Validate — prefer extracted files, fall back to local_path
        validate_targets = ([str(script_dir / f) for f in extracted_files]
                            if extracted_files else
                            [str(local_path)] if local_path.exists() else [])
        for vpath in validate_targets:
            _validate(vpath, validation_rules.get(Path(vpath).name, []))

        # Provenance — if 7z was deleted, SHA is of the primary extracted file
        if local_path.exists():
            sha = sha256_file(str(local_path))
        elif extracted_files:
            primary = script_dir / extracted_files[0]
            sha = sha256_file(str(primary)) if primary.exists() else 'unknown'
        else:
            sha = 'unknown'
        key = f"{source_name}/{local_path.name}"
        provenance[key] = {
            "source_name": source_name,
            "repo": repo_url,
            "branch": branch,
            "commit": commit,
            "remote_path": entry.get('remote'),
            "local_path": local_rel,
            "sha256": sha,
            "extracted_files": extracted_files,
            "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }


# ── GitHub via HTTP ───────────────────────────────────────────────────────────

def github_commit(owner: str, repo: str, branch: str) -> str:
    url = f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}"
    headers = {"Accept": "application/vnd.github.v3+json"}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read()).get('sha', 'unknown')
    except Exception:
        return 'unknown'


def github_download(owner: str, repo: str, branch: str,
                    remote_path: str, local_path: str, dry_run: bool = False):
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{urllib.parse.quote(remote_path)}"
    if dry_run:
        print(f"    [dry-run] {url} → {local_path}")
        return
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.reason}")
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    with open(local_path, 'wb') as f:
        f.write(data)
    print(f"    Saved: {Path(local_path).name} ({len(data)/1e3:.1f} kB)")


# ── 7z extraction ─────────────────────────────────────────────────────────────

def extract_archive(archive_path: str, extract_to: str) -> list:
    """Extract 7z archive, return list of extracted filenames (relative to extract_to)."""
    os.makedirs(extract_to, exist_ok=True)
    try:
        import py7zr
        with py7zr.SevenZipFile(archive_path, mode='r') as z:
            names = z.getnames()
            z.extractall(path=extract_to)
        print(f"    Extracted (py7zr): {', '.join(names)}")
        return names
    except ImportError:
        pass
    # List contents first so we know what to return
    rl = subprocess.run(['7z', 'l', '-ba', archive_path],
                        capture_output=True, text=True, timeout=30)
    # Each line: "YYYY-MM-DD HH:MM:SS .....  size  compressed  filename"
    names = []
    for line in rl.stdout.splitlines():
        parts = line.strip().split()
        if len(parts) >= 5:
            names.append(parts[-1])
    # Extract
    rx = subprocess.run(['7z', 'x', archive_path, f'-o{extract_to}', '-y'],
                        capture_output=True, text=True, timeout=120)
    if rx.returncode != 0:
        raise RuntimeError(rx.stderr.strip() or 'unknown 7z error')
    print(f"    Extracted (7z): {', '.join(names) if names else 'ok'} → {extract_to}")
    return names


# ── validation ────────────────────────────────────────────────────────────────

def _validate(path: str, checks: list):
    if not checks:
        return
    print(f"    Validating {Path(path).name}...")
    for chk in checks:
        kind = chk.get('check')
        try:
            if kind == 'json_valid':
                json.load(open(path))
                print(f"      ✓ json_valid")
            elif kind == 'key_exists':
                data = json.load(open(path))
                for k in chk.get('keys', []):
                    print(f"      {'✓' if k in data else '⚠ MISSING'} key '{k}'")
            elif kind == 'column_count':
                exp = chk.get('expected')
                for line in open(path):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    n = len(line.split(',' if ',' in line else None))
                    print(f"      {'✓' if n == exp else '⚠'} column_count={n} (expected {exp})")
                    break
            elif kind == 'no_nan':
                found = any('nan' in l.lower() for l in open(path) if not l.startswith('#'))
                print(f"      {'⚠ NaN found' if found else '✓ no_nan'}")
            elif kind == 'z_monotonic':
                vals = []
                for line in open(path):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    try:
                        vals.append(float(line.split(',' if ',' in line else None)[0]))
                    except ValueError:
                        pass
                if vals:
                    mono = all(vals[i] <= vals[i+1] for i in range(len(vals)-1))
                    print(f"      {'✓' if mono else '⚠'} z_monotonic ({len(vals)} rows)")
                else:
                    print(f"      ⚠ z_monotonic: no numeric rows in first column")
        except Exception as e:
            print(f"      ✗ check '{kind}': {e}")


def _inspect_head(path: str, n: int = 12):
    print(f"\n    --- {Path(path).name} (first {n} lines) ---")
    with open(path, errors='replace') as f:
        for i, line in enumerate(f):
            if i >= n:
                break
            print(f"    {line}", end='')
    print(f"\n    ---")


# ── check mode ────────────────────────────────────────────────────────────────

def check_upstream(manifest: dict, provenance: dict):
    print("Checking upstream for updates...\n")
    for sname, source in manifest.get('sources', {}).items():
        repo_url = source['repo']
        branch = source['branch']
        token = resolve_token(source.get('auth_env', ''))
        _, owner, project_path, rtype = parse_repo_url(repo_url)
        print(f"  {sname} ({branch})")
        try:
            if rtype == 'gitlab':
                current = gitlab_commit(repo_url, branch, token)
            else:
                current = github_commit(owner, project_path, branch)
        except RuntimeError as e:
            print(f"    ⚠ {e}")
            continue
        for entry in source.get('files', []):
            key = f"{sname}/{Path(entry['local']).name}"
            cached = provenance.get(key, {}).get('commit', 'none')
            up2date = cached == current
            print(f"    {Path(entry['local']).name}: "
                  f"local={cached[:12]}  upstream={current[:12]}  "
                  f"{'✓' if up2date else '⚠ UPDATE AVAILABLE'}")
        print()


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="Fetch and version-lock upstream inputs.")
    ap.add_argument('--source', help="Process one source only (lattice|wake|parameters)")
    ap.add_argument('--dry-run', action='store_true', help="Show plan, no download")
    ap.add_argument('--check', action='store_true', help="Compare provenance vs upstream HEAD")
    ap.add_argument('--inspect', action='store_true', help="Print first lines of CSV files")
    ap.add_argument('--register-local', action='store_true',
                    help="Validate + record provenance for manually-placed files")
    ap.add_argument('--manifest', default='_inputs/upstream.yaml')
    args = ap.parse_args()

    script_dir = Path(__file__).parent
    manifest_path = script_dir / args.manifest
    if not manifest_path.exists():
        sys.exit(f"Manifest not found: {manifest_path}")

    with open(manifest_path) as f:
        manifest = yaml.safe_load(f)

    validation_rules = manifest.get('validation', {})
    provenance_file = script_dir / manifest.get('provenance_file', '_inputs/provenance.json')
    provenance = json.loads(provenance_file.read_text()) if provenance_file.exists() else {}

    if args.check:
        check_upstream(manifest, provenance)
        return

    for sname, source in manifest.get('sources', {}).items():
        if args.source and args.source != sname:
            continue

        repo_url = source['repo']
        branch = source['branch']
        _, owner, project_path, rtype = parse_repo_url(repo_url)

        print(f"\n{'='*60}")
        print(f"  {sname.upper()} — {source.get('description', '')}")
        print(f"  {repo_url}  [{branch}]")
        print(f"{'='*60}")

        if rtype == 'gitlab':
            process_gitlab_source(
                source, sname, script_dir, validation_rules, provenance,
                dry_run=args.dry_run,
                register_local=args.register_local,
                inspect=args.inspect,
            )

        else:  # GitHub — per-file HTTP
            commit = 'dry-run'
            if not args.dry_run and not args.register_local:
                print(f"  Resolving commit on '{branch}'...")
                commit = github_commit(owner, project_path, branch)
                print(f"  Commit: {commit[:16]}...")

            for entry in source.get('files', []):
                remote = entry.get('remote', '')
                local_rel = entry.get('local', '')
                local_path = str(script_dir / local_rel)
                print(f"\n  File: {Path(local_rel).name}")

                if not remote or remote.upper() == 'TBD':
                    print(f"    ⚠ remote path TBD — update upstream.yaml")
                    continue

                if args.register_local:
                    if not Path(local_path).exists():
                        print(f"    ⚠ not found — place it in _inputs/ first")
                        continue
                    print(f"    Using local file ({Path(local_path).stat().st_size/1e3:.1f} kB)")
                else:
                    try:
                        github_download(owner, project_path, branch, remote, local_path, args.dry_run)
                    except RuntimeError as e:
                        print(f"    ✗ {e}")
                        continue

                if args.dry_run:
                    continue

                if args.inspect and Path(local_path).suffix in ('.csv', '.txt', '.dat'):
                    _inspect_head(local_path)

                _validate(local_path, validation_rules.get(Path(local_rel).name, []))

                key = f"{sname}/{Path(local_rel).name}"
                provenance[key] = {
                    "source_name": sname,
                    "repo": repo_url,
                    "branch": branch,
                    "commit": commit,
                    "remote_path": remote,
                    "local_path": local_rel,
                    "sha256": sha256_file(local_path),
                    "extracted_files": [],
                    "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                }

    if not args.dry_run:
        provenance_file.write_text(json.dumps(provenance, indent=2))
        print(f"\nProvenance → {provenance_file}")

    print("\nDone.")


if __name__ == '__main__':
    main()
