# Re-running the experiment arms

The commands below are quoted verbatim from each arm's `OWNER` / `run_manifest.json` in the
shipped trees, not reconstructed.  They are cluster-scale: the eight arms together are
~7 million experiment rows across ~36k array tasks.

## `paper_val40_2026-11-12`


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/paper_val40_2026-11-12 leafem.experiment.runner_matrix manifests/paper_val40_gap149.txt 0 2 paper_val40_2026-11-12
```

## `qp_prevented_val40_2026-11-11`


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/qp_prevented_val40_2026-11-11 leafem.experiment.runner_matrix manifests/qp_ref_recovery.txt 209 225 qp_prevented_val40_2026-11-11
```

## `paper_val40_bwapp_2026-11-13`


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/paper_val40_bwapp_2026-11-13 leafem.experiment.runner_matrix /gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/_scratch/gap_paper.txt 2 14 paper_val40_bwapp_2026-11-13
```

## `qp_val40_bwapp_2026-11-13`


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/qp_val40_bwapp_2026-11-13 leafem.experiment.runner_matrix manifests/qp_bwapp_recovery.txt 185 225 qp_val40_bwapp_2026-11-13
```

## `msdysedy_paper_val40_full_2026-11-29`

```
owner: lead session (submitted directly after five delegated sessions exited before submitting)
runner: scripts.run_quapy023_arms  (refuses unless quapy==0.2.3; edy rides the kdey branch so
        multiclass cells are not dropped by the hdx branch's `if n_classes != 2: continue`)
interpreters: PYTHON_BIN=.venv-quapy023/bin/python, PYTHONPATH_EXTRA=$PWD/src:$PWD
quapy: 0.2.3  classes: method._threshold_optim.MS, re-exported as aggregative.MS and aggregative.MedianSweep, aggregative.DyS (HDy generalised by ternary
        search, NOT Bacani model selection), aggregative.EDy (alias aggregative.EnergyDistanceY, both verified importable; needs quadprog)
flags: --trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence
       --qe-min-calibration-support 5 --val-fraction 0.40 ; env LEAFEM_TREE_CRITERION=degeneracy
       LEAFEM_TREE_SUPPORT=5 LEAFEM_TAU=0.05 LEAFEM_N_BINS=10 LEAFEM_EM_ITERS=100
job arrays: 30304882 paper binary (1152 tasks x 100 units, ms dys edy; replaces 30304477, cancelled because a dead session's 9,954 locally-produced rows were sitting in the arm directory — moved to results/_scratch/local_probe_msdysedy_paper_2026-11-29)
            30304478 paper multiclass (102 tasks, edy only)
            30304785 qp binary (778 tasks, ms dys edy, LEAFEM_INCLUDE_QUAPY=1)
            30304786 qp multiclass (54 tasks, edy only, LEAFEM_INCLUDE_QUAPY=1)
sizing: cpu_short, 2 cpus/task, mem=16G, 12:00:00 (from cluster/run_units.slurm defaults;
        EDy peaked at 5.08 GiB on dota2 in the probe, so the 1000 MB used by some earlier
        templates would OOM the largest cells)
cost: ~571 core-hours is a FLOOR: it omits mini_boone, the costliest dataset. Measured live rate (72.8 rows/s over 304 tasks) implies ~1,100-1,200 core-hours
      total, paper binary alone ~1,050. EDy is only 3-8% above DyS per cell; peak RSS 3.59 GB on dota2, so the earlier 15-25 GB projection is void and 16G is ample
version comparability study at submission time: COMPLETE, see VERSION_SPLIT.md

Addendum from concurrent verification (f5a4eafb, 12:13-12:20 EST):
- n_leaves_retained equals the PUBLISHED arm's own leaf count for the same cell: 81,180/81,180 paper binary,
  685,440/685,440 qp binary. The own-tree exclusion therefore bites identically.
- env_hash differs from the canonical arms (83c63222db9724b7 vs 55181e9575e9251f) because it includes the
 
```


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/msdysedy_paper_val40_full_2026-11-29 scripts.run_quapy023_arms /gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/manifests/msdysedy_paper_val40_binary.txt 266 1152 msdysedy_paper_val40_full_2026-11-29
```

## `msdysedy_qp_val40_full_2026-11-29`

```
owner: lead session (submitted directly after five delegated sessions exited before submitting)
runner: scripts.run_quapy023_arms  (refuses unless quapy==0.2.3; edy rides the kdey branch so
        multiclass cells are not dropped by the hdx branch's `if n_classes != 2: continue`)
interpreters: PYTHON_BIN=.venv-quapy023/bin/python, PYTHONPATH_EXTRA=$PWD/src:$PWD
quapy: 0.2.3  classes: method._threshold_optim.MS, re-exported as aggregative.MS and aggregative.MedianSweep, aggregative.DyS (HDy generalised by ternary
        search, NOT Bacani model selection), aggregative.EDy (alias aggregative.EnergyDistanceY, both verified importable; needs quadprog)
flags: --trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence
       --qe-min-calibration-support 5 --val-fraction 0.40 ; env LEAFEM_TREE_CRITERION=degeneracy
       LEAFEM_TREE_SUPPORT=5 LEAFEM_TAU=0.05 LEAFEM_N_BINS=10 LEAFEM_EM_ITERS=100
job arrays: 30304477 paper binary (1152 tasks x 100 units, ms dys edy)
            30304478 paper multiclass (102 tasks, edy only)
            30304785 qp binary (778 tasks, ms dys edy, LEAFEM_INCLUDE_QUAPY=1)
            30304786 qp multiclass (54 tasks, edy only, LEAFEM_INCLUDE_QUAPY=1)
sizing: cpu_short, 2 cpus/task, mem=16G, 12:00:00 (from cluster/run_units.slurm defaults;
        EDy peaked at 5.08 GiB on dota2 in the probe, so the 1000 MB used by some earlier
        templates would OOM the largest cells)
cost: ~571 core-hours is a FLOOR: it omits mini_boone, the costliest dataset. Measured live rate (72.8 rows/s over 304 tasks) implies ~1,100-1,200 core-hours
      total, paper binary alone ~1,050. EDy is only 3-8% above DyS per cell; peak RSS 3.59 GB on dota2, so the earlier 15-25 GB projection is void and 16G is ample
version comparability study at submission time: COMPLETE, see VERSION_SPLIT.md

Addendum from concurrent verification (f5a4eafb, 12:13-12:20 EST):
- n_leaves_retained equals the PUBLISHED arm's own leaf count for the same cell: 81,180/81,180 paper binary,
  685,440/685,440 qp binary. The own-tree exclusion therefore bites identically.
- env_hash differs from the canonical arms (83c63222db9724b7 vs 55181e9575e9251f) because it includes the
  quapy version; numpy/scipy/sklearn/pandas are identical, so trees and posteriors are bit-comparable.
  Any downstream join that gates on env_hash equality must be relaxed deliberatel
```


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/msdysedy_qp_val40_full_2026-11-29 scripts.run_quapy023_arms /gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/manifests/msdysedy_qp_val40_binary.txt 697 778 msdysedy_qp_val40_full_2026-11-29
```

## `msdysedy_paper_mc_val40_full_2026-11-29`

```
owner: lead session (submitted directly after five delegated sessions exited before submitting)
runner: scripts.run_quapy023_arms  (refuses unless quapy==0.2.3; edy rides the kdey branch so
        multiclass cells are not dropped by the hdx branch's `if n_classes != 2: continue`)
interpreters: PYTHON_BIN=.venv-quapy023/bin/python, PYTHONPATH_EXTRA=$PWD/src:$PWD
quapy: 0.2.3  classes: method._threshold_optim.MS, re-exported as aggregative.MS and aggregative.MedianSweep, aggregative.DyS (HDy generalised by ternary
        search, NOT Bacani model selection), aggregative.EDy (alias aggregative.EnergyDistanceY, both verified importable; needs quadprog)
flags: --trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence
       --qe-min-calibration-support 5 --val-fraction 0.40 ; env LEAFEM_TREE_CRITERION=degeneracy
       LEAFEM_TREE_SUPPORT=5 LEAFEM_TAU=0.05 LEAFEM_N_BINS=10 LEAFEM_EM_ITERS=100
job arrays: 30304477 paper binary (1152 tasks x 100 units, ms dys edy)
            30304478 paper multiclass (102 tasks, edy only)
            30304785 qp binary (778 tasks, ms dys edy, LEAFEM_INCLUDE_QUAPY=1)
            30304786 qp multiclass (54 tasks, edy only, LEAFEM_INCLUDE_QUAPY=1)
sizing: cpu_short, 2 cpus/task, mem=16G, 12:00:00 (from cluster/run_units.slurm defaults;
        EDy peaked at 5.08 GiB on dota2 in the probe, so the 1000 MB used by some earlier
        templates would OOM the largest cells)
cost: ~571 core-hours is a FLOOR: it omits mini_boone, the costliest dataset. Measured live rate (72.8 rows/s over 304 tasks) implies ~1,100-1,200 core-hours
      total, paper binary alone ~1,050. EDy is only 3-8% above DyS per cell; peak RSS 3.59 GB on dota2, so the earlier 15-25 GB projection is void and 16G is ample
version comparability study at submission time: COMPLETE, see VERSION_SPLIT.md

Addendum from concurrent verification (f5a4eafb, 12:13-12:20 EST):
- n_leaves_retained equals the PUBLISHED arm's own leaf count for the same cell: 81,180/81,180 paper binary,
  685,440/685,440 qp binary. The own-tree exclusion therefore bites identically.
- env_hash differs from the canonical arms (83c63222db9724b7 vs 55181e9575e9251f) because it includes the
  quapy version; numpy/scipy/sklearn/pandas are identical, so trees and posteriors are bit-comparable.
  Any downstream join that gates on env_hash equality must be relaxed deliberatel
```


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/msdysedy_paper_mc_val40_full_2026-11-29 scripts.run_quapy023_arms /gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/manifests/msdysedy_paper_val40_multiclass.txt 57 102 msdysedy_paper_mc_val40_full_2026-11-29
```

## `msdysedy_qp_mc_val40_full_2026-11-29`

```
owner: lead session (submitted directly after five delegated sessions exited before submitting)
runner: scripts.run_quapy023_arms  (refuses unless quapy==0.2.3; edy rides the kdey branch so
        multiclass cells are not dropped by the hdx branch's `if n_classes != 2: continue`)
interpreters: PYTHON_BIN=.venv-quapy023/bin/python, PYTHONPATH_EXTRA=$PWD/src:$PWD
quapy: 0.2.3  classes: method._threshold_optim.MS, re-exported as aggregative.MS and aggregative.MedianSweep, aggregative.DyS (HDy generalised by ternary
        search, NOT Bacani model selection), aggregative.EDy (alias aggregative.EnergyDistanceY, both verified importable; needs quadprog)
flags: --trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence
       --qe-min-calibration-support 5 --val-fraction 0.40 ; env LEAFEM_TREE_CRITERION=degeneracy
       LEAFEM_TREE_SUPPORT=5 LEAFEM_TAU=0.05 LEAFEM_N_BINS=10 LEAFEM_EM_ITERS=100
job arrays: 30304477 paper binary (1152 tasks x 100 units, ms dys edy)
            30304478 paper multiclass (102 tasks, edy only)
            30304785 qp binary (778 tasks, ms dys edy, LEAFEM_INCLUDE_QUAPY=1)
            30304786 qp multiclass (54 tasks, edy only, LEAFEM_INCLUDE_QUAPY=1)
sizing: cpu_short, 2 cpus/task, mem=16G, 12:00:00 (from cluster/run_units.slurm defaults;
        EDy peaked at 5.08 GiB on dota2 in the probe, so the 1000 MB used by some earlier
        templates would OOM the largest cells)
cost: ~571 core-hours is a FLOOR: it omits mini_boone, the costliest dataset. Measured live rate (72.8 rows/s over 304 tasks) implies ~1,100-1,200 core-hours
      total, paper binary alone ~1,050. EDy is only 3-8% above DyS per cell; peak RSS 3.59 GB on dota2, so the earlier 15-25 GB projection is void and 16G is ample
version comparability study at submission time: COMPLETE, see VERSION_SPLIT.md

Addendum from concurrent verification (f5a4eafb, 12:13-12:20 EST):
- n_leaves_retained equals the PUBLISHED arm's own leaf count for the same cell: 81,180/81,180 paper binary,
  685,440/685,440 qp binary. The own-tree exclusion therefore bites identically.
- env_hash differs from the canonical arms (83c63222db9724b7 vs 55181e9575e9251f) because it includes the
  quapy version; numpy/scipy/sklearn/pandas are identical, so trees and posteriors are bit-comparable.
  Any downstream join that gates on env_hash equality must be relaxed deliberatel
```


`argv` recorded in run_manifest.json:

```
/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/msdysedy_qp_mc_val40_full_2026-11-29 scripts.run_quapy023_arms /gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/manifests/msdysedy_qp_val40_multiclass.txt 35 54 msdysedy_qp_mc_val40_full_2026-11-29
```

