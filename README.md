# Rule 30 Band SAT Sweep (Kissat) — Resumable (Fixed)

Includes:
- `gen_cone_block_dimacs.py` — CNF generator (exact)
- `run_kissat_sweep.sh` — sweep runner with:
  - resume (OUTDIR/done.set)
  - chunking (WORD_START/WORD_END)
  - correct handling of Kissat exit codes under TIMEOUT_SECS (10=SAT, 20=UNSAT, 124=TIMEOUT)
- `run_existential_by_p.sh` — existential runner (one CNF per p)
- `verify_all.sh` — verifies a run directory:
  - checks SHA256 manifest (prefers `sha256_manifest_full_with_proofs.txt`)
  - verifies DRAT proofs with `drat-trim` if present (builds drat-trim automatically if missing)

## Quick start
```bash
chmod +x run_kissat_sweep.sh
./run_kissat_sweep.sh
```

## Example
```bash
P_START=13 P_END=20 OUTDIR=run_full KISSAT_OPTS="--quiet" ./run_kissat_sweep.sh
```

## Chunking
```bash
P_START=20 P_END=20 WORD_START=0 WORD_END=1023 OUTDIR=run_p20_chunk1 ./run_kissat_sweep.sh
```

Re-run the same command to resume (it will skip completed p,w pairs).


## Existential-by-p mode (stronger than per-word sweep)

Instead of fixing a word `w` and sweeping all `2^p` words, you can generate **one CNF per p**
that encodes:

> ∃ word W[0..p-1] such that the constraints are satisfiable.

This is enabled by the generator flag `--existential_word`, and the runner
`run_existential_by_p.sh`.

### Quick start (local)
```bash
chmod +x run_existential_by_p.sh
P_START=13 P_END=20 OUTDIR=exists_run KISSAT_OPTS="--quiet" TIMEOUT_SECS=30 ./run_existential_by_p.sh
```

Outputs:
- `${OUTDIR}/results_existential.csv`
- `${OUTDIR}/cnf/exists_p*.cnf`
- `${OUTDIR}/logs/exists_p*.log`

## Verify a proof-grade run bundle

If your run directory contains `cnf/exists_p*.cnf` and `proof/exists_p*.drat`, you can verify
hashes + proofs with:

```bash
chmod +x verify_all.sh
./verify_all.sh /path/to/run_dir
```

### Notes
- Kissat exit codes are interpreted directly: 10=SAT, 20=UNSAT, 124=TIMEOUT.
- Set `RIGHT_EDGE_FLAG=""` to disable `--right_edge`.
- Set `EMIT_W_MAP=1` to include CNF comment lines mapping `W[k]` variables.

## Colab single-cell (clone + build + run + save to Drive)

Paste this into a Colab **code cell**:

```bash
%%bash
set -euo pipefail

SWEEP_REPO="https://github.com/kwaneleb21-ctrl/R30P1SATSWEEP2.git"
KISSAT_REPO="https://github.com/arminbiere/kissat.git"

OUTDIR="exists_run"
P_START=13
P_END=20
DIAG_PHASE=0
RIGHT_EDGE_FLAG="--right_edge"
KISSAT_OPTS="--quiet"
TIMEOUT_SECS=30
EMIT_W_MAP=0

DRIVE_SUBDIR="rule30_band_sweep_runs"

cd /content

python3 - <<'PY'
from google.colab import drive
drive.mount('/content/drive')
PY

RUNSTAMP="$(date +%Y%m%d_%H%M%S)"
SAVE_DIR="/content/drive/MyDrive/${DRIVE_SUBDIR}/${OUTDIR}_${RUNSTAMP}"
mkdir -p "${SAVE_DIR}"

rm -rf kissat sweep
git clone "${KISSAT_REPO}" kissat
git clone "${SWEEP_REPO}" sweep

cd /content/kissat
./configure
make -j"$(nproc)"
./build/kissat --version | tee "${SAVE_DIR}/kissat_version.txt"

cd /content/sweep
chmod +x run_existential_by_p.sh

KISSAT_BIN=/content/kissat/build/kissat OUTDIR="${OUTDIR}" P_START="${P_START}" P_END="${P_END}" DIAG_PHASE="${DIAG_PHASE}" RIGHT_EDGE_FLAG="${RIGHT_EDGE_FLAG}" KISSAT_OPTS="${KISSAT_OPTS}" TIMEOUT_SECS="${TIMEOUT_SECS}" EMIT_W_MAP="${EMIT_W_MAP}" ./run_existential_by_p.sh 2>&1 | tee "${SAVE_DIR}/run.log"

cp -r "/content/sweep/${OUTDIR}" "${SAVE_DIR}/"

echo "Drive saved at: ${SAVE_DIR}"
echo "Results: ${SAVE_DIR}/${OUTDIR}/results_existential.csv"
```
