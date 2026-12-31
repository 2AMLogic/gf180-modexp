| View | Setup slack | Setup violations | Register-to-register hold slack | Worst hold path |
|---|---|---|---|---|
| `tt_025C_3v30` | 22.6 ns | 0 | 0.58009 ns | `reg state[4]` to `reg done` |
| `ss_125C_3v00` | 5.4593 ns | 0 | 1.40869 ns | `reg state[4]` to `reg done` |
| `ss_n40C_3v00` | 16.4734 ns | 0 | 0.89999 ns | `reg state[4]` to `reg done` |
| `ff_125C_3v60` | 25.2453 ns | 0 | 0.42422 ns | `reg state[4]` to `reg done` |
| `ff_n40C_3v60` | 29.8716 ns | 0 | 0.22786 ns | `reg state[4]` to `reg done` |

| View | Quantity | Value | Port | Path |
|---|---|---|---|---|
| `tt_025C_3v30` | input setup | 3.520 ns | `start` | `start` to `reg mm_phase` |
| `tt_025C_3v30` | input hold | 1.271 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `tt_025C_3v30` | removal | 2.060 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `tt_025C_3v30` | recovery | -0.922 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `tt_025C_3v30` | clock to output latest | 2.765 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `tt_025C_3v30` | clock to output earliest | 1.719 ns | `done` | `reg done` to `done` |
| `ss_125C_3v00` | input setup | 6.880 ns | `start` | `start` to `reg mm_phase` |
| `ss_125C_3v00` | input hold | 2.150 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ss_125C_3v00` | removal | 3.727 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ss_125C_3v00` | recovery | -1.985 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ss_125C_3v00` | clock to output latest | 5.115 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ss_125C_3v00` | clock to output earliest | 3.549 ns | `done` | `reg done` to `done` |
| `ss_n40C_3v00` | input setup | 4.491 ns | `start` | `start` to `reg mm_phase` |
| `ss_n40C_3v00` | input hold | 1.649 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ss_n40C_3v00` | removal | 2.701 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ss_n40C_3v00` | recovery | -1.395 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ss_n40C_3v00` | clock to output latest | 3.673 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ss_n40C_3v00` | clock to output earliest | 2.461 ns | `done` | `reg done` to `done` |
| `ff_125C_3v60` | input setup | 3.142 ns | `start` | `start` to `reg mm_phase` |
| `ff_125C_3v60` | input hold | 1.103 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ff_125C_3v60` | removal | 1.746 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ff_125C_3v60` | recovery | -0.686 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ff_125C_3v60` | clock to output latest | 2.361 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ff_125C_3v60` | clock to output earliest | 1.381 ns | `done` | `reg done` to `done` |
| `ff_n40C_3v60` | input setup | 2.104 ns | `start` | `start` to `reg mm_phase` |
| `ff_n40C_3v60` | input hold | 0.884 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ff_n40C_3v60` | removal | 1.334 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ff_n40C_3v60` | recovery | -0.464 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ff_n40C_3v60` | clock to output latest | 1.756 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ff_n40C_3v60` | clock to output earliest | 0.931 ns | `done` | `reg done` to `done` |

R4: max removal 3.72669 ns (`ss_125C_3v00`) + max recovery -0.46397 ns (`ff_n40C_3v60`) = 3.26272 ns at a period of 40 ns. Release window: 36.73728 ns.
