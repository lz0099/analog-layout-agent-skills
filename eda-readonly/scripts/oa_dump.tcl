# Read saved schematic views only. Output is Tcl-list records, not a netlist.
proc main {} {
    lappend ::auto_path $::env(EDA_OA_PACKAGE_DIR)
    package require oa
    set ns [oa::CdbaNS]
    oa::LibDefListOpenLibs
    set out [open $::env(EDA_DUMP_RAW) {WRONLY CREAT EXCL}]
    fconfigure $out -encoding utf-8
    set stops $::env(EDA_OA_STOP_LIBS)
    if {![llength $stops]} {set stops [list]}
    set queue [list [list $::env(EDA_DUMP_LIB) $::env(EDA_DUMP_CELL)]]
    set seen [dict create]
    while {[llength $queue]} {
        set key [lindex $queue 0]
        set queue [lrange $queue 1 end]
        if {[dict exists $seen $key]} {continue}
        dict set seen $key 1
        lassign $key lib cell
        set ln [oa::ScalarName $ns $lib]
        set cn [oa::ScalarName $ns $cell]
        set vn [oa::ScalarName $ns schematic]
        if {![oa::DesignExists $ln $cn $vn]} {
            puts $out [list LEAF $lib $cell]
            continue
        }
        set d [oa::DesignOpen $ln $cn $vn r]
        set b [oa::getTopBlock $d]
        puts $out [list CELL $lib $cell schematic [oa::getDBUPerUU $b]]
        set terms [oa::getTerms $b]
        while {[set term [oa::getNext $terms]] != "NULL" && $term != ""} {
            set net [oa::getNet $term]
            set netname ""
            if {$net != "NULL" && $net != ""} {set netname [oa::getName $net $ns]}
            puts $out [list PORT [oa::getName $term $ns] $netname]
        }
        set insts [oa::getInsts $b]
        while {[set i [oa::getNext $insts]] != "NULL" && $i != ""} {
            set il [oa::getLibName $i $ns]
            set ic [oa::getCellName $i $ns]
            set point [oa::getOrigin $i]
            puts $out [list INST [oa::getName $i $ns] $il $ic [oa::getViewName $i $ns] [oa::x $point] [oa::y $point]]
            set pins [oa::getInstTerms $i]
            while {[set pin [oa::getNext $pins]] != "NULL" && $pin != ""} {
                set net [oa::getNet $pin]
                if {$net != "NULL" && $net != ""} {
                    puts $out [list PIN [oa::getTermName $pin $ns] [oa::getName $net $ns]]
                }
            }
            set props [oa::getProps $i]
            while {[set prop [oa::getNext $props]] != "NULL" && $prop != ""} {
                if {[catch {oa::getValue $prop} value]} {set value __UNREADABLE__}
                puts $out [list PROP [oa::getName $prop] $value]
            }
            if {$il ni $stops} {
                lappend queue [list $il $ic]
            }
        }
        puts $out ENDCELL
        oa::close $d
    }
    close $out
}
if {[catch {main} message]} {
    puts stderr $message
    exit 1
}
