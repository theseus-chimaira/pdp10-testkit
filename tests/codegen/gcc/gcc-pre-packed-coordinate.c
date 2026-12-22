/* Native PDP-6 must not retain both partially redundant scaled
   coordinates when local induction arithmetic uses fewer frame words.
   The original semantic test also checks all neighboring fields. */
/* codegen-require-regex: "(?im)^even_global:" "(?im)^even_local:" */
/* codegen-forbid-regex: "(?im)^even_global:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:1[1-7]|[2-7][0-7]|[1-7][0-7]{2,}),," */
/* codegen-forbid-regex: "(?im)^even_local:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:3[3-7]|[4-7][0-7]|[1-7][0-7]{2,}),," */
#include "../../semantic/regression/gcc-pdp6-packed-coordinate-v776.c"
