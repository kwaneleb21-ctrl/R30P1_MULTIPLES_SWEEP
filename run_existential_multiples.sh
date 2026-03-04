#!/usr/bin/env bash
set -euo pipefail

# Existential certification for multiples M = k * lcm(p,2), with decoupled spatial radius.
# Produces CNF + DRAT proof + drat-trim verification logs + SHA256 manifest.

# ---- configurable via environment ----
P_MIN="${P_MIN:-13}"
P_MAX="${P_MAX:-30}"

# Either set K_LIST="1 2 4 8 16" or set K_MAX=16
K_MAX="${K_MAX:-16}"
K_LIST="${K_LIST:-}"  # optional explicit list

RADIUS="${RADIUS:-25}"
TIMEOUT_SECS="${TIMEOUT_SECS:-0}"

KISSAT_BIN="${KISSAT_BIN:-/content/kissat/build/kissat}"
DRATTRIM_BIN="${DRATTRIM_BIN:-/content/drat-trim/drat-trim}"
GEN="${GEN:-./gen_cone_block_dimacs.py}"

# Core (bridge-tight) defaults: disable diagonal + right-edge unless you explicitly override.
CORE_FLAGS="${CORE_FLAGS:---no_diag --no_right_edge}"
EXIST_FLAGS="${EXIST_FLAGS:---existential_word}"
KISSAT_OPTS="${KISSAT_OPTS:---quiet}"

OUTROOT="${OUTROOT:-/content/drive/MyDrive/rule30_existential_runs}"
RUNNAME="${RUNNAME:-multiples_$(date +%Y%m%d_%H%M%S)}"
OUTDIR="$OUTROOT/$RUNNAME"

mkdir -p "$OUTDIR"/{cnf,proof,logs,proof_logs,verify_logs}

RESULTS="$OUTDIR/results_multiples.csv"
echo "p,m0,k,M,radius,status,rc,seconds,cnf,proof,verify_log" > "$RESULTS"

now_ms() { python3 - <<'PY'
import time
print(int(time.time()*1000))
PY
}

run_one() {
  local p="$1" m0="$2" k="$3" M="$4"
  local base="exists_p${p}_M${M}_r${RADIUS}"
  local cnf="$OUTDIR/cnf/${base}.cnf"
  local proof="$OUTDIR/proof/${base}.drat"
  local log="$OUTDIR/logs/${base}.log"
  local vlog="$OUTDIR/verify_logs/${base}.verify.log"

  # Generate CNF
  python3 "$GEN" --p "$p" --period_M "$M" --radius "$RADIUS" $EXIST_FLAGS $CORE_FLAGS > "$cnf"

  # Solve + produce proof
  local t0 t1 dt rc status
  t0="$(now_ms)"
  if [[ "$TIMEOUT_SECS" -gt 0 ]]; then
    set +e
    timeout "$TIMEOUT_SECS" "$KISSAT_BIN" $KISSAT_OPTS -f "$cnf" "$proof" >"$log" 2>&1
    rc=$?
    set -e
  else
    set +e
    "$KISSAT_BIN" $KISSAT_OPTS -f "$cnf" "$proof" >"$log" 2>&1
    rc=$?
    set -e
  fi
  t1="$(now_ms)"
  dt=$((t1 - t0))

  if [[ "$rc" -eq 10 ]]; then
    status="SAT"
  elif [[ "$rc" -eq 20 ]]; then
    status="UNSAT"
  elif [[ "$rc" -eq 124 ]]; then
    status="TIMEOUT"
  else
    status="ERROR_RC_${rc}"
  fi

  # Verify proof only for UNSAT
  if [[ "$status" == "UNSAT" ]]; then
    set +e
    "$DRATTRIM_BIN" "$cnf" "$proof" >"$vlog" 2>&1
    vrc=$?
    set -e
    if [[ "$vrc" -ne 0 ]]; then
      status="UNSAT_PROOF_VERIFY_FAIL"
    fi
  else
    echo "SKIP verify (status=$status)" >"$vlog"
  fi

  printf "%s,%s,%s,%s,%s,%s,%s,%.3f,%s,%s,%s\n" \
    "$p" "$m0" "$k" "$M" "$RADIUS" "$status" "$rc" "$(python3 - <<PY
print(${dt}/1000.0)
PY
)" "$(basename "$cnf")" "$(basename "$proof")" "$(basename "$vlog")" \
    >> "$RESULTS"
}

# Determine k values
if [[ -n "$K_LIST" ]]; then
  KS=($K_LIST)
else
  KS=()
  for ((k=1;k<=K_MAX;k++)); do KS+=("$k"); done
fi

for ((p=P_MIN;p<=P_MAX;p++)); do
  m0="$(python3 - <<PY
import math
p=${p}
print((p*2)//math.gcd(p,2))
PY
)"
  for k in "${KS[@]}"; do
    M=$((k * m0))
    echo "[p=$p m0=$m0 k=$k M=$M r=$RADIUS]"
    run_one "$p" "$m0" "$k" "$M"
  done
done

# Manifests + versions
(
  cd "$OUTDIR"
  sha256sum \
    results_multiples.csv \
    cnf/*.cnf proof/*.drat logs/*.log verify_logs/*.verify.log \
    > sha256_manifest_full_with_proofs.txt
) || true

echo "OK. Wrote $RESULTS"
echo "OUTDIR=$OUTDIR"
