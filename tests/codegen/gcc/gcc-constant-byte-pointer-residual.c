/* codegen-forbid-regex: '(?im)^constant_[0-3]:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+(?:ibp|adjbp)[ \t]' */
/* A dominating symbolic byte-pointer definition is invariant across
   calls and branches, including literal register self-assignments.
   Its fixed residual offsets need no run-time pointer increment.
   Reuse the semantic fixture, including its mutable-pointer controls. */
#include "../../semantic/regression/gcc-pdp6-typed-residual-cse-v1554.c"
