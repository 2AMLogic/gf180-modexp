read_liberty /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/lib/gf180mcu_fd_sc_mcu9t5v0__tt_025C_3v30.lib
read_lef /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/techlef/gf180mcu_fd_sc_mcu9t5v0__nom.tlef
read_lef /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/lef/gf180mcu_fd_sc_mcu9t5v0.lef
read_verilog /tmp/modexp-par-clean-16/repo/flow/build/prelayout/synth-40ns/modexp_synth.v
link_design modexp
set_cmd_units -time ns -capacitance pF
set klt_root [get_ports -quiet clk]
if {[llength $klt_root] != 1 || ![string equal [get_full_name $klt_root] clk]} {
    error [format {cannot resolve clock port '%s'} clk]
}
create_clock -name clk -period 40.0 $klt_root
initialize_floorplan -utilization 35 -aspect_ratio 1 -core_space 4 -site GF018hv5v_green_sc9
make_tracks
tapcell -distance 15 -tapcell_master gf180mcu_fd_sc_mcu9t5v0__filltie -endcap_master gf180mcu_fd_sc_mcu9t5v0__endcap
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDD$} -power
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDPE$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDCE$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDP$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDC$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VNW$}
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSS$} -ground
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSSE$}
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSSC$}
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VPW$}
global_connect
set_voltage_domain -name {CORE} -power {VDD} -ground {VSS}
define_pdn_grid -name {grid} -voltage_domains {CORE} -pins {Metal5}
add_pdn_stripe -grid {grid} -layer {Metal1} -width {0.9} -pitch {5.04} -offset {0.0} -followpins
add_pdn_stripe -grid {grid} -layer {Metal4} -width {4.48} -spacing {0.56} -pitch {44.8} -offset {22.4}
add_pdn_stripe -grid {grid} -layer {Metal5} -width {4.48} -pitch {89.6} -offset {44.8}
add_pdn_connect -grid {grid} -layers {Metal1 Metal4} -max_columns {5} -ongrid {Metal2 Metal3 Metal4}
add_pdn_connect -grid {grid} -layers {Metal4 Metal5}
pdngen
report_worst_slack_metric -setup
report_tns_metric -setup
report_worst_slack_metric -hold
report_design_area_metrics
set klt_roots [dict create]
foreach clk [all_clocks] {dict set klt_roots [get_name $clk] $clk}
foreach port [list clk] {
    set clk [dict get $klt_roots $port]
    set key [binary encode hex [encoding convertto utf-8 $port]]
    utl::metric_float clock__period_ns__$key [get_property $clk period]
    utl::metric_integer clock__registers__$key [llength [all_registers -clock $clk]]
}
utl::metric_integer timing__unclocked__registers [expr {[llength [all_registers]] - [llength [all_registers -clock [all_clocks]]]}]
write_db /tmp/modexp-par-clean-16/repo/flow/build/par/run/modexp_floorplan.odb
