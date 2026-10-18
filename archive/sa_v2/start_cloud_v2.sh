set -eu
study=/root/autodl-tmp/cipheur_sa_plain_6workers_v2_900_20261009
inputs=/root/autodl-tmp/cipheur_classical_900_20261009/inputs
if [ -e "$study/batch_progress.json" ] || [ -e "$study/batch_launcher.pid" ] || [ -e "$study/results" ]; then
  echo 'Refusing to launch into a root with measured output or launch record' >&2
  exit 1
fi
/root/miniconda3/bin/python -B "$study/preflight_v2_readonly.py"
/root/miniconda3/bin/python -B "$study/audit_pilot_v2.py"
nohup /usr/bin/taskset -c 0-5 /root/miniconda3/bin/python -B "$study/run_batch.py" \
  --root "$study" --inputs-root "$inputs" --workers 6 \
  > "$study/batch_launcher.log" 2>&1 < /dev/null &
pid=$!
printf '%s\n' "$pid" > "$study/batch_launcher.pid"
printf 'timed_conversion_sa6_v2_launcher_pid=%s\n' "$pid"
printf 'study=%s\n' "$study"
