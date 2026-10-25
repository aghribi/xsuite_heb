#!/bin/bash
# site.sh: drive a compute site from the laptop clone. Sites: sites/<site>.env.
#
#   tools/site.sh <site> deploy               clone or update the site copy of the current branch
#   tools/site.sh <site> setup                install the image of the current lock (environment/), then envcheck
#   tools/site.sh <site> envcheck             image present, lock hash and package versions as in the lock
#   tools/site.sh <site> submit [opts] code/<job>.sh [KEY=VALUE ...]   (options: tools/xsh-submit --help)
#   tools/site.sh <site> status               your jobs in the site queue
#   tools/site.sh <site> logs <jobid>         tail of the job's output and error logs
#   tools/site.sh <site> index [--dry-run]    rebuild the site's run index
#   tools/site.sh <site> summarise [--force]  per-run summaries of new or changed runs (code/_analysis/summarise.py); run index first
#   tools/site.sh <site> view --study S [--name N] [--where Q] [--scan P] [--by P ...]   build a view on the site (code/_analysis/views.py, studies in code/_analysis/studies/)
#   tools/site.sh <site> pull                 copy the site's summaries and views to results_views/<site>/ in this clone
#   tools/site.sh <site> check-analysis [TAG] analysis modules against the TAG analysis code (default v22.10) on stored runs
#   tools/site.sh <site> shell                interactive shell in the site copy
#
# deploy and submit refuse a dirty or unpushed laptop branch; submit also refuses
# a site copy that is not at the laptop commit, so every job runs pushed code.
set -euo pipefail

die() { echo "site.sh: $*" >&2; exit 1; }
root="$(cd "$(dirname "$0")/.." && pwd)"
[ $# -ge 2 ] || { sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
site="$1" cmd="$2"; shift 2
[ -f "$root/sites/$site.env" ] || die "unknown site '$site' (no sites/$site.env)"
source "$root/sites/$site.env"
[ -f "$root/sites/$site.local.env" ] && source "$root/sites/$site.local.env"

branch="$(git -C "$root" symbolic-ref --short HEAD)"
head="$(git -C "$root" rev-parse HEAD)"

# Anonymous https clone URL from the laptop's origin (ssh or https form), and the project's image registry.
url="$(git -C "$root" remote get-url origin | sed -E 's#^ssh://git@([^:/]+)(:[0-9]+)?/#https://\1/#; s#^git@([^:]+):#https://\1/#')"
registry="$(echo "$url" | sed -E 's#^https://gitlab\.cern\.ch/(.*)\.git$#gitlab-registry.cern.ch/\1#' | tr '[:upper:]' '[:lower:]')"
hash="$("$root/tools/env-hash")"
image="fccee_sim-$hash.sif"

clean_and_pushed() {
  [ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ] || die "uncommitted changes: commit first"
  git -C "$root" fetch -q origin "$branch"
  [ "$head" = "$(git -C "$root" rev-parse "origin/$branch")" ] || die "branch $branch is not pushed to origin: push first"
}

# Remote shell snippet: cd into the site copy of $branch, or fail.
cd_copy='dir=$(git -C "$CLONE" worktree list --porcelain 2>/dev/null | awk -v b="refs/heads/$BRANCH" '"'"'/^worktree /{w=$2} $0=="branch "b{print w}'"'"')
[ -n "$dir" ] || { echo "no site copy of $BRANCH: run tools/site.sh '"$site"' deploy" >&2; exit 3; }
cd "$dir"'

# Container commands of index and summarise: through a blocking srun where login nodes cannot run containers.
oncompute="${COMPUTE_ONLY_RUNTIME:+srun ${SLURM_OPTS_test:-} --ntasks=1 --time=00:30:00 }"

# Remote snippet: bind of the Kerberos ticket cache, as in code/_job_env.sh (EOS refuses writes from the image without it).
krb='krb=""; case "${KRB5CCNAME:-}" in FILE:*|/*) krb=",$(dirname "${KRB5CCNAME#FILE:}")" ;; esac'

# Remote snippet, run on the login host in the site copy: scheduler records of this user's jobs for the run index,
# in $XSH_RUN_STATE/.accounting/<sched>.tsv (time, allocations, CPU used, memory, energy where measured).
# Slurm: sacct, appended from one day before the last dump (or from the oldest run); sites purge old records, so
# the file keeps them. The index keeps the last record of each job. HTCondor: rebuilt from the job user logs
# (code/logs/*.log, terminate event), as condor_history scans the whole schedd history (minutes per query).
acct='a="$XSH_RUN_STATE/.accounting"; f="$a/$SCHED.tsv"; mkdir -p "$a"
if [ "$SCHED" = condor ]; then
  cat code/logs/*.log 2>/dev/null | awk -v OFS="\t" "
    function id(s,  a) { gsub(/[()]/, \"\", s); split(s, a, \".\"); return (a[1] + 0) \".\" (a[2] + 0) }
    function sec(d, t,  x) { sub(/,/, \"\", t); split(t, x, \":\"); return d * 86400 + x[1] * 3600 + x[2] * 60 + x[3] }
    /^001 / { if (match(\$0, /alias=[^&>]*/)) host[id(\$2)] = substr(\$0, RSTART + 6, RLENGTH - 6) }
    /^005 / { j = id(\$2); u = s = c = m = mr = g = w = \"\" }
    j != \"\" && /Total Remote Usage/ { u = sec(\$2, \$3); s = sec(\$5, \$6) }
    j != \"\" && \$1 == \"Cpus\" { c = \$NF }
    j != \"\" && \$1 == \"GPUs\" { g = \$NF }
    j != \"\" && \$1 == \"Memory\" { m = \$4; mr = \$NF }
    j != \"\" && \$1 == \"TimeExecute\" { w = \$NF }
    j != \"\" && /^\.\.\./ { split(j, k, \".\"); print k[1], k[2], w, u, s, c, c, m, mr, g, host[j]; j = \"\" }
  " > "$f.new" && mv "$f.new" "$f"
else
  if [ -s "$f" ]; then since=$(( $(stat -c %Y "$f") - 86400 ))
  else since=$(find "$XSH_RUN_STATE" -mindepth 2 -maxdepth 2 -name config.json -printf "%T@\n" | sort -n | head -1 | cut -d. -f1); fi
  [ -z "$since" ] || sacct -u "$USER" -S "$(date -d "@$since" +%Y-%m-%dT%H:%M:%S)" -E now -n -P \
    -o JobID,ElapsedRaw,AllocTRES,TotalCPU,MaxRSS,ConsumedEnergyRaw,NodeList,State >> "$f" \
    || echo "sacct failed: scheduler records not updated" >&2
fi
echo "scheduler records: $(wc -l < "$f" 2>/dev/null || echo 0) lines in $f"'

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
  if [ -n "${IMAGE_FROM:-}" ]; then   # no runtime on the login nodes: copy the image from another site
    src_ssh="$(source "$root/sites/$IMAGE_FROM.env"; echo "$SSH")"; src_dir="$(source "$root/sites/$IMAGE_FROM.env"; echo "$IMAGE_DIR")"
    remote "mkdir -p '$IMAGE_DIR' '$XSH_RUN_STATE' '$XSH_RESULTS'"
    ssh -o BatchMode=yes "$SSH" "test -f '$IMAGE_DIR/$image'" || scp -3 -q "$src_ssh:$src_dir/$image" "$SSH:$IMAGE_DIR/$image"
  else
    remote "set -e
${CONTAINER_SETUP:-}
mkdir -p '$IMAGE_DIR' '$XSH_RUN_STATE' '$XSH_RESULTS' ${IMAGE_STAGE:+'$IMAGE_STAGE'}
dest='${IMAGE_STAGE:-$IMAGE_DIR}/$image'
[ -f '$IMAGE_DIR/$image' ] || [ -f \"\$dest\" ] || $CONTAINER pull \"\$dest\" 'docker://$registry/fccee_sim:$hash'
${IMAGE_INSTALL:+[ -f '$IMAGE_DIR/$image' ] || $IMAGE_INSTALL \"\$dest\"}"
  fi
  exec "$0" "$site" envcheck
  ;;
envcheck)
  # Sites whose login nodes cannot run containers: show the image; every job checks it before Python starts.
  [ "${COMPUTE_ONLY_RUNTIME:-}" ] && { echo "$site: containers run on compute nodes only; image $(ssh -o BatchMode=yes "$SSH" "ls -l '$IMAGE_DIR/$image'" 2>&1 | tail -1)"; exit 0; }
  remote "set -e
$cd_copy
${CONTAINER_SETUP:-}
img='$IMAGE_DIR/$image'
[ -f \"\$img\" ] || { echo \"no image \$img: run tools/site.sh $site setup\" >&2; exit 3; }
echo \"image \$img, lock \$($CONTAINER exec \"\$img\" cat /opt/lock/HASH) (code expects $hash), \$($CONTAINER exec \"\$img\" cat /opt/lock/gcc.txt)\"
OMP_NUM_THREADS=1 $CONTAINER exec --bind \"\$PWD\" \"\$img\" python tools/env-check.py"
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
  # Scheduler records are dumped on the login host first ($acct). The index runs on the host when INDEX_SETUP is set
  # (it can then see the scheduler); otherwise inside the image, without the stale-run check.
  args=""; [ $# -gt 0 ] && args="$(printf '%q ' "$@")"
  if [ -n "${INDEX_SETUP:-}" ]; then run_py="python"; else run_py="$oncompute$CONTAINER exec --bind \$PWD/..,$CLONE,$XSH_RUN_STATE,$XSH_RESULTS,$(dirname "$XSH_RESULTS")\$krb $IMAGE_DIR/$image python"; fi
  remote "set -e
$cd_copy
XSH_RUN_STATE='$XSH_RUN_STATE' SCHED='$SCHED'
$acct
${INDEX_SETUP:-${CONTAINER_SETUP:-}}
$krb
cd code
XSH_RUN_STATE='$XSH_RUN_STATE' XSH_RESULTS='$XSH_RESULTS' SCHED='$SCHED' XSH_SITE='$site' $run_py build_run_index.py $args"
  ;;
summarise)
  args=""; [ $# -gt 0 ] && args="$(printf '%q ' "$@")"
  remote "set -e
$cd_copy
${CONTAINER_SETUP:-}
$krb
cd code/_analysis
XSH_RESULTS='$XSH_RESULTS' $oncompute$CONTAINER exec --bind \$PWD/../..,$CLONE,$(dirname "$XSH_RESULTS"),$XSH_RUN_STATE\$krb $IMAGE_DIR/$image python summarise.py $args"
  ;;
view)
  args=""; [ $# -gt 0 ] && args="$(printf '%q ' "$@")"
  remote "set -e
$cd_copy
${CONTAINER_SETUP:-}
$krb
cd code/_analysis
XSH_RESULTS='$XSH_RESULTS' MPLCONFIGDIR=/tmp $CONTAINER exec --bind \$PWD/../..,$(dirname "$XSH_RESULTS"),$XSH_RUN_STATE\$krb $IMAGE_DIR/$image python views.py $args"
  ;;
check-analysis)
  ref="${1:-v22.10}"
  remote "set -e
$cd_copy
${CONTAINER_SETUP:-}
$krb
tmp=\$(mktemp -d); trap 'rm -rf \$tmp' EXIT
git archive $ref code/_analysis | tar -x -C \$tmp
XSH_RESULTS='$XSH_RESULTS' MPLCONFIGDIR=/tmp $CONTAINER exec --bind \$PWD,\$tmp,$(dirname "$XSH_RESULTS"),$XSH_RUN_STATE\$krb $IMAGE_DIR/$image python tests/analysis/check_v22.py --ref-dir \$tmp/code/_analysis"
  ;;
pull)
  mkdir -p "$root/results_views/$site"
  # Filters on the parent: a site without views/ yet is not an error, and the run folders are never walked.
  rsync -a --include='/summaries/***' --include='/views/***' --exclude='*' "$SSH:$(dirname "$XSH_RESULTS")/" "$root/results_views/$site/"
  echo "summaries and views in $root/results_views/$site/ (open views/<name>/index.html)"
  ;;
shell)
  ssh -t "$SSH" "cd \"\$(git -C '$CLONE' worktree list --porcelain | awk -v b='refs/heads/$branch' '/^worktree /{w=\$2} \$0==\"branch \"b{print w}')\" && exec \$SHELL -l"
  ;;
*) die "unknown command '$cmd'" ;;
esac
