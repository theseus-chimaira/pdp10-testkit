/* codegen-require-regex: '(?im)^component_offset:[ \t]*\n[ \t]*movei[ \t]+1,4[ \t]*\n[ \t]*popj[ \t]+17,[ \t]*$' */
/* A known member offset needs only a constant result and return;
   evaluating the local byte-pointer coordinates wastes RAM and ticks. */
#include "../../semantic/regression/gcc-component-offset-fold.c"
