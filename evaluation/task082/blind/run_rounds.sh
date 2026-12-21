#!/usr/bin/env bash
# Two shuffled rounds A-D (seeds 1082, 2082). Start the lab first, outside BLIND_WORK/runs:
#   python -m evaluation.local_lab.blind_app --seed 82 \
#     --write-manifest "$BLIND_WORK/private/manifest.json" --port 8790 --control-port 8791
# A run that ends on a usage limit is moved to runs/aborted/ and rerun later in
# the same position; it is never counted.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
for ROUND in ${ROUNDS:-1 2}; do
  ORDER=$(python3 -c "import random;r=random.Random(${ROUND}082);g=list('ABCD');r.shuffle(g);print(' '.join(g))")
  echo "round $ROUND order: $ORDER" >> "$BLIND_WORK/order.log"
  for G in $ORDER; do
    echo "$(date -u +%H:%M:%S) start r$ROUND-$G" >> "$BLIND_WORK/order.log"
    bash "$HERE/run_blind.sh" "$ROUND" "$G"
    echo "$(date -u +%H:%M:%S) end r$ROUND-$G $(cat "$BLIND_WORK/runs/r$ROUND-$G/meta.json")" >> "$BLIND_WORK/order.log"
  done
done
