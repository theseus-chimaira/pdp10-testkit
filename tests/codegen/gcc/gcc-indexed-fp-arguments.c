/* Load each indexed double directly into the ABI AC pair rather
   than loading it into a pseudo pair and spilling it before the call. */
/* codegen-require-regex: '(?im)^[ \t]+move[ \t]+1,power_cases\((0?[0-7]+)\)[ \t]*\n[ \t]+move[ \t]+2,power_cases\+1\(\1\)[ \t]*\n[ \t]+move[ \t]+3,power_cases\+2\(\1\)[ \t]*\n[ \t]+move[ \t]+4,power_cases\+3\(\1\)[ \t]*\n[ \t]+pushj[ \t]+17,\([0-7]+\)' */
#include "../../semantic/regression/gcc-math-finite-v1.c"
