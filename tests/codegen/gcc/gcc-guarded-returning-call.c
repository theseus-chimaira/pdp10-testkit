/* codegen-forbid-regex: '(?im)^check_paths:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+jrst[ \t]' */
/* Direct register-test diamonds need no compensation jump after
   the returning call.  Preserve their single-entry fallthrough. */
#include "../../semantic/regression/gcc-guarded-returning-call.c"
