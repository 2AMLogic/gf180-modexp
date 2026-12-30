set sta_preset_clear_arcs_enabled 1
read_lef /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/techlef/gf180mcu_fd_sc_mcu9t5v0__nom.tlef
read_lef /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/lef/gf180mcu_fd_sc_mcu9t5v0.lef
read_def /home/ubuntu/GitHub/gf180-modexp/.loom/worktrees/issue-33/verification/records/place-and-route/artifacts/20261225-121815-f3160b0/modexp.def
read_liberty /home/ubuntu/.ciel/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu9t5v0/lib/gf180mcu_fd_sc_mcu9t5v0__ss_125C_3v00.lib
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period 40.0 [get_ports clk]
set_propagated_clock [get_clocks clk]
set klt_clock_port [get_ports clk]
set klt_non_clock_inputs [lsearch -inline -all -not -exact [all_inputs] $klt_clock_port]
set_input_delay 0.0 -clock clk $klt_non_clock_inputs
set_output_delay 0.0 -clock clk [all_outputs]
set klt_spef_nets [list {VDD} {VSS} {_0000_} {_0001_} {_0002_} {_0003_} {_0004_} {_0005_} {_0006_} {_0007_} {_0008_} {_0009_} {_0010_} {_0011_} {_0012_} {_0013_} {_0014_} {_0015_} {_0016_} {_0017_} {_0018_} {_0019_} {_0020_} {_0021_} {_0022_} {_0023_} {_0024_} {_0025_} {_0026_} {_0027_} {_0028_} {_0029_} {_0030_} {_0031_} {_0032_} {_0033_} {_0034_} {_0035_} {_0036_} {_0037_} {_0038_} {_0039_} {_0040_} {_0041_} {_0042_} {_0043_} {_0044_} {_0045_} {_0046_} {_0047_} {_0048_} {_0049_} {_0050_} {_0051_} {_0052_} {_0053_} {_0054_} {_0055_} {_0056_} {_0057_} {_0058_} {_0059_} {_0060_} {_0061_} {_0062_} {_0063_} {_0064_} {_0065_} {_0066_} {_0067_} {_0068_} {_0069_} {_0070_} {_0071_} {_0072_} {_0073_} {_0074_} {_0075_} {_0076_} {_0077_} {_0078_} {_0079_} {_0080_} {_0081_} {_0082_} {_0083_} {_0084_} {_0085_} {_0086_} {_0087_} {_0088_} {_0089_} {_0090_} {_0091_} {_0092_} {_0093_} {_0094_} {_0095_} {_0096_} {_0097_} {_0098_} {_0099_} {_0100_} {_0101_} {_0102_} {_0103_} {_0104_} {_0105_} {_0106_} {_0107_} {_0108_} {_0109_} {_0110_} {_0111_} {_0112_} {_0113_} {_0114_} {_0115_} {_0116_} {_0117_} {_0118_} {_0119_} {_0120_} {_0121_} {_0122_} {_0123_} {_0124_} {_0125_} {_0126_} {_0127_} {_0128_} {_0129_} {_0130_} {_0131_} {_0132_} {_0134_} {_0135_} {_0136_} {_0139_} {_0140_} {_0142_} {_0143_} {_0144_} {_0145_} {_0146_} {_0148_} {_0149_} {_0150_} {_0152_} {_0153_} {_0155_} {_0156_} {_0157_} {_0158_} {_0159_} {_0160_} {_0161_} {_0162_} {_0163_} {_0164_} {_0165_} {_0166_} {_0167_} {_0168_} {_0169_} {_0174_} {_0175_} {_0176_} {_0177_} {_0178_} {_0179_} {_0180_} {_0181_} {_0182_} {_0183_} {_0184_} {_0185_} {_0186_} {_0187_} {_0188_} {_0189_} {_0190_} {_0191_} {_0192_} {_0193_} {_0194_} {_0195_} {_0196_} {_0197_} {_0198_} {_0199_} {_0200_} {_0201_} {_0202_} {_0203_} {_0204_} {_0205_} {_0206_} {_0207_} {_0208_} {_0209_} {_0210_} {_0211_} {_0212_} {_0213_} {_0214_} {_0215_} {_0216_} {_0217_} {_0218_} {_0219_} {_0220_} {_0221_} {_0222_} {_0223_} {_0224_} {_0225_} {_0226_} {_0227_} {_0228_} {_0229_} {_0230_} {_0231_} {_0232_} {_0233_} {_0234_} {_0235_} {_0236_} {_0237_} {_0238_} {_0239_} {_0240_} {_0241_} {_0242_} {_0243_} {_0244_} {_0245_} {_0246_} {_0247_} {_0248_} {_0249_} {_0250_} {_0251_} {_0252_} {_0253_} {_0254_} {_0255_} {_0256_} {_0257_} {_0258_} {_0259_} {_0260_} {_0261_} {_0262_} {_0263_} {_0264_} {_0265_} {_0266_} {_0267_} {_0268_} {_0269_} {_0270_} {_0271_} {_0272_} {_0273_} {_0274_} {_0275_} {_0276_} {_0277_} {_0278_} {_0279_} {_0280_} {_0281_} {_0282_} {_0283_} {_0284_} {_0285_} {_0286_} {_0287_} {_0288_} {_0289_} {_0290_} {_0291_} {_0292_} {_0293_} {_0294_} {_0295_} {_0296_} {_0297_} {_0298_} {_0299_} {_0300_} {_0301_} {_0302_} {_0303_} {_0304_} {_0305_} {_0306_} {_0307_} {_0308_} {_0309_} {_0310_} {_0311_} {_0312_} {_0314_} {_0315_} {_0316_} {_0317_} {_0318_} {_0319_} {_0320_} {_0321_} {_0322_} {_0323_} {_0324_} {_0325_} {_0326_} {_0327_} {_0328_} {_0329_} {_0330_} {_0331_} {_0332_} {_0333_} {_0334_} {_0335_} {_0336_} {_0337_} {_0338_} {_0339_} {_0340_} {_0341_} {_0342_} {_0343_} {_0344_} {_0345_} {_0346_} {_0347_} {_0348_} {_0349_} {_0350_} {_0351_} {_0352_} {_0353_} {_0354_} {_0355_} {_0356_} {_0357_} {_0358_} {_0359_} {_0360_} {_0361_} {_0362_} {_0364_} {_0365_} {_0366_} {_0367_} {_0369_} {_0370_} {_0371_} {_0372_} {_0374_} {_0375_} {_0377_} {_0378_} {_0379_} {_0380_} {_0381_} {_0382_} {_0384_} {_0385_} {_0386_} {_0387_} {_0388_} {_0389_} {_0390_} {_0391_} {_0392_} {_0393_} {_0394_} {_0395_} {_0396_} {_0397_} {_0398_} {_0399_} {_0400_} {_0401_} {_0402_} {_0403_} {_0404_} {_0405_} {_0406_} {_0407_} {_0408_} {_0409_} {_0410_} {_0411_} {_0412_} {_0413_} {_0414_} {_0415_} {_0416_} {_0417_} {_0418_} {_0419_} {_0420_} {_0421_} {_0422_} {_0423_} {_0424_} {_0425_} {_0426_} {_0427_} {_0428_} {_0429_} {_0430_} {_0431_} {_0432_} {_0433_} {_0434_} {_0436_} {_0437_} {_0438_} {_0439_} {_0440_} {_0441_} {_0442_} {_0443_} {_0444_} {_0445_} {_0446_} {_0447_} {_0448_} {_0449_} {_0450_} {_0451_} {_0452_} {_0453_} {_0454_} {_0455_} {_0456_} {_0457_} {_0458_} {_0459_} {_0460_} {_0461_} {_0462_} {_0463_} {_0464_} {_0465_} {_0466_} {_0467_} {_0468_} {_0469_} {_0470_} {_0471_} {_0472_} {_0473_} {_0474_} {_0475_} {_0476_} {_0477_} {_0479_} {_0481_} {_0482_} {_0483_} {_0484_} {_0485_} {_0486_} {_0487_} {_0488_} {_0489_} {_0490_} {_0491_} {_0492_} {_0493_} {_0494_} {_0495_} {_0496_} {_0497_} {_0498_} {_0499_} {_0501_} {_0503_} {_0504_} {_0506_} {_0507_} {_0508_} {_0511_} {_0512_} {_0513_} {_0514_} {_0515_} {_0516_} {_0517_} {_0518_} {_0519_} {_0520_} {_0521_} {_0522_} {_0523_} {_0524_} {_0525_} {_0526_} {_0527_} {_0528_} {_0529_} {_0530_} {_0531_} {_0532_} {_0533_} {_0534_} {_0535_} {_0536_} {_0537_} {_0538_} {_0539_} {_0540_} {_0541_} {_0542_} {_0543_} {_0544_} {_0545_} {_0546_} {_0547_} {_0548_} {_0549_} {_0550_} {_0551_} {_0552_} {_0553_} {_0554_} {_0555_} {_0556_} {_0557_} {_0558_} {_0559_} {_0560_} {_0561_} {_0562_} {_0563_} {_0564_} {_0565_} {_0566_} {_0567_} {_0568_} {_0569_} {_0570_} {_0571_} {_0572_} {_0573_} {_0574_} {_0575_} {_0576_} {_0577_} {base_in[0]} {base_in[10]} {base_in[11]} {base_in[12]} {base_in[13]} {base_in[14]} {base_in[15]} {base_in[1]} {base_in[2]} {base_in[3]} {base_in[4]} {base_in[5]} {base_in[6]} {base_in[7]} {base_in[8]} {base_in[9]} {base_r[0]} {base_r[10]} {base_r[11]} {base_r[12]} {base_r[13]} {base_r[14]} {base_r[15]} {base_r[1]} {base_r[2]} {base_r[3]} {base_r[4]} {base_r[5]} {base_r[6]} {base_r[7]} {base_r[8]} {base_r[9]} {clk} {clknet_0_clk} {clknet_4_0_0_clk} {clknet_4_10_0_clk} {clknet_4_11_0_clk} {clknet_4_12_0_clk} {clknet_4_13_0_clk} {clknet_4_14_0_clk} {clknet_4_15_0_clk} {clknet_4_1_0_clk} {clknet_4_2_0_clk} {clknet_4_3_0_clk} {clknet_4_4_0_clk} {clknet_4_5_0_clk} {clknet_4_6_0_clk} {clknet_4_7_0_clk} {clknet_4_8_0_clk} {clknet_4_9_0_clk} {done} {exp_in[0]} {exp_in[10]} {exp_in[11]} {exp_in[12]} {exp_in[13]} {exp_in[14]} {exp_in[15]} {exp_in[1]} {exp_in[2]} {exp_in[3]} {exp_in[4]} {exp_in[5]} {exp_in[6]} {exp_in[7]} {exp_in[8]} {exp_in[9]} {exp_r[0]} {exp_r[10]} {exp_r[11]} {exp_r[12]} {exp_r[13]} {exp_r[14]} {exp_r[15]} {exp_r[1]} {exp_r[2]} {exp_r[3]} {exp_r[4]} {exp_r[5]} {exp_r[6]} {exp_r[7]} {exp_r[8]} {exp_r[9]} {j[0]} {j[1]} {j[2]} {j[3]} {j[4]} {mm_a[0]} {mm_a[10]} {mm_a[11]} {mm_a[12]} {mm_a[13]} {mm_a[14]} {mm_a[15]} {mm_a[1]} {mm_a[2]} {mm_a[3]} {mm_a[4]} {mm_a[5]} {mm_a[6]} {mm_a[7]} {mm_a[8]} {mm_a[9]} {mm_b[0]} {mm_b[10]} {mm_b[11]} {mm_b[12]} {mm_b[13]} {mm_b[14]} {mm_b[15]} {mm_b[1]} {mm_b[2]} {mm_b[3]} {mm_b[4]} {mm_b[5]} {mm_b[6]} {mm_b[7]} {mm_b[8]} {mm_b[9]} {mm_p[0]} {mm_p[10]} {mm_p[11]} {mm_p[12]} {mm_p[13]} {mm_p[14]} {mm_p[15]} {mm_p[1]} {mm_p[2]} {mm_p[3]} {mm_p[4]} {mm_p[5]} {mm_p[6]} {mm_p[7]} {mm_p[8]} {mm_p[9]} {mm_phase} {mod_in[0]} {mod_in[10]} {mod_in[11]} {mod_in[12]} {mod_in[13]} {mod_in[14]} {mod_in[15]} {mod_in[1]} {mod_in[2]} {mod_in[3]} {mod_in[4]} {mod_in[5]} {mod_in[6]} {mod_in[7]} {mod_in[8]} {mod_in[9]} {mod_r[0]} {mod_r[10]} {mod_r[11]} {mod_r[12]} {mod_r[13]} {mod_r[14]} {mod_r[15]} {mod_r[1]} {mod_r[2]} {mod_r[3]} {mod_r[4]} {mod_r[5]} {mod_r[6]} {mod_r[7]} {mod_r[8]} {mod_r[9]} {net3} {net4} {net5} {net6} {outer[0]} {outer[1]} {outer[2]} {outer[3]} {outer[4]} {result[0]} {result[10]} {result[11]} {result[12]} {result[13]} {result[14]} {result[15]} {result[1]} {result[2]} {result[3]} {result[4]} {result[5]} {result[6]} {result[7]} {result[8]} {result[9]} {rst_n} {start} {state[0]} {state[1]} {state[2]} {state[3]} {state[4]} {state[5]}]
set klt_spef_annotated 0
foreach klt_spef_net $klt_spef_nets {
    set klt_spef_have($klt_spef_net) 1
    if {[llength [get_nets -quiet $klt_spef_net]] > 0} {
        incr klt_spef_annotated
    }
}
set klt_design_total 0
set klt_design_annotated 0
set klt_design_missing {}
set klt_design_missing_limit 20
foreach klt_design_net [get_nets -quiet *] {
    if {![catch {
        set klt_pins [get_pins -quiet -of_objects $klt_design_net]
        expr {(([llength $klt_pins] == 0
                && [[sta::sta_to_db_net $klt_design_net] getTermCount] == 0)
            || ([llength $klt_pins] == 1
            && [get_property [lindex $klt_pins 0] direction] eq "output"))
            && [llength [get_ports -quiet -of_objects $klt_design_net]] == 0}
    } klt_no_load] && $klt_no_load} {continue}
    incr klt_design_total
    if {[info exists klt_spef_have([get_full_name $klt_design_net])]} {
        incr klt_design_annotated
    } elseif {[llength $klt_design_missing] < $klt_design_missing_limit} {
        lappend klt_design_missing [get_full_name $klt_design_net]
    }
}
puts "===KLT_STA_SPEF_NET_CHECK_BEGIN==="
puts "$klt_spef_annotated [llength $klt_spef_nets]"
puts "$klt_design_annotated $klt_design_total"
puts "===KLT_STA_SPEF_NET_CHECK_END==="
puts "===KLT_STA_SPEF_MISSING_NETS_BEGIN==="
foreach klt_missing_net $klt_design_missing {
    puts $klt_missing_net
}
puts "===KLT_STA_SPEF_MISSING_NETS_END==="
puts "===KLT_STA_DELAY_PRE_BEGIN==="
report_checks -path_delay min_max -digits 6 -unconstrained
puts "===KLT_STA_DELAY_PRE_END==="
puts "===KLT_STA_SPEF_READ_BEGIN==="
read_spef /home/ubuntu/GitHub/gf180-modexp/.loom/worktrees/issue-33/verification/records/place-and-route/artifacts/20261225-121815-f3160b0/modexp_route.spef
puts "===KLT_STA_SPEF_READ_END==="
write_sdf -divider . -include_typ /home/ubuntu/GitHub/gf180-modexp/.loom/worktrees/issue-33/flow/build/post-layout/sta-ss_125C_3v00/.klt/sta/arcs.sdf
puts "===KLT_STA_DELAY_POST_BEGIN==="
report_checks -path_delay min_max -digits 6 -unconstrained
puts "===KLT_STA_DELAY_POST_END==="
puts "===KLT_STA_PARASITIC_ANNOTATION_BEGIN==="
if {[catch {report_parasitic_annotation -report_unannotated} klt_parasitic_annotation_msg]} {
  catch {report_parasitic_annotation} klt_parasitic_annotation_msg
}
puts "===KLT_STA_PARASITIC_ANNOTATION_END==="
puts "===KLT_STA_FLOATING_DRIVERS_BEGIN==="
catch {
  foreach klt_pin [get_pins -hierarchical *] {
    if {[get_property $klt_pin direction] ne "output"} {continue}
    set klt_nets [get_nets -quiet -of_objects $klt_pin]
    set klt_floating [expr {[llength $klt_nets] == 0}]
    if {!$klt_floating} {
      set klt_net [lindex $klt_nets 0]
      set klt_floating [expr {[llength [get_pins -quiet -of_objects $klt_net]] <= 1 && [llength [get_ports -quiet -of_objects $klt_net]] == 0}]
    }
    if {$klt_floating} {
      puts "KLT_FLOATING_DRIVER [get_full_name $klt_pin]"
    }
  }
} klt_floating_drivers_msg
puts "===KLT_STA_FLOATING_DRIVERS_END==="
puts "===KLT_STA_DRIVER_NETS_BEGIN==="
foreach klt_pin [get_pins -hierarchical *] {
  catch {
    if {[get_property $klt_pin direction] eq "output"} {
      set klt_nets [get_nets -quiet -of_objects $klt_pin]
      if {[llength $klt_nets] == 1} {
        set klt_n [llength [get_pins -quiet -of_objects $klt_nets]]
        if {$klt_n <= 1} {
          puts "KLT_DRIVER_NET [get_full_name $klt_pin] $klt_n [get_full_name $klt_nets]"
        }
      }
    }
  } klt_driver_nets_msg
}
puts "===KLT_STA_DRIVER_NETS_END==="
puts "===KLT_STA_CLOCK_LATENCY_BEGIN==="
catch {report_clock_latency -digits 6} klt_clock_latency_msg
puts "===KLT_STA_CLOCK_LATENCY_END==="
puts "===KLT_STA_CLOCK_SINK_COUNT_BEGIN==="
if {[catch {
        set klt_sink_clks [get_clocks clk]
        if {[llength $klt_sink_clks] != 1} {
            error "get_clocks did not name exactly one clock"
        }
        llength [all_registers -clock $klt_sink_clks -clock_pins]
    } klt_sink_msg]} {
        puts "KLT_STA_CLOCK_SINK_COUNT_ERROR [string map [list \n { } \t { }] $klt_sink_msg]"
    } else {
        puts "KLT_STA_CLOCK_SINK_COUNT $klt_sink_msg"
    }
puts "===KLT_STA_CLOCK_SINK_COUNT_END==="
report_worst_slack_metric -setup
report_worst_slack_metric -hold
report_tns_metric -setup
report_tns_metric -hold
report_fmax_metric
report_power_metric
report_clock_skew_metric -setup
puts "===KLT_STA_SETUP_VIOLATIONS_BEGIN==="
report_check_types -max_delay -recovery -clock_gating_setup -violators -format end
puts "===KLT_STA_SETUP_VIOLATIONS_END==="
puts "===KLT_STA_HOLD_VIOLATIONS_BEGIN==="
report_check_types -min_delay -removal -clock_gating_hold -violators -format end
puts "===KLT_STA_HOLD_VIOLATIONS_END==="
puts "===KLT_STA_WORST_PATHS_BEGIN==="
if {[catch {
    foreach klt_path_side {max min} {
        foreach klt_pe [find_timing_paths -path_delay $klt_path_side -group_path_count 1 -endpoint_path_count 1] {
            puts "PATH\t$klt_path_side\t[$klt_pe check_role]\t[$klt_pe slack]\t[get_full_name [get_property $klt_pe startpoint]]\t[get_full_name [get_property $klt_pe endpoint]]"
        }
    }
} klt_worst_path_error]} {
    puts "ERROR\t[string map [list \n { } \t { }] $klt_worst_path_error]"
}
puts "===KLT_STA_WORST_PATHS_END==="
set_cmd_units -time ns -capacitance pF
puts "===KLT_STA_MAX_SLEW_BEGIN==="
set klt_elec_rep {}
if {[catch {
  sta::redirect_string_begin
  report_check_types -max_slew -violators -digits 5
  set klt_elec_rep [sta::redirect_string_end]
} klt_elec_msg]} {
  catch {sta::redirect_string_end}
  puts "KLT_ELECTRICAL_UNSUPPORTED"
} else {
  foreach klt_elec_line [split $klt_elec_rep "\n"] {
    puts $klt_elec_line
    if {[string match "*(VIOLATED)*" $klt_elec_line]} {
      if {[catch {lindex $klt_elec_line 0} klt_elec_pin]} {
        set klt_elec_pin [lindex [split [string trim $klt_elec_line]] 0]
      }
      set klt_elec_obj [get_pins -quiet $klt_elec_pin]
      if {[llength $klt_elec_obj]} {
        set klt_elec_net [get_nets -quiet -of_objects $klt_elec_obj]
        set klt_elec_net_name [expr {[llength $klt_elec_net] ? [get_full_name $klt_elec_net] : $klt_elec_pin}]
      } else {
        set klt_elec_net_name $klt_elec_pin
      }
      puts "KLT_ELECTRICAL_NET $klt_elec_pin $klt_elec_net_name"
    }
  }
  puts "KLT_ELECTRICAL_OK"
}
puts "===KLT_STA_MAX_SLEW_END==="
puts "===KLT_STA_MAX_CAP_BEGIN==="
set klt_elec_rep {}
if {[catch {
  sta::redirect_string_begin
  report_check_types -max_capacitance -violators -digits 5
  set klt_elec_rep [sta::redirect_string_end]
} klt_elec_msg]} {
  catch {sta::redirect_string_end}
  puts "KLT_ELECTRICAL_UNSUPPORTED"
} else {
  foreach klt_elec_line [split $klt_elec_rep "\n"] {
    puts $klt_elec_line
    if {[string match "*(VIOLATED)*" $klt_elec_line]} {
      if {[catch {lindex $klt_elec_line 0} klt_elec_pin]} {
        set klt_elec_pin [lindex [split [string trim $klt_elec_line]] 0]
      }
      set klt_elec_obj [get_pins -quiet $klt_elec_pin]
      if {[llength $klt_elec_obj]} {
        set klt_elec_net [get_nets -quiet -of_objects $klt_elec_obj]
        set klt_elec_net_name [expr {[llength $klt_elec_net] ? [get_full_name $klt_elec_net] : $klt_elec_pin}]
      } else {
        set klt_elec_net_name $klt_elec_pin
      }
      puts "KLT_ELECTRICAL_NET $klt_elec_pin $klt_elec_net_name"
    }
  }
  puts "KLT_ELECTRICAL_OK"
}
puts "===KLT_STA_MAX_CAP_END==="
puts "===KLT_STA_MIN_PULSE_BEGIN==="
set klt_elec_rep {}
if {[catch {
  sta::redirect_string_begin
  report_check_types -min_pulse_width -violators -digits 5
  set klt_elec_rep [sta::redirect_string_end]
} klt_elec_msg]} {
  catch {sta::redirect_string_end}
  puts "KLT_ELECTRICAL_UNSUPPORTED"
} else {
  foreach klt_elec_line [split $klt_elec_rep "\n"] {
    puts $klt_elec_line
    if {[string match "*(VIOLATED)*" $klt_elec_line]} {
      if {[catch {lindex $klt_elec_line 0} klt_elec_pin]} {
        set klt_elec_pin [lindex [split [string trim $klt_elec_line]] 0]
      }
      set klt_elec_obj [get_pins -quiet $klt_elec_pin]
      if {[llength $klt_elec_obj]} {
        set klt_elec_net [get_nets -quiet -of_objects $klt_elec_obj]
        set klt_elec_net_name [expr {[llength $klt_elec_net] ? [get_full_name $klt_elec_net] : $klt_elec_pin}]
      } else {
        set klt_elec_net_name $klt_elec_pin
      }
      puts "KLT_ELECTRICAL_NET $klt_elec_pin $klt_elec_net_name"
    }
  }
  puts "KLT_ELECTRICAL_OK"
}
puts "===KLT_STA_MIN_PULSE_END==="
puts "===KLT_STA_MIN_PERIOD_BEGIN==="
set klt_elec_rep {}
if {[catch {
  sta::redirect_string_begin
  report_check_types -min_period -violators -digits 5
  set klt_elec_rep [sta::redirect_string_end]
} klt_elec_msg]} {
  catch {sta::redirect_string_end}
  puts "KLT_ELECTRICAL_UNSUPPORTED"
} else {
  foreach klt_elec_line [split $klt_elec_rep "\n"] {
    puts $klt_elec_line
    if {[string match "*(VIOLATED)*" $klt_elec_line]} {
      if {[catch {lindex $klt_elec_line 0} klt_elec_pin]} {
        set klt_elec_pin [lindex [split [string trim $klt_elec_line]] 0]
      }
      set klt_elec_obj [get_pins -quiet $klt_elec_pin]
      if {[llength $klt_elec_obj]} {
        set klt_elec_net [get_nets -quiet -of_objects $klt_elec_obj]
        set klt_elec_net_name [expr {[llength $klt_elec_net] ? [get_full_name $klt_elec_net] : $klt_elec_pin}]
      } else {
        set klt_elec_net_name $klt_elec_pin
      }
      puts "KLT_ELECTRICAL_NET $klt_elec_pin $klt_elec_net_name"
    }
  }
  puts "KLT_ELECTRICAL_OK"
}
puts "===KLT_STA_MIN_PERIOD_END==="
puts "===KLT_STA_CONSTRAINT_COMPLETENESS_BEGIN==="
foreach {klt_cc_check klt_cc_flags} {unconstrained_endpoints {0 0 0 0 1 0 0} unclocked_registers {0 0 0 1 0 0 0}} {
    if {[catch {
        set klt_cc_pins {}
        foreach klt_cc_record [sta::check_timing_cmd {*}$klt_cc_flags] {
            lappend klt_cc_pins {*}[lrange $klt_cc_record 1 end]
        }
        puts "CHECK\t$klt_cc_check\t[llength $klt_cc_pins]"
        foreach klt_cc_pin [lrange $klt_cc_pins 0 19] {
            puts "ITEM\t$klt_cc_check\t[string map [list \n { } \t { }] $klt_cc_pin]"
        }
    } klt_cc_error]} {
        puts "ERROR\t$klt_cc_check\t[string map [list \n { } \t { }] $klt_cc_error]"
    }
}
puts "===KLT_STA_CONSTRAINT_COMPLETENESS_END==="
