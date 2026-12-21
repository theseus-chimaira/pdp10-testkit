/* A skip-format comparison can guard a returning call or an ordinary
   one-word arithmetic update.  Keep the single word adjacent. */
/* codegen-require-regex: '(?im)^guarded_call:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+caig[^\n]*\n[ \t]+pushj[ \t]+17,observe[ \t]*$' */
/* codegen-require-regex: '(?im)^guarded_arithmetic:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+camn[^\n]*\n[ \t]+addi[ \t]+[0-7]+,024[ \t]*$' */
#include "../../semantic/regression/gcc-single-skip-diamond-paths.c"
