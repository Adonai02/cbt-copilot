#!/usr/bin/env bash
# All heavy LLM runs, strictly sequential (parallel requests give no extra throughput for this model).
# Usage: caffeinate -is bash scripts/run_queue.sh > logs/queue.log 2>&1
set -u
cd "$(dirname "$0")/.."
source .venv/bin/activate
PY="python scripts/run_experiments.py"
step() { echo "=== $(date '+%H:%M:%S') $*"; "$@" || echo "!!! step failed: $*"; }

# stage A - in-context learning + CoT methods on the primary model (OLLAMA_MODEL in .env)
step $PY --provider ollama --methods zero_shot,few_shot_random,few_shot_knn,zero_shot_cot,few_shot_cot_knn
# stage B - reframing, safety (primary model) ; cross-model + judges
step $PY --task reframe --provider ollama
step $PY --task safety --provider ollama
step $PY --provider ollama --model gemma3:4b --methods cross
step $PY --task judge
ollama stop gemma3:4b || true
# stage C - expensive reasoning methods on the primary model
step $PY --provider ollama --methods dot,tree_of_thought,probe_guided_tot,self_consistency
step $PY --provider ollama --methods ablation --n 100
echo "=== $(date '+%H:%M:%S') queue finished"
