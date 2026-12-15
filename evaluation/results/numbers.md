# Numbers of the evaluation

## default_start

798 runs, 38 complete scenarios

| strategy | median | mean | p90 | finished_trips |
|---|---|---|---|---|
| none | 2.0802 | 2.8094 | 4.6585 | 3110.3895 |
| ours | 1.9718 | 2.4797 | 3.7189 | 3621.2947 |
| reactive | 2.0016 | 2.6011 | 4.0681 | 3431.0105 |
| step | 2.1873 | 2.9588 | 4.9931 | 2964.2632 |

| difference in the median | average | standard error | lower in | p |
|---|---|---|---|---|
| ours - none | -0.1084 | 0.0075 | 38 of 38 | 0.0001 |
| ours - reactive | -0.0298 | 0.0038 | 35 of 38 | 0.0001 |
| ours - step | -0.2154 | 0.0093 | 38 of 38 | 0.0001 |
| step - none | +0.1070 | 0.0072 | 1 of 38 | 1.0000 |
| reactive - none | -0.0787 | 0.0068 | 38 of 38 | 0.0001 |
| ours - reactive, light | -0.0257 | 0.0042 | 10 of 11 | 0.0021 |
| ours - reactive, middle | -0.0317 | 0.0040 | 16 of 16 | 0.0021 |
| ours - reactive, heavy | -0.0310 | 0.0114 | 9 of 11 | 0.0342 |

## mistuned_start

799 runs, 39 complete scenarios

| strategy | median | mean | p90 | finished_trips |
|---|---|---|---|---|
| none | 2.6235 | 3.7722 | 7.0016 | 2358.8564 |
| ours | 1.9659 | 2.4720 | 3.7286 | 3675.2000 |
| reactive | 2.2154 | 2.8504 | 4.5408 | 3083.4410 |
| step | 2.1365 | 2.9758 | 5.1306 | 2920.3282 |

| difference in the median | average | standard error | lower in | p |
|---|---|---|---|---|
| ours - none | -0.6576 | 0.0193 | 39 of 39 | 0.0001 |
| ours - reactive | -0.2495 | 0.0093 | 39 of 39 | 0.0001 |
| ours - step | -0.1706 | 0.0085 | 39 of 39 | 0.0001 |
| step - none | -0.4870 | 0.0139 | 39 of 39 | 0.0001 |
| reactive - none | -0.4081 | 0.0252 | 39 of 39 | 0.0001 |
| ours - reactive, light | -0.3151 | 0.0085 | 12 of 12 | 0.0011 |
| ours - reactive, middle | -0.2277 | 0.0063 | 15 of 15 | 0.0021 |
| ours - reactive, heavy | -0.2112 | 0.0160 | 12 of 12 | 0.0033 |

## second_server

599 runs, 39 complete scenarios

| strategy | median | mean | p90 | finished_trips |
|---|---|---|---|---|
| none | 2.0794 | 2.7663 | 4.5875 | 3141.4154 |
| ours | 1.9705 | 2.4575 | 3.7172 | 3662.8615 |
| reactive | 2.0001 | 2.5664 | 4.0387 | 3489.6667 |

| difference in the median | average | standard error | lower in | p |
|---|---|---|---|---|
| ours - none | -0.1089 | 0.0089 | 39 of 39 | 0.0001 |
| ours - reactive | -0.0295 | 0.0042 | 37 of 39 | 0.0002 |
| reactive - none | -0.0793 | 0.0085 | 39 of 39 | 0.0001 |
| ours - reactive, light | -0.0247 | 0.0025 | 12 of 12 | 0.0033 |
| ours - reactive, middle | -0.0274 | 0.0057 | 15 of 16 | 0.0033 |
| ours - reactive, heavy | -0.0380 | 0.0121 | 10 of 11 | 0.0313 |

## middle_row

800 runs, 40 complete scenarios

| strategy | median | mean | p90 | finished_trips | route_requests |
|---|---|---|---|---|---|
| middle_only | 2.0644 | 2.6091 | 4.0441 | 3841.5750 | 69063.0750 |
| none | 2.1885 | 2.9973 | 5.2393 | 3230.8562 | 41819.8938 |
| ours | 2.0571 | 2.6323 | 4.1527 | 3842.6188 | 115846.7000 |
| ours_variant | 2.0614 | 2.5989 | 4.0124 | 3892.0500 | 115970.5000 |
| reactive | 2.0946 | 2.7568 | 4.5132 | 3582.0500 | 110979.3375 |

| difference in the median | average | standard error | lower in | p |
|---|---|---|---|---|
| ours - middle_only | -0.0074 | 0.0057 | 19 of 40 | 0.0952 |
| ours - none | -0.1314 | 0.0116 | 40 of 40 | 0.0001 |
| ours - ours_variant | -0.0043 | 0.0054 | 19 of 40 | 0.1930 |
| ours - reactive | -0.0375 | 0.0058 | 35 of 40 | 0.0001 |
| reactive - none | -0.0939 | 0.0096 | 40 of 40 | 0.0001 |
| ours - reactive, light | -0.0254 | 0.0045 | 9 of 10 | 0.0074 |
| ours - reactive, middle | -0.0378 | 0.0068 | 10 of 10 | 0.0033 |
| ours - reactive, heavy | -0.0434 | 0.0107 | 16 of 20 | 0.0001 |

## switching_test

480 runs, 40 complete scenarios

| strategy | median | mean | finished_trips |
|---|---|---|---|
| heavy_only | 1.9880 | 2.6093 | 3464.6750 |
| light_only | 1.9763 | 2.5297 | 3569.8667 |
| middle_only | 1.9787 | 2.5020 | 3639.6917 |
| ours | 1.9690 | 2.4971 | 3646.8167 |

| difference in the median | average | standard error | lower in | p |
|---|---|---|---|---|
| ours - heavy_only | -0.0190 | 0.0046 | 31 of 40 | 0.0005 |
| ours - light_only | -0.0073 | 0.0040 | 22 of 40 | 0.0794 |
| ours - middle_only | -0.0097 | 0.0061 | 24 of 40 | 0.0551 |
