#!/usr/bin/env python3
"""Check that the data-block-* metadata of a traceable block diagram forms a forest.

semantic-patterns.md section 8. Every element with data-block-id needs a non-blank id
that no other block has, a non-blank data-block-name, and, if it declares
data-block-parent, the id of another block in the file, with no cycles. Nothing here
looks at where a block is drawn.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # for runs under `python -I`
import chartcheck as cc

ID, PARENT, NAME = "data-block-id", "data-block-parent", "data-block-name"


def claims(page: cc.Page) -> bool:
    return True  # the pattern is optional, so a file without blocks is simply clean


def inspect(page: cc.Page, report: cc.Report) -> None:
    blocks = page.all(having=ID)
    seen: dict[str, list[cc.Tag]] = {}
    for block in blocks:
        seen.setdefault(block.get(ID), []).append(block)
    # A blank id can never be a parent, or a blank parent would quietly resolve to it.
    known = {ident for ident in seen if ident.strip()}

    for block in blocks:
        ident, parent = block.get(ID), block.get(PARENT)
        if ident not in known:
            report(block, f"a <{block.name}> block has a blank {ID}")
        if parent is not None and parent not in known:
            report(block, f'block "{ident}" declares {PARENT} "{parent}", but no block in this file has that id')
        if not block.get(NAME, "").strip():
            report(block, f'block "{ident}" has a missing or blank {NAME}')
    for ident, same in seen.items():
        if len(same) > 1:
            lines = ", ".join(str(block.line) for block in same)
            report(None, f'duplicate {ID} "{ident}" at lines {lines}')

    parents = {block.get(ID): block.get(PARENT) for block in blocks}
    looped: set[str] = set()
    for ident in parents:
        chain: list[str] = []
        while ident in known and ident not in chain and ident not in looped:
            chain.append(ident)
            ident = parents[ident]
        if ident in chain:
            loop = chain[chain.index(ident):]
            looped.update(loop)
            report(None, f"parent cycle: {' -> '.join([*loop, ident])}")


def main(argv: list[str]) -> int:
    # Any asset may carry blocks, not only the files named example-*.
    if "--all" in argv:
        argv = [a for a in argv if a != "--all"] + [str(p) for p in sorted(cc.EXAMPLES.glob("*.html"))]
    return cc.run("block-registry", claims, inspect, "block ids are unique, named and form a forest", argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
