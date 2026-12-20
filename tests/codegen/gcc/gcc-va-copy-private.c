/* codegen-forbid-regex: '(?im)^copy_private:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+(?:jump[a-z]*|skip[a-z]*|jrst|pushj)[ \t]+' */
/* Private stack-only copies need neither tag dispatch nor a helper.
   The mixed legacy cursor in the semantic fixture must still work. */
#include "../../semantic/regression/gcc-va-copy-private.c"
