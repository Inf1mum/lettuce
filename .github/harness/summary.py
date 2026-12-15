"""Summarise alternated CommandPathBenchmark runs of a base and a candidate as Markdown.

Each JMH result file is one fork (JMH -rf json, -prof gc, -f 1). Per side, every fork counts as one sample:
the mean of its measured iterations. For time, the difference is the ratio of the two sides' means minus 1,
with a 95% bootstrap interval that resamples whole forks; the verdict follows the rule below. Bytes per
operation are exact, so they are compared directly.

Usage: summary.py --base-dir results --base-name main --base-sha <sha> --cand-name <name> --cand-sha <sha>
                  --cpu <model> --cores <n>
"""

import argparse
import glob
import json
import os
import random
import statistics

# a time difference only counts as a regression or an improvement beyond this, and only if the interval
# excludes zero; same-code runs differed by up to about 4% with 10 forks per side and 10 iterations each
THRESHOLD_PERCENT = 3.0
RESAMPLES = 10000
SEED = 1  # fixed, so the same results always give the same interval


def forks(directory, side):
    def number(path):
        return int(os.path.basename(path).split('-')[1].split('.')[0])

    samples = []
    for path in sorted(glob.glob(os.path.join(directory, side + '-*.json')), key=number):
        result = json.load(open(path))[0]
        time = statistics.mean(result['primaryMetric']['rawData'][0])
        alloc = next(v for k, v in result['secondaryMetrics'].items() if k.endswith('gc.alloc.rate.norm'))
        samples.append((time, statistics.mean(alloc['rawData'][0])))
    return samples


def interval(base, cand):
    rng = random.Random(SEED)
    ratios = []
    for _ in range(RESAMPLES):
        b = [rng.choice(base) for _ in base]
        c = [rng.choice(cand) for _ in cand]
        ratios.append((statistics.mean(c) / statistics.mean(b) - 1) * 100)
    ratios.sort()
    return ratios[int(0.025 * RESAMPLES)], ratios[int(0.975 * RESAMPLES) - 1]


def verdict(estimate, low, high):
    if low > 0 and estimate > THRESHOLD_PERCENT:
        return 'regression: slower than base beyond the noise'
    if high < 0 and estimate < -THRESHOLD_PERCENT:
        return 'faster than base beyond the noise'
    if low > 0 or high < 0:
        return 'no relevant change: a small difference, below the %g%% threshold' % THRESHOLD_PERCENT
    return 'no change: the difference is within the noise'


def signed(value, digits=1):
    value = round(value, digits) + 0  # + 0 turns -0.0 into 0.0
    return ('+' if value > 0 else '') + ('%.*f' % (digits, value))


def main():
    parser = argparse.ArgumentParser()
    for name in ('base-dir', 'base-name', 'base-sha', 'cand-name', 'cand-sha', 'cpu', 'cores'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()

    base, cand = forks(args.base_dir, 'base'), forks(args.base_dir, 'cand')
    base_time, cand_time = [t for t, _ in base], [t for t, _ in cand]
    base_bytes, cand_bytes = round(statistics.mean(b for _, b in base)), round(statistics.mean(b for _, b in cand))

    estimate = (statistics.mean(cand_time) / statistics.mean(base_time) - 1) * 100
    low, high = interval(base_time, cand_time)
    extra_bytes = cand_bytes - base_bytes

    lines = [
        '### CommandPathBenchmark.asyncGet',
        '',
        '| | base: `%s` (`%s`) | candidate: `%s` (`%s`) | difference | verdict |'
        % (args.base_name, args.base_sha[:9], args.cand_name, args.cand_sha[:9]),
        '|---|---|---|---|---|',
        '| time | %.1f ns/op | %.1f ns/op | %s%% (95%% interval %s%% to %s%%) | %s |'
        % (statistics.mean(base_time), statistics.mean(cand_time), signed(estimate), signed(low), signed(high),
           verdict(estimate, low, high)),
        '| bytes | %d B/op | %d B/op | %s B/op | %s |'
        % (base_bytes, cand_bytes, signed(extra_bytes, 0),
           'no change' if extra_bytes == 0 else ('regression: more bytes per command' if extra_bytes > 0 else 'fewer bytes per command')),
        '',
        '%d forks per side, alternated in one job, on %s (%s cores). Each fork is one sample; the interval comes from '
        '%d bootstrap resamples of whole forks. A time difference is a regression only if the interval is above 0 '
        'and the difference is above %g%%.' % (len(base), args.cpu, args.cores, RESAMPLES, THRESHOLD_PERCENT),
        '',
        'Per fork, time: base %s; candidate %s ns/op.'
        % (' / '.join('%.1f' % t for t in base_time), ' / '.join('%.1f' % t for t in cand_time)),
        '',
        'Per fork, bytes: base %s; candidate %s B/op.'
        % (' / '.join('%d' % round(b) for _, b in base), ' / '.join('%d' % round(b) for _, b in cand)),
    ]
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
