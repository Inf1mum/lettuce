# Turns alternated CommandPathBenchmark runs (JMH -rf json, -prof gc, one fork per run) of a baseline and a
# candidate tree into github-action-benchmark's custom format: time and bytes per operation for each side.
# Every point's hover text names the measured commit, the runner's CPU and the per-fork values;
# the candidate's points also show the difference to the baseline measured in the same job.
# Arguments: --slurpfile base <files> --slurpfile cand <files> (each file: one JMH result array)
#            --arg cpu --arg cores --arg baseSha --arg candSha
def mean(xs): (xs | add) / (xs | length);
def r1: . * 10 | round / 10;
def show(xs): [ xs[] | r1 | tostring ] | join(" / ");
def times(runs): [ runs[][0].primaryMetric.score ];
def bytes(runs): [ runs[][0].secondaryMetrics | to_entries[] | select(.key | endswith("gc.alloc.rate.norm")) | .value.score ];
(mean(times($base))) as $tb | (mean(times($cand))) as $tc
| (mean(bytes($base))) as $bb | (mean(bytes($cand))) as $bc
| "cpu: \($cpu) (\($cores) cores)\nforks: \($base | length) per side, alternated in one job, same JMH version" as $machine
| [
    { name: "CommandPathBenchmark.asyncGet time (main)", value: $tb, unit: "ns/op",
      extra: "commit: \($baseSha[0:9])\n\($machine)\nper fork: \(show(times($base))) ns/op" },
    { name: "CommandPathBenchmark.asyncGet time (feature)", value: $tc, unit: "ns/op",
      extra: "commit: \($candSha[0:9])\n\($machine)\nper fork: \(show(times($cand))) ns/op\nvs main: \(((($tc / $tb - 1) * 100) | r1) + 0)%" },
    { name: "CommandPathBenchmark.asyncGet allocation (main)", value: $bb, unit: "B/op",
      extra: "commit: \($baseSha[0:9])\n\($machine)\nper fork: \(show(bytes($base))) B/op" },
    { name: "CommandPathBenchmark.asyncGet allocation (feature)", value: $bc, unit: "B/op",
      extra: "commit: \($candSha[0:9])\n\($machine)\nper fork: \(show(bytes($cand))) B/op\nvs main: \((($bc - $bb) | round) + 0) B/op" }
  ]
