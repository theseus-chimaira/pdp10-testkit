        .entry start
start:  JRST    include_helper
        .include "inc/dxr-include-part.s"
        .data
msg:    SIXBIT  /INC/
