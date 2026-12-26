| View | Setup slack | Setup violations | Register-to-register hold slack | Worst hold path |
|---|---|---|---|---|
| `tt_025C_3v30` | 23.6901 ns | 0 | 0.92178 ns | `reg state[4]` to `reg done` |
| `ss_125C_3v00` | 7.38602 ns | 0 | 1.83844 ns | `reg state[4]` to `reg done` |
| `ss_n40C_3v00` | 17.8682 ns | 0 | 1.27984 ns | `reg state[4]` to `reg done` |
| `ff_125C_3v60` | 26.2017 ns | 0 | 0.74911 ns | `reg state[4]` to `reg done` |
| `ff_n40C_3v60` | 30.6069 ns | 0 | 0.53204 ns | `reg state[4]` to `reg done` |

| View | Quantity | Value | Port | Path |
|---|---|---|---|---|
| `tt_025C_3v30` | input setup | 3.021 ns | `start` | `start` to `reg mm_phase` |
| `tt_025C_3v30` | input hold | 0.949 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `tt_025C_3v30` | removal | 1.751 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `tt_025C_3v30` | recovery | -1.229 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `tt_025C_3v30` | clock to output latest | 2.396 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `tt_025C_3v30` | clock to output earliest | 2.072 ns | `done` | `reg done` to `done` |
| `ss_125C_3v00` | input setup | 6.142 ns | `start` | `start` to `reg mm_phase` |
| `ss_125C_3v00` | input hold | 1.763 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ss_125C_3v00` | removal | 3.367 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ss_125C_3v00` | recovery | -2.343 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ss_125C_3v00` | clock to output latest | 4.633 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ss_125C_3v00` | clock to output earliest | 3.999 ns | `done` | `reg done` to `done` |
| `ss_n40C_3v00` | input setup | 3.913 ns | `start` | `start` to `reg mm_phase` |
| `ss_n40C_3v00` | input hold | 1.302 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ss_n40C_3v00` | removal | 2.373 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ss_n40C_3v00` | recovery | -1.722 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ss_n40C_3v00` | clock to output latest | 3.260 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ss_n40C_3v00` | clock to output earliest | 2.854 ns | `done` | `reg done` to `done` |
| `ff_125C_3v60` | input setup | 2.677 ns | `start` | `start` to `reg mm_phase` |
| `ff_125C_3v60` | input hold | 0.793 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ff_125C_3v60` | removal | 1.447 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ff_125C_3v60` | recovery | -0.984 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ff_125C_3v60` | clock to output latest | 2.010 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ff_125C_3v60` | clock to output earliest | 1.717 ns | `done` | `reg done` to `done` |
| `ff_n40C_3v60` | input setup | 1.707 ns | `start` | `start` to `reg mm_phase` |
| `ff_n40C_3v60` | input hold | 0.590 ns | `exp_in[0]` | `exp_in[0]` to `reg exp_r[0]` |
| `ff_n40C_3v60` | removal | 1.048 ns | `rst_n` | `rst_n` to `reg mm_b[1]` |
| `ff_n40C_3v60` | recovery | -0.749 ns | `rst_n` | `rst_n` to `reg state[0]` |
| `ff_n40C_3v60` | clock to output latest | 1.434 ns | `result[10]` | `reg result[10]` to `result[10]` |
| `ff_n40C_3v60` | clock to output earliest | 1.244 ns | `done` | `reg done` to `done` |
