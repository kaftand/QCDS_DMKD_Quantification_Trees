# quapy 0.2.0 -> 0.2.3 drift gate vs the STORED arm cells (2026-11-29)

> **Where this report lives now.**  It ships in this deposit at `results/provenance/quapy023_driftgate_2026-11-29/driftgate_report.md`; the four QuaPy-0.2.3 arms' `results/raw/*/VERSION_SPLIT.md` cite it by the working path it had where they were written, and README.md, "Getting the measurements", explains that mismatch.  The tables below are the gate's own output, unchanged -- no figure in this file needed rewriting, and none was changed.

## coverage (a cell that raises in one toolchain is a coverage change, not a value change)

 leg  stored_cells  recomputed_cells  joined_cells  stored_not_recomputed  recomputed_not_stored
 020       4293927             58118         58118                4235809                      0
 023       4293927             58118         58118                4235809                      0
020x       4293927             20342         20342                4273585                      0
023x       4293927             20090         20090                4273837                      0

## leg 020 — quapy 0.2.0 on .venv (the arms' interpreter)

registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred  max_d_AE  mean_d_AE  max_d_RAE  mean_d_RAE  max_d_NKLD  mean_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source    worst_cell
   paper       acc   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4464           4464            4464              4464    avila/gini
   paper       hdx   2976        40              2976               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           2976           2976            2976              2976    avila/gini
   paper      kdey   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4464           4464            4464              4464    avila/gini
   paper   leaf_em   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4464           4464            4464              4464    avila/gini
   paper      pacc   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4464           4464            4464              4464    avila/gini
   paper       sld   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4464           4464            4464              4464    avila/gini
   paper    sld_ts   4453        57              4453               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4453           4453            4453              4453    avila/gini
      qp       acc   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4224           4224            4224              4224 qp_cmc_2/gini
      qp       hdx   3060        27              3060               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           3060           3060            3060              3060 qp_cmc_2/gini
      qp      kdey   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4224           4224            4224              4224 qp_cmc_2/gini
      qp   leaf_em   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4224           4224            4224              4224 qp_cmc_2/gini
      qp      pacc   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4224           4224            4224              4224 qp_cmc_2/gini
      qp       sld   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4224           4224            4224              4224 qp_cmc_2/gini
      qp    sld_ts   4189        36              4189               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           4189           4189            4189              4189 qp_cmc_2/gini

## leg 020x — quapy 0.2.3 (shadow copy) on .venv (the arms' interpreter)

registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred     max_d_AE    mean_d_AE    max_d_RAE   mean_d_RAE   max_d_NKLD  mean_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source              worst_cell
   paper       acc   1548        49              1545           99.806202    0.000009 7.105943e-09 6.632021e-06 5.371133e-09 1.144166e-05 8.305827e-09 3.920399e-06 2.831456e-09            393           1548            1548              1548              yeast/gini
   paper       hdx   1002        34                72            7.185629    0.009596 3.143546e-03 1.919192e-02 6.275386e-03 2.109091e-02 4.927169e-03 9.162338e-03 4.617069e-04             72           1002            1002              1002     diamonds_binary/qeb
   paper      kdey   1548        49              1352           87.338501    0.058104 9.505297e-05 8.158734e-02 1.331777e-04 8.500012e-02 1.253468e-04 2.609246e-03 5.152724e-06             64           1548            1548              1548          occupancy/qcqb
   paper   leaf_em   1548        49              1548          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1548           1548            1548              1548              adult/gini
   paper      pacc   1548        49              1546           99.870801    0.000014 9.689922e-09 1.607346e-05 1.116096e-08 1.245915e-05 8.751572e-09 8.198156e-06 5.520460e-09            107           1548            1548              1548     news_popularity/qeb
   paper       sld   1548        49              1548          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1548           1548            1548              1548              adult/gini
   paper    sld_ts   1547        49              1547          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1547           1547            1547              1547              adult/gini
      qp       acc   1488        35              1487           99.932796    0.000001 6.720430e-10 2.507102e-07 9.066420e-10 1.644751e-07 7.544354e-10 7.368564e-08 2.882334e-10            581           1488            1488              1488 qp_academic_success/qeb
      qp       hdx   1140        27               274           24.035088    0.009798 2.812991e-03 1.959596e-02 5.606135e-03 2.327273e-02 4.806641e-03 1.060692e-02 7.769807e-04            274           1140            1140              1140           qp_ctg_2/qcqb
      qp      kdey   1488        35              1354           90.994624    0.000067 6.559140e-07 1.328900e-04 1.112571e-06 1.384197e-04 9.767211e-07 7.385046e-05 2.977781e-07            220           1488            1488              1488              qp_mhr/qeb
      qp   leaf_em   1488        35              1488          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1488           1488            1488              1488           qp_cmc_2/gini
      qp      pacc   1488        35              1486           99.865591    0.000001 1.344086e-09 6.454170e-07 1.662891e-09 4.998281e-07 1.234834e-09 2.769023e-07 4.955650e-10            262           1488            1488              1488              qp_hcv/qeb
      qp       sld   1488        35              1488          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1488           1488            1488              1488           qp_cmc_2/gini
      qp    sld_ts   1473        35              1473          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1473           1473            1473              1473           qp_cmc_2/gini

## leg 023 — quapy 0.2.3 on .venv-quapy023

registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred     max_d_AE    mean_d_AE    max_d_RAE   mean_d_RAE   max_d_NKLD  mean_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source              worst_cell
   paper       acc   4464        57              4457           99.843190    0.000009 3.808244e-09 6.632021e-06 4.446385e-09 1.144166e-05 5.086859e-09 3.920399e-06 1.551419e-09           1127           4464            4464              4464              yeast/gini
   paper       hdx   2976        40               198            6.653226    0.010000 2.998082e-03 2.000000e-02 5.986344e-03 2.279500e-02 4.799846e-03 1.078297e-02 5.030660e-04            198           2976            2976              2976    student_alcohol/qcqb
   paper      kdey   4464        57              3884           87.007168    0.061299 5.302800e-05 8.158734e-02 7.528296e-05 8.500012e-02 7.390091e-05 2.609246e-03 2.857825e-06            208           4464            4464              4464           occupancy/qeb
   paper   leaf_em   4464        57              4464          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4464           4464            4464              4464              avila/gini
   paper      pacc   4464        57              4453           99.753584    0.000058 1.814516e-08 4.693329e-05 1.587816e-08 3.256687e-05 1.178361e-08 8.198156e-06 3.695290e-09            351           4464            4464              4464    news_popularity/gini
   paper       sld   4464        57              4464          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4464           4464            4464              4464              avila/gini
   paper    sld_ts   4453        57              4453          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4453           4453            4453              4453              avila/gini
      qp       acc   4224        36              4215           99.786932    0.000001 2.130682e-09 7.263419e-07 1.357376e-09 7.062431e-07 1.043872e-09 2.873979e-07 4.031005e-10           1525           4224            4224              4224 qp_academic_success/qeb
      qp       hdx   3060        27               671           21.928105    0.009798 2.698962e-03 1.959596e-02 5.380882e-03 2.327273e-02 4.727332e-03 1.060692e-02 7.233486e-04            671           3060            3060              3060          qp_wine_1/gini
      qp      kdey   4224        36              3792           89.772727    0.000217 9.346591e-07 4.061978e-04 1.428321e-06 3.816451e-04 1.259858e-06 2.578445e-04 4.131798e-07            496           4224            4224              4224        qp_phishing/gini
      qp   leaf_em   4224        36              4224          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4224           4224            4224              4224           qp_cmc_2/gini
      qp      pacc   4224        36              4216           99.810606    0.000001 1.893939e-09 9.013757e-07 2.369769e-09 6.200495e-07 1.716981e-09 2.769023e-07 6.081181e-10            654           4224            4224              4224              qp_hcv/qeb
      qp       sld   4224        36              4224          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4224           4224            4224              4224           qp_cmc_2/gini
      qp    sld_ts   4189        36              4189          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4189           4189            4189              4189           qp_cmc_2/gini

## leg 023x — quapy 0.2.0 (shadow copy) on .venv-quapy023

registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred  max_d_AE  mean_d_AE  max_d_RAE  mean_d_RAE  max_d_NKLD  mean_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source    worst_cell
   paper       acc   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1512           1512            1512              1512    adult/gini
   paper       hdx    966        32               966               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0            966            966             966               966    adult/gini
   paper      kdey   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1512           1512            1512              1512    adult/gini
   paper   leaf_em   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1512           1512            1512              1512    adult/gini
   paper      pacc   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1512           1512            1512              1512    adult/gini
   paper       sld   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1512           1512            1512              1512    adult/gini
   paper    sld_ts   1511        47              1511               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1511           1511            1511              1511    adult/gini
      qp       acc   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1488           1488            1488              1488 qp_cmc_2/gini
      qp       hdx   1140        27              1140               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1140           1140            1140              1140 qp_cmc_2/gini
      qp      kdey   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1488           1488            1488              1488 qp_cmc_2/gini
      qp   leaf_em   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1488           1488            1488              1488 qp_cmc_2/gini
      qp      pacc   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1488           1488            1488              1488 qp_cmc_2/gini
      qp       sld   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1488           1488            1488              1488 qp_cmc_2/gini
      qp    sld_ts   1473        35              1473               100.0         0.0          0.0       0.0        0.0        0.0         0.0         0.0          0.0           1473           1473            1473              1473 qp_cmc_2/gini

## worst cells per estimator (any leg)

 leg registry           dataset tree estimator                          pred_str_a                          pred_str_b  d_pred_max     d_AE
 023    paper         occupancy  qeb      kdey                   0.938213;0.061787                   0.999512;0.000488    0.061299 0.075449
020x    paper         occupancy  qeb      kdey                   0.999511;0.000489                   0.941407;0.058593    0.058104 0.081587
020x    paper         occupancy qcqb      kdey                   0.999511;0.000489                   0.941407;0.058593    0.058104 0.081587
 023    paper   student_alcohol qcqb       hdx                   0.990000;0.010000                   1.000000;0.000000    0.010000 0.020000
 023    paper   student_alcohol  qeb       hdx                   0.990000;0.010000                   1.000000;0.000000    0.010000 0.020000
 023    paper      yeast_binary qcqb       hdx                   0.970000;0.030000                   0.979798;0.020202    0.009798 0.019596
 023    paper   news_popularity gini      pacc 0.367848;0.098519;0.319721;0.213912 0.367846;0.098484;0.319779;0.213891    0.000058 0.000047
 023    paper   news_popularity  qeb      pacc 0.532040;0.049586;0.190777;0.227596 0.532048;0.049572;0.190789;0.227591    0.000014 0.000016
020x    paper   news_popularity  qeb      pacc 0.532040;0.049586;0.190777;0.227596 0.532048;0.049572;0.190789;0.227591    0.000014 0.000016
020x    paper             yeast gini       acc 0.064519;0.161288;0.064518;0.709674 0.064511;0.161297;0.064513;0.709679    0.000009 0.000007
 023    paper             yeast gini       acc 0.064519;0.161288;0.064518;0.709674 0.064511;0.161297;0.064513;0.709679    0.000009 0.000007
 023    paper turk_student_eval  qeb       acc          0.000001;0.374158;0.625841          0.000000;0.374161;0.625839    0.000003 0.000005
 023       qp      qp_balance_1 qcqb   leaf_em                   0.448593;0.551407                   0.448593;0.551407    0.000000 0.000000
 023       qp          qp_sonar qcqb   leaf_em                   0.739673;0.260327                   0.739673;0.260327    0.000000 0.000000
 023       qp          qp_sonar gini   leaf_em                   0.611784;0.388216                   0.611784;0.388216    0.000000 0.000000
 023       qp          qp_sonar  qeb       sld                   0.647557;0.352443                   0.647557;0.352443    0.000000 0.000000
 023       qp          qp_sonar  qeb    sld_ts                   0.904440;0.095560                   0.904440;0.095560    0.000000 0.000000
 023       qp    qp_waveform_v1  qeb       sld          0.347164;0.304570;0.348265          0.347164;0.304570;0.348265    0.000000 0.000000
 023       qp      qp_balance_1 gini    sld_ts                   0.756624;0.243376                   0.756624;0.243376    0.000000 0.000000
 023       qp    qp_waveform_v1  qeb    sld_ts          0.580187;0.152734;0.267079          0.580187;0.152734;0.267079    0.000000 0.000000
 023       qp          qp_sonar qcqb       sld                   0.664517;0.335483                   0.664517;0.335483    0.000000 0.000000
