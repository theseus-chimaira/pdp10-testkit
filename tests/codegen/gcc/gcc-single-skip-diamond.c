/* The returning recursive call is one instruction.  Keep it between the
   comparison and the common epilogue instead of adding two JRSTs. */
/* codegen-forbid-regex: '(?im)^bar:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+jrst[ \t]' */
#include "../../semantic/upstream/generic/nestfunc-4.c"
