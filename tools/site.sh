#!/bin/bash
# site.sh: drive a compute site from the laptop clone. Sites: sites/<site>.env.
#
#   tools/site.sh <site> deploy               clone or update the site copy of the current branch
#   tools/site.sh <site> setup                create the Python env from environment/fccee_sim.{conda,pip}.txt
#   tools/site.sh <site> submit [opts] code/<job>.sh [KEY=VALUE ...]   (options: tools/xsh-submit --help)
#   tools/site.sh <site> status               your jobs in the site queue
#   tools/site.sh <site> logs <jobid>         tail of the job's output and error logs
#   tools/site.sh <site> index [--dry-run]    rebuild the site's run index
#   tools/site.sh <site> shell                interactive shell in the site copy
#
# deploy and submit refuse a dirty or unpushed laptop branch; submit also refuses
# a site copy that is not at the laptop commit, so every job runs pushed code.
set -euo pipefail

die() { echo "site.sh: $*" >&2; exit 1; }
root="$(cd "$(dirname "$0")/.." && pwd)"
[ $# -ge 2 ] || { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
site="$1" cmd="$2"; shift 2
[ -f "$root/sites/$site.env" ] || die "unknown site '$site' (no sites/$site.env)"
source "$root/sites/$site.env"
[ -f "$root/sites/$site.local.env" ] && source "$root/sites/$site.local.env"

branch="$(git -C "$root" symbolic-ref --short HEAD)"
head="$(git -C "$root" rev-parse HEAD)"

# Anonymous https clone URL from the laptop's origin (ssh or https form).
url="$(git -C "$root" remote get-url origin | sed -E 's#^ssh://git@([^:/]+)(:[0-9]+)?/#https://\1/#; s#^git@([^:]+):#https://\1/#')"

clean_and_pushed() {
  [ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ] || die "uncommitted changes: commit first"
  git -C "$root" fetch -q origin "$branch"
  [ "$head" = "$(git -C "$root" rev-parse "origin/$branch")" ] || die "branch $branch is not pushed to origin: push first"
}

# Remote shell snippet: cd into the site copy of $branch, or fail.
cd_copy='dir=$(git -C "$CLONE" worktree list --porcelain 2>/dev/null | awk -v b="refs/heads/$BRANCH" '"'"'/^worktree /{w=$2} $0=="branch "b{print w}'"'"')
[ -n "$dir" ] || { echo "no site copy of $BRANCH: run tools/site.sh '"$site"' deploy" >&2; exit 3; }
cd "$dir"'

remote() {   # run a bash script on the site, in a login shell (site proxies and modules), with the site variables set
  ssh -o BatchMode=yes "$SSH" "CLONE='$CLONE' BRANCH='$branch' HEAD='$head' URL='$url' SITE='$site' bash -l -s" <<< "$1"
}

case "$cmd" in
deploy)
  clean_and_pushed
  remote 'set -e
if [ ! -d "$CLONE/.git" ]; then
  mkdir -p "$(dirname "$CLONE")"
  git clone -q --branch "$BRANCH" "$URL" "$CLONE"
fi
git -C "$CLONE" fetch -q origin
dir=$(git -C "$CLONE" worktree list --porcelain | awk -v b="refs/heads/$BRANCH" '"'"'/^worktree /{w=$2} $0=="branch "b{print w}'"'"')
if [ -z "$dir" ]; then
  dir="$CLONE.$BRANCH"
  git -C "$CLONE" worktree add -q "$dir" "$BRANCH"
fi
cd "$dir"
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "site copy $dir has local changes: not touching it" >&2; exit 4; }
git merge -q --ff-only "origin/$BRANCH"
[ "$(git rev-parse HEAD)" = "$HEAD" ] || { echo "site copy is at $(git rev-parse --short HEAD), laptop at ${HEAD:0:7}" >&2; exit 5; }
echo "$SITE" > sites/.site
echo "deployed $BRANCH $(git describe --tags --always) to $(hostname -s):$dir"'
  ;;
setup)
  remote "set -e
$cd_copy
$ENV_SETUP
mkdir -p '$(dirname "$ENV_PREFIX")' '$XSH_RUN_STATE' '$XSH_RESULTS'
mkdir -p \"\${XDG_CACHE_HOME:-\$HOME/.cache}\" \${CONDA_PKGS_DIRS:+\"\$CONDA_PKGS_DIRS\"}
[ -d '$ENV_PREFIX/conda-meta' ] || conda create -q -y -p '$ENV_PREFIX' --file environment/fccee_sim.conda.txt
conda activate '$ENV_PREFIX'
export PATH='$ENV_PREFIX/bin':\$PATH
PYTHONNOUSERSITE=1 python -m pip install -q -r environment/fccee_sim.pip.txt
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -c 'import xtrack, xpart, xfields, mpi4py, h5py, pyarrow; print(\"created $ENV_PREFIX: xtrack\", xtrack.__version__)'"
  ;;
submit)
  clean_and_pushed
  args=""; [ $# -gt 0 ] && args="$(printf '%q ' "$@")"
  remote "set -e
$cd_copy
[ \"\$(git rev-parse HEAD)\" = \"\$HEAD\" ] || { echo \"site copy is at \$(git rev-parse --short HEAD), laptop at \${HEAD:0:7}: run tools/site.sh $site deploy\" >&2; exit 5; }
XSH_SITE=$site tools/xsh-submit $args"
  ;;
status)
  if [ "$SCHED" = condor ]; then remote 'condor_q'; else remote 'squeue -u "$USER" -o "%.12i %.24j %.10P %.8T %.10M %.12l %R"'; fi
  ;;
logs)
  [ $# -ge 1 ] || die "usage: tools/site.sh $site logs <jobid>"
  remote "$cd_copy
for f in code/logs/*_$1.out code/logs/*_$1.err code/logs/*_$1.0.out code/logs/*_$1.0.err; do [ -f \"\$f\" ] && { echo \"== \$f\"; tail -n 40 \"\$f\"; }; done; true"
  ;;
index)
  args=""; [ $# -gt 0 ] && args="$(printf '%q ' "$@")"
  remote "set -e
$cd_copy
${INDEX_SETUP:-$ENV_SETUP; conda activate '$ENV_PREFIX'; export PATH='$ENV_PREFIX/bin':\$PATH}
cd code
XSH_RUN_STATE='$XSH_RUN_STATE' XSH_RESULTS='$XSH_RESULTS' SCHED='$SCHED' python build_run_index.py $args"
  ;;
shell)
  ssh -t "$SSH" "cd \"\$(git -C '$CLONE' worktree list --porcelain | awk -v b='refs/heads/$branch' '/^worktree /{w=\$2} \$0==\"branch \"b{print w}')\" && exec \$SHELL -l"
  ;;
*) die "unknown command '$cmd'" ;;
esac
