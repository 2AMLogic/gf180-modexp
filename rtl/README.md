# rtl

Verilog sources.

`modexp.v` is the modular-exponentiation core. It is a byte-for-byte copy of
`rtl/modexp.v` in
[`sky130-modexp`](https://github.com/2AMLogic/sky130-modexp), pinned by commit
and sha256 in [`reuse.lock.json`](../reuse.lock.json). It is one module with no
cell instances, include directives or memory files, so nothing in it depends on
a process.

**Do not edit `modexp.v` here.** `verification/check_reuse_lock.py` fails on any
change to it. Fix the core in `sky130-modexp`, then bump the pin. Logic that is
specific to GF180 goes in a separate wrapper file.

## Bump the pin

The RTL and the harness files share one pinned commit, because the mutant checks
are anchored to lines of the RTL.

1. Copy every file listed in `reuse.lock.json` from the new `sky130-modexp`
   commit. Reapply the local changes to the entries marked `diverged`
   ([what they are](../verification/README.md#files-taken-from-sky130-modexp)).
2. Set `commit`, and set `sha256` (the upstream file) and `local_sha256` (the
   file here) for every entry.
3. Run `npm run check:ci`.

The pin check does not contact GitHub. To compare the RTL with its source:

```bash
commit=$(python3 -c 'import json; print(json.load(open("reuse.lock.json"))["imports"][0]["commit"])')
curl -fsSL "https://raw.githubusercontent.com/2AMLogic/sky130-modexp/$commit/rtl/modexp.v" | cmp - rtl/modexp.v
```
