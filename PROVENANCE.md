# Where the results came from

Each arm is copied byte for byte from the working repository into the deposit tarball —
into the tarball only: the measurement rows are in no commit of this repository, and
`MANIFEST.raw.sha256` inside the archive is their checksum.  The fields below are read
out of the arm's own `run_manifest.json` and `OWNER` file at release-build time.

| arm | chunk files | failed-chunk records | git sha | env hash | created (UTC) | estimators in the first chunk |
|---|---|---|---|---|---|---|
| `paper_val40_2026-11-12` | 7,094 | 1,322 | `774e8bf954ec` | `55181e9575e9` | 2026-11-17 | acc,hdx,kdey,leaf_em,pacc,sld,sld_ts |
| `qp_prevented_val40_2026-11-11` | 4,072 | 2,270 | `852587fcd6ee` | `55181e9575e9` | 2026-11-18 | acc,hdx,kdey,leaf_em,pacc,sld,sld_ts |
| `paper_val40_bwapp_2026-11-13` | 6,664 | 1,238 | `b7dea2f28a46` | `55181e9575e9` | 2026-11-17 | kdey |
| `qp_val40_bwapp_2026-11-13` | 4,072 | 2,270 | `774e8bf954ec` | `55181e9575e9` | 2026-11-17 | kdey |
| `msdysedy_paper_val40_full_2026-11-29` | 5,757 | 1,151 | `c9675c7ab15a` | `83c63222db97` | 2026-11-30 | dys,edy,ms |
| `msdysedy_qp_val40_full_2026-11-29` | 3,890 | 778 | `c9675c7ab15a` | `83c63222db97` | 2026-11-29 | dys,edy,ms |
| `msdysedy_paper_mc_val40_full_2026-11-29` | 510 | 102 | `c9675c7ab15a` | `83c63222db97` | 2026-11-29 | edy |
| `msdysedy_qp_mc_val40_full_2026-11-29` | 270 | 54 | `c9675c7ab15a` | `83c63222db97` | 2026-11-29 | edy |

## Arms in the working repository that this release does not ship

They are listed so a reader can tell that the omission is a decision, not an accident.

- `L4_full_2026-10-16` — 1469 MB, exploratory or superseded; no presented number reads it
- `_interactive` — 0 MB, exploratory or superseded; no presented number reads it
- `dysbinsel_val40_paper_2026-11-29_paper_gini+qcqb+qeb_2026-11-29` — 55 MB, exploratory or superseded; no presented number reads it
- `dysbinsel_val40_qp_2026-11-29_qp_gini+qcqb+qeb_2026-11-29` — 49 MB, exploratory or superseded; no presented number reads it
- `pilot_qe_2026-11-10` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_both_2026-11-10` — 788 MB, exploratory or superseded; no presented number reads it
- `qe_calsupport_probe` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_probe_both` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_probe_s5_only` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_probe_w_only` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_sonly_2026-11-10` — 619 MB, exploratory or superseded; no presented number reads it
- `qe_weight_probe` — 0 MB, exploratory or superseded; no presented number reads it
- `qe_wonly_2026-11-10` — 791 MB, exploratory or superseded; no presented number reads it
- `qp_flagoff_parity_2026-11-11` — 1 MB, exploratory or superseded; no presented number reads it
- `qp_new_2026-11-03` — 776 MB, exploratory or superseded; no presented number reads it
- `qp_prevented_2026-11-11` — 218 MB, exploratory or superseded; no presented number reads it
- `qp_probe_val025_2026-11-11` — 1 MB, exploratory or superseded; no presented number reads it
- `qp_probe_val040_2026-11-11` — 1 MB, exploratory or superseded; no presented number reads it
- `slices` — 29 MB, exploratory or superseded; no presented number reads it
- `variant_s1_2026-11-06` — 309 MB, exploratory or superseded; no presented number reads it
- `variant_s5_2026-11-06` — 311 MB, exploratory or superseded; no presented number reads it
- `vp_off` — 0 MB, exploratory or superseded; no presented number reads it
- `vp_on` — 0 MB, exploratory or superseded; no presented number reads it
- `vp_sup5` — 0 MB, exploratory or superseded; no presented number reads it
