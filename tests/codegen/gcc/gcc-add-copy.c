/* The return AC already contains bar's result.  Fold the saved
   dead addend into that AC instead of adding and copying it back. */
/* codegen-require-regex: '(?im)^foo:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+pushj[ \t]+17,bar[ \t]*\n[ \t]+add[ \t]+1,0?[1-7][0-7][ \t]*$' */
#include "../../semantic/upstream/generic/nestfunc-4.c"
