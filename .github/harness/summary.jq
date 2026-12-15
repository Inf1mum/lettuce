# Turns alternated CommandPathBenchmark runs (JMH -rf json, -prof gc, one fork per run) of a base and a
# candidate into a Markdown summary: time and bytes per operation for each side, their difference, and
# the per-fork values, plus the runner's CPU.
# Arguments: --slurpfile base <files> --slurpfile cand <files> (each file: one JMH result array)
#            --arg baseName --arg baseSha --arg candName --arg candSha --arg cpu --arg cores
def mean(xs): (xs | add) / (xs | length);
def r1: . * 10 | round / 10;
def show(xs): [ xs[] | r1 | tostring ] | join(" / ");
def times(runs): [ runs[][0].primaryMetric.score ];
def bytes(runs): [ runs[][0].secondaryMetrics | to_entries[] | select(.key | endswith("gc.alloc.rate.norm")) | .value.score ];
(mean(times($base))) as $tb | (mean(times($cand))) as $tc
| (mean(bytes($base))) as $bb | (mean(bytes($cand))) as $bc
| ((($bc - $bb) | round) + 0) as $db
| (((($tc / $tb - 1) * 100) | r1) + 0) as $dt
| [
    "### CommandPathBenchmark.asyncGet",
    "",
    "| | base: `\($baseName)` (`\($baseSha[0:9])`) | candidate: `\($candName)` (`\($candSha[0:9])`) | difference |",
    "|---|---|---|---|",
    "| time | \($tb | r1) ns/op | \($tc | r1) ns/op | \(if $dt > 0 then "+" else "" end)\($dt)% |",
    "| bytes | \($bb | round) B/op | \($bc | round) B/op | \(if $db > 0 then "+" else "" end)\($db) B/op |",
    "",
    "\($base | length) forks per side, alternated in one job, on \($cpu) (\($cores) cores).",
    "",
    "Per fork, time: base \(show(times($base))); candidate \(show(times($cand))) ns/op.",
    "",
    "Per fork, bytes: base \(show(bytes($base))); candidate \(show(bytes($cand))) B/op."
  ]
| join("\n")
