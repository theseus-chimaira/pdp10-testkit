#define DO(x) _Pragma(#x)
#define TWICE(x) x x
#define CAT(a,b) a ## b
DO(STDC FP_CONTRACT OFF)
_Pragma("#define invented 1")
#ifdef invented
#error pragma argument interpreted as a directive
#endif
TWICE(DO(unknown_pragma))
CAT(_Pra,gma)("unknown_paste")
_Pragma(L"unknown_wide_pragma")
#if 0
_Pragma(not_a_string)
#endif
int main(void) { int x=1 DO(unknown_pragma)+2; return x!=3; }
