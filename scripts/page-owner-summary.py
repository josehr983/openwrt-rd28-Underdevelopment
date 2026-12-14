#!/usr/bin/env python3
"""Summarise a /sys/kernel/debug/page_owner dump (RD28 r8 "pageowner" variant).

On the PC:
    ssh root@192.168.50.1 'cat /sys/kernel/debug/page_owner' | gzip > po-a.txt.gz
    python3 scripts/page-owner-summary.py po-a.txt.gz              # top stacks
    python3 scripts/page-owner-summary.py po-a.txt.gz po-b.txt.gz  # growth a -> b

Groups the pages that are still allocated by allocation stack and prints the
KiB each stack holds (pages x 4 KiB x 2^order). With two dumps it prints the
stacks that grew most between them, which is what a leak looks like.
"""
import collections
import gzip
import re
import sys

HEAD = re.compile(r"^Page allocated via order (\d+), mask (\S+)\(([^)]*)\)")
FRAMES = 8  # stack frames kept as the grouping key


def load(path):
    opener = gzip.open if path.endswith(".gz") else open
    kib = collections.Counter()
    block = []

    def flush():
        if not block:
            return
        m = HEAD.match(block[0])
        if m:
            order = int(m.group(1))
            frames = [l.strip() for l in block[2:] if l.strip() and not l.startswith("PFN")]
            frames = [re.sub(r"\+0x[0-9a-f]+/0x[0-9a-f]+", "", f) for f in frames]
            # drop the generic allocator frames so the caller shows
            frames = [f for f in frames if not re.match(
                r"(post_alloc_hook|get_page_from_freelist|__alloc_pages|__alloc_frozen_pages|"
                r"alloc_pages|__folio_alloc|prep_new_page|page_owner|set_page_owner|"
                r"__set_page_owner|alloc_pages_mpol|__get_free_pages)", f)]
            key = (m.group(3).split("|")[0], " <- ".join(frames[:FRAMES]))
            kib[key] += 4 << order
        block.clear()

    with opener(path, "rt", errors="replace") as f:
        for line in f:
            if line.startswith("Page allocated via"):
                flush()
            if line.strip() or block:
                block.append(line.rstrip("\n"))
        flush()
    return kib


def show(rows, title, n=30):
    print(f"=== {title}")
    for (gfp, stack), v in rows[:n]:
        print(f"{v:9d} KiB  {gfp:14s} {stack}")


a = load(sys.argv[1])
print(f"{sys.argv[1]}: {sum(a.values())} KiB tracked as allocated")
if len(sys.argv) < 3:
    show(a.most_common(), "largest allocation stacks")
else:
    b = load(sys.argv[2])
    print(f"{sys.argv[2]}: {sum(b.values())} KiB tracked as allocated")
    diff = collections.Counter({k: b[k] - a.get(k, 0) for k in b})
    show([kv for kv in diff.most_common() if kv[1] > 0], "growth (second - first)")
