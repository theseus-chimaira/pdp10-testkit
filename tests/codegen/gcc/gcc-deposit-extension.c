/* codegen-forbid-regex: '(?im)^mk20:[ \t]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+andi[ \t]+[0-7]+,0?777\b[^\n]*\n(?:(?!^[A-Za-z_][A-Za-z0-9_]*:)[^\n]*\n)*?[ \t]+andi[ \t]+[0-7]+,0?777\b' */
/* The 20 packed byte deposits in mk20 consume only the low nine bits.
   This policy permits the final destructive extension, but not repeated
   private copies and redundant masks. Reuse the semantic fixture. */
#include "../../semantic/kcc-ported/gnu-packed-byvalue.c"
