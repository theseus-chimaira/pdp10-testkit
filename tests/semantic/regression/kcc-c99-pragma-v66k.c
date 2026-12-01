/* codegen-kcc-extra: "-Pc99" */
/* Phase-4 pragma execution, after macro substitution and stringification. */
#define S(x) #x
#define STR(x) S(x)
#define DO(x) _Pragma(#x)
#define P DO(STDC FP_CONTRACT OFF)
#define TWICE(x) x x
#define DROP(x)
#define ARG "unknown_pragma"
#define LP (
#define CAT(a,b) a ## b
#define GENERATED _Pragma
#define A P 13

_Pragma("#define invented 1")
_Pragma("_Pragma(\"module(bad)\")")
#ifdef invented
#error pragma argument interpreted as a directive
#endif
#if 0
_Pragma(not_a_string)
#endif
DROP(_Pragma(not_a_string))
TWICE(P)
_Pragma("")
_Pragma(L"unknown_wide_pragma")
_Pragma(ARG)
GENERATED LP "unknown_paren" )
CAT(_Pra,gma)("unknown_paste")
static const char text[] = STR(P);
static const char expected[] = "_Pragma(\"STDC FP_CONTRACT OFF\")";
static int f(void) { return A; }
int main(void)
{
    int i, v = 1 P + 2;
    int a = 7; P P
    for (i = 0; text[i] && text[i] == expected[i]; ++i) ;
    if (text[i] != expected[i] || v != 3 || f() != 13) return 1;
    if (a P + P 1 != 8) return 2;
    if (1 +_Pragma("unknown")+2 != 3 || 1 +P+2 != 3) return 3;
    return 0;
}
