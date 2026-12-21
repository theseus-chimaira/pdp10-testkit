/* codegen-forbid-regex: '(?im)^check_direct:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+jrst[ \t]' */
/* codegen-forbid-regex: '(?im)^check_chain:[ \t]*\n(?:(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+jrst[ \t][^\n]*\n){3}' */
/* Shared terminal blocks stay after the contiguous call/check chain.
   Direct JUMP guards need no JRST; compare-and-skip guards need at
   most two for the three comparisons in this fixture. */
#include "../../semantic/regression/gcc-terminal-fanin.c"
