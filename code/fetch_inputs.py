#!/usr/bin/env python3
"""
fetch_inputs.py — Download and version-lock upstream input files.

Reads _inputs/upstream.yaml, downloads each listed file from its upstream
source (CERN GitLab or GitHub), runs format validation, and writes
_inputs/provenance.json with full traceability (URL, branch, commit hash,
SHA-256, fetch timestamp).

Usage:
    python fetch_inputs.py                    # fetch all sources
    python fetch_inputs.py --source wake      # fetch one source only
    python fetch_inputs.py --dry-run          # show what would be fetched
    python fetch_inputs.py --check            # compare provenance vs upstream (no download)

Authentication (CERN GitLab only — GitHub sources are public):
    export CERN_GITLAB_TOKEN=<your_personal_access_token>
    Token needs at least read_api + read_repository scopes.
"""

import os
import sys
import json
import hashlib
import datetime
import argparse
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML not found. Run: pip install pyyaml  (or: conda install pyyaml)")


# ── token resolution ─────────────────────────────────────────────────────────

_SCRIPT_DIR = Path(__file__).parent
TOKEN_FILES = [
    _SCRIPT_DIR / '.gitlab_token',          # local to code/ dir (easiest to create)
    Path.home() / '.cern_gitlab_token',     # home dir fallback
]

def resolve_token(auth_env: str) -> str:
    """
    Resolve auth token from (in order):
      1. Environment variable (auth_env)
      2. code/.gitlab_token  ← create with: echo $CERN_GITLAB_TOKEN > code/.gitlab_token
      3. ~/.cern_gitlab_token
    """
    if not auth_env:
        return ''
    token = os.environ.get(auth_env, '').strip()
    if token:
        return token
    for tf in TOKEN_FILES:
        if tf.exists():
            token = tf.read_text().strip()
            if token:
                print(f"  (token loaded from {tf})")
                return token
    return ''


# ── helpers ──────────────────────────────────────────────────────────────────

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _request(url: str, headers: dict = None, label: str = "") -> bytes:
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} fetching {label or url}: {e.reason}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"URL error fetching {label or url}: {e.reason}")


# ── repo URL parsing ──────────────────────────────────────────────────────────

def parse_repo_url(url: str):
    """
    Returns (host, owner_or_none, project_path, repo_type).
    project_path is the full path after the host, e.g. 'acc-models/fcc/fcc-ee-heb'.
    """
    url = url.rstrip('/')
    if url.endswith('.git'):
        url = url[:-4]
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc
    path = parsed.path.lstrip('/')

    if host == 'github.com':
        parts = path.split('/', 1)
        owner = parts[0]
        repo = parts[1] if len(parts) > 1 else ''
        return host, owner, repo, 'github'
    else:
        return host, None, path, 'gitlab'


# ── GitLab helpers ────────────────────────────────────────────────────────────

def _gitlab_headers(token: str) -> dict:
    return {"PRIVATE-TOKEN": token} if token else {}


def gitlab_latest_commit(host: str, project_path: str, branch: str, token: str) -> str:
    # Try API with token first; fall back gracefully (project may be public but API-gated).
    encoded = urllib.parse.quote(project_path, safe='')
    url = (f"https://{host}/api/v4/projects/{encoded}/repository/commits"
           f"?ref_name={urllib.parse.quote(branch)}&per_page=1")
    try:
        data = json.loads(_request(url, _gitlab_headers(token), label=f"GitLab commits/{branch}"))
        return data[0]['id'] if data else "unknown"
    except RuntimeError:
        # API not accessible — return branch name as version identifier
        return f"branch:{branch}"


def gitlab_raw_url(host: str, project_path: str, branch: str, file_path: str) -> str:
    # Use the web raw URL — works without auth for public projects.
    # API URL (/api/v4/projects/.../repository/files/.../raw) requires PAT auth.
    return f"https://{host}/{project_path}/-/raw/{branch}/{file_path}"


# ── GitHub helpers ────────────────────────────────────────────────────────────

def github_latest_commit(owner: str, repo: str, branch: str) -> str:
    url = f"https://api.github.com/repos/{owner}/{repo}/commits/{branch}"
    headers = {"Accept": "application/vnd.github.v3+json"}
    try:
        data = json.loads(_request(url, headers, label=f"GitHub commits/{branch}"))
        return data.get('sha', 'unknown')
    except RuntimeError:
        return "unknown"


def github_raw_url(owner: str, repo: str, branch: str, file_path: str) -> str:
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{file_path}"


# ── download ──────────────────────────────────────────────────────────────────

def _is_html_login_page(data: bytes) -> bool:
    return data[:100].lstrip().startswith(b'<!DOCTYPE html') or data[:100].lstrip().startswith(b'<html')


def download_file(url: str, local_path: str, headers: dict = None, dry_run: bool = False):
    if dry_run:
        print(f"    [dry-run] {url}")
        print(f"           → {local_path}")
        return
    os.makedirs(str(Path(local_path).parent), exist_ok=True)
    data = _request(url, headers, label=Path(local_path).name)
    if _is_html_login_page(data):
        raise RuntimeError(
            f"Got HTML login page instead of file — CERN GitLab requires browser SSO.\n"
            f"    Download manually:\n"
            f"      Browser URL: {url.split('/-/raw/')[0].replace('/api/v4/projects/','/')}\n"
            f"      Save to:     {local_path}\n"
            f"    Then run:  python fetch_inputs.py --register-local"
        )
    with open(local_path, 'wb') as f:
        f.write(data)
    size_kb = os.path.getsize(local_path) / 1e3
    print(f"    Saved: {local_path}  ({size_kb:.1f} kB)")


# ── validation ────────────────────────────────────────────────────────────────

def extract_archive(archive_path: str, extract_to: str, dry_run: bool = False) -> list:
    """
    Extract a 7z archive. Returns list of extracted filenames.
    Tries py7zr first, falls back to system 7z command.
    """
    if dry_run:
        print(f"    [dry-run] Would extract {Path(archive_path).name} → {extract_to}")
        return []

    os.makedirs(extract_to, exist_ok=True)
    extracted = []

    # Try py7zr (pure Python, no system dependency)
    try:
        import py7zr
        with py7zr.SevenZipFile(archive_path, mode='r') as z:
            names = z.getnames()
            z.extractall(path=extract_to)
        extracted = names
        print(f"    Extracted (py7zr): {', '.join(names)} → {extract_to}")
        return extracted
    except ImportError:
        pass  # fall through to system 7z
    except Exception as e:
        print(f"    ⚠ py7zr failed: {e} — trying system 7z")

    # Fall back to system 7z
    try:
        result = subprocess.run(
            ['7z', 'x', archive_path, f'-o{extract_to}', '-y'],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())
        # List what was extracted
        for line in result.stdout.splitlines():
            if line.startswith('Extracting'):
                extracted.append(line.split()[-1])
        print(f"    Extracted (7z): {', '.join(extracted) if extracted else 'files'} → {extract_to}")
        return extracted
    except FileNotFoundError:
        raise RuntimeError(
            "Neither py7zr nor system 7z found.\n"
            "Install one of: pip install py7zr   OR   conda install p7zip"
        )


def validate_file(local_path: str, checks: list):
    if not checks:
        return
    name = Path(local_path).name
    print(f"    Validating {name}...")

    for check in checks:
        kind = check.get('check')
        try:
            if kind == 'json_valid':
                with open(local_path) as f:
                    json.load(f)
                print(f"      ✓ json_valid")

            elif kind == 'key_exists':
                with open(local_path) as f:
                    data = json.load(f)
                for k in check.get('keys', []):
                    if k in data:
                        print(f"      ✓ key '{k}' present")
                    else:
                        print(f"      ⚠ key '{k}' MISSING")

            elif kind == 'column_count':
                expected = check.get('expected')
                with open(local_path) as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        sep = ',' if ',' in line else None
                        ncols = len(line.split(sep))
                        marker = "✓" if ncols == expected else "⚠"
                        print(f"      {marker} column_count = {ncols} (expected {expected})")
                        break

            elif kind == 'no_nan':
                with open(local_path) as f:
                    found = any('nan' in line.lower() for line in f
                                if not line.startswith('#'))
                if found:
                    print(f"      ⚠ NaN values detected in {name}")
                else:
                    print(f"      ✓ no_nan")

            elif kind == 'z_monotonic':
                # Works for comma-separated and whitespace-separated (ECSV) files.
                # Skips comment lines (#) and non-numeric header lines.
                vals = []
                with open(local_path) as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        sep = ',' if ',' in line else None
                        first = line.split(sep)[0].strip()
                        try:
                            vals.append(float(first))
                        except ValueError:
                            pass  # skip header name row
                if vals:
                    mono = all(vals[i] <= vals[i+1] for i in range(len(vals)-1))
                    print(f"      {'✓' if mono else '⚠'} z_monotonic ({len(vals)} rows)")
                else:
                    print(f"      ⚠ z_monotonic: no numeric rows found in first column")

            elif kind == 'sheet_exists':
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(local_path, read_only=True)
                    sheet = check.get('sheet', '')
                    if sheet in wb.sheetnames:
                        print(f"      ✓ sheet '{sheet}' found")
                    else:
                        print(f"      ⚠ sheet '{sheet}' not found; available: {wb.sheetnames}")
                except ImportError:
                    print(f"      ⚠ openpyxl not available — skipping sheet check")

        except Exception as e:
            print(f"      ✗ check '{kind}' failed: {e}")


def inspect_csv_header(local_path: str, n_lines: int = 10):
    """Print the first n_lines of a CSV to help identify columns and metadata."""
    print(f"\n    --- first {n_lines} lines of {Path(local_path).name} ---")
    with open(local_path, errors='replace') as f:
        for i, line in enumerate(f):
            if i >= n_lines:
                break
            print(f"    {line}", end='')
    print(f"    ---")


# ── check mode (no download) ──────────────────────────────────────────────────

def check_upstream(manifest: dict, provenance: dict, script_dir: Path):
    """Compare local provenance against current upstream commit hashes."""
    print("Checking upstream for updates...\n")
    for source_name, source in manifest.get('sources', {}).items():
        repo_url = source['repo']
        branch = source['branch']
        auth_env = source.get('auth_env')
        token = resolve_token(auth_env) if auth_env else ''
        host, owner, project_path, repo_type = parse_repo_url(repo_url)

        print(f"  {source_name} ({branch})")
        try:
            if repo_type == 'gitlab':
                current = gitlab_latest_commit(host, project_path, branch, token)
            else:
                current = github_latest_commit(owner, project_path, branch)
        except RuntimeError as e:
            print(f"    ⚠ Could not reach upstream: {e}")
            continue

        for file_entry in source.get('files', []):
            local_rel = file_entry.get('local', '')
            key = source_name + '/' + Path(local_rel).name
            cached = provenance.get(key, {}).get('commit', 'none')
            status = "up to date" if cached == current else "⚠ UPSTREAM UPDATED"
            print(f"    {Path(local_rel).name}: local={cached[:12]} upstream={current[:12]} — {status}")
        print()


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Fetch and version-lock upstream input files for xsuite_heb."
    )
    parser.add_argument('--source', metavar='NAME',
                        help="Only process this source (e.g. lattice, wake, parameters)")
    parser.add_argument('--dry-run', action='store_true',
                        help="Print what would be done without downloading")
    parser.add_argument('--check', action='store_true',
                        help="Compare local provenance against upstream (no download)")
    parser.add_argument('--inspect', action='store_true',
                        help="Print first lines of downloaded CSV/text files")
    parser.add_argument('--manifest', default='_inputs/upstream.yaml',
                        help="Path to upstream.yaml (default: _inputs/upstream.yaml)")
    parser.add_argument('--register-local', action='store_true',
                        help="Skip download; validate existing local files and write provenance. "
                             "Use when files were downloaded manually via browser.")
    args = parser.parse_args()

    script_dir = Path(__file__).parent
    manifest_path = script_dir / args.manifest

    if not manifest_path.exists():
        sys.exit(f"Manifest not found: {manifest_path}")

    with open(manifest_path) as f:
        manifest = yaml.safe_load(f)

    validation_rules = manifest.get('validation', {})
    provenance_file = script_dir / manifest.get('provenance_file', '_inputs/provenance.json')

    provenance = {}
    if provenance_file.exists():
        with open(provenance_file) as f:
            provenance = json.load(f)

    if args.check:
        check_upstream(manifest, provenance, script_dir)
        return

    for source_name, source in manifest.get('sources', {}).items():
        if args.source and args.source != source_name:
            continue

        print(f"\n{'='*60}")
        print(f"  {source_name.upper()} — {source.get('description', '')}")
        print(f"  repo:   {source['repo']}")
        print(f"  branch: {source['branch']}")
        print(f"{'='*60}")

        repo_url = source['repo']
        branch = source['branch']
        auth_env = source.get('auth_env')
        token = resolve_token(auth_env) if auth_env else ''

        if auth_env and not token and not args.dry_run:
            print(f"  ⚠ Token not found in ${auth_env} or {TOKEN_FILE} — requests will be rejected")

        host, owner, project_path, repo_type = parse_repo_url(repo_url)

        # Get latest commit hash
        commit = "dry-run"
        if not args.dry_run:
            print(f"  Resolving latest commit on '{branch}'...")
            try:
                if repo_type == 'gitlab':
                    commit = gitlab_latest_commit(host, project_path, branch, token)
                else:
                    commit = github_latest_commit(owner, project_path, branch)
                print(f"  Commit: {commit[:16]}...")
            except RuntimeError as e:
                print(f"  ⚠ Could not resolve commit hash: {e}")
                commit = "unknown"

        for file_entry in source.get('files', []):
            remote_path = file_entry.get('remote', '')
            local_rel = file_entry.get('local', '')
            optional = file_entry.get('optional', False)

            print(f"\n  File: {Path(local_rel).name}")

            if not remote_path or remote_path.upper() == 'TBD':
                print(f"    ⚠ Skipped — remote path is TBD. Update upstream.yaml first.")
                continue

            local_path = str(script_dir / local_rel)

            # Build download URL
            if repo_type == 'gitlab':
                headers = _gitlab_headers(token)
                url = gitlab_raw_url(host, project_path, branch, remote_path)
            else:
                headers = {}
                url = github_raw_url(owner, project_path, branch, remote_path)

            if args.register_local:
                if not Path(local_path).exists():
                    print(f"    ⚠ --register-local: file not found at {local_path} — place it there first")
                    continue
                print(f"    Using existing local file ({Path(local_path).stat().st_size/1e3:.1f} kB)")
            else:
                try:
                    download_file(url, local_path, headers=headers, dry_run=args.dry_run)
                except RuntimeError as e:
                    if optional:
                        print(f"    ℹ Optional — skipped: {e}")
                        continue
                    else:
                        print(f"    ✗ {e}")
                        continue  # report error but continue with other files

            if args.dry_run:
                if file_entry.get('extract'):
                    extract_archive(local_path, str(script_dir / file_entry.get('extract_to', '_inputs/')), dry_run=True)
                continue

            # Extract archive if needed (e.g. .7z)
            extracted_files = []
            if file_entry.get('extract') and Path(local_path).exists():
                extract_to = str(script_dir / file_entry.get('extract_to', '_inputs/'))
                try:
                    extracted_files = extract_archive(local_path, extract_to)
                except RuntimeError as e:
                    print(f"    ✗ Extraction failed: {e}")
                    sys.exit(1)

            # Inspect CSV header if requested
            target_path = local_path
            if args.inspect and Path(target_path).suffix in ('.csv', '.txt', '.dat'):
                inspect_csv_header(target_path)

            # Validate (validate extracted files if applicable, otherwise the downloaded file)
            validate_targets = [str(script_dir / f) for f in extracted_files] if extracted_files else [local_path]
            for vpath in validate_targets:
                file_checks = validation_rules.get(Path(vpath).name, [])
                validate_file(vpath, file_checks)

            # Record provenance
            key = source_name + '/' + Path(local_rel).name
            provenance[key] = {
                "source_name": source_name,
                "repo": repo_url,
                "branch": branch,
                "commit": commit,
                "remote_path": remote_path,
                "local_path": local_rel,
                "sha256": sha256_file(local_path),
                "extracted_files": extracted_files,
                "fetched_at": datetime.datetime.utcnow().isoformat() + "Z",
            }

    if not args.dry_run:
        with open(provenance_file, 'w') as f:
            json.dump(provenance, f, indent=2)
        print(f"\nProvenance written → {provenance_file}")

    print("\nDone.")


if __name__ == '__main__':
    main()
