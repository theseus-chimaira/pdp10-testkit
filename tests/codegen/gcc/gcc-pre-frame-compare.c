/* Retain local frame coordinates at pointer equality checks instead
   of introducing saved accumulators for the redundant addresses.
   The original oracle uses the installed stdarg.h and real va_lists. */
/* codegen-require-regex: "(?im)^check_va_end_v1:" */
/* codegen-forbid-regex: "(?im)^check_va_end_v1:[ \t]*\n[ \t]*add[ \t]+0?17,\[0*(?:7|[1-7][0-7]+),," */
#include "../../semantic/regression/pdp10-vaend-pointer-sideeffect-v1.c"
