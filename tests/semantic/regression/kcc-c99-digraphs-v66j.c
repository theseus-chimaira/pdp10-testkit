/* codegen-kcc-extra: "-Pc99" */
/* Exercise digraphs before and after macro expansion, including spelling. */
%:define STR(x) %:x
%:define EXPSTR(x) STR(x)
%:define CAT(a,b) a %:%: b
%:define ARRAY <:
%:define HASH %:
%:define DHASH %: %:%: %:
%:define OPEN <%
%:define CLOSE %>
%:define NOTHING()
%:define EMPTY(a) %:a
%:define TRIPLE(a,b,c) a %:%: b %:%: c
/* A paste yielding the active macro name must not invoke it again. */
static int CAT(CAT,) (int x) <% return x; %>
%:define VALUE 13
%:if VALUE != 13
%:error wrong digraph directive
%:elif 0
%:error wrong elif branch
%:else
%:define SELECTED 1
%:endif
#if 0
%:if 1
%:error inactive nested digraph directive
%:endif
%:else
#define LIVE 1
#endif
static int eq(const char *a, const char *b)
<%
    while (*a && *a == *b) <% ++a; ++b; %>
    return *a == *b;
%>
static int CAT(v,alue) = VALUE;
int main(void) OPEN
    int a ARRAY 3 :> = <% 1, 2, 3 %>;
    int i = 0;
    if (value != 13 || !SELECTED || !LIVE) return 1;
    if (a<:0:> != 1 || a CAT(<,:) 2 CAT(:,>) != 3) return 2;
    CAT(<,%) i = a<:1:>; CAT(%,>)
    if (i != 2) return 3;
    if (!eq(STR(<: :> <% %> %: %:%:), "<: :> <% %> %: %:%:")) return 4;
    if (!eq(EXPSTR(ARRAY), "<:") || !eq(EXPSTR(HASH), "%:")) return 5;
    if (!eq(EXPSTR(DHASH), "%:%:")) return 6;
    if (!eq(STR(%:%), "%:%") || !eq(STR(%:%=), "%:%=")) return 7;
    if (!eq(STR(< :), "< :") || !eq(STR(% :), "% :")) return 8;
    if ("<:%>"[0] != '<' || '<' != 60 || '%' != 37) return 9;
    i %= 2;
    if (i != 0 || !(1 < 2) || !(3 > 2) || (4 << 1) != 8) return 10;
    NOTHING()
    if (!eq(EMPTY(), "") || !eq(EMPTY( ), "")) return 11;
    if (CAT(CAT,) (13) != 13 || TRIPLE(v,,alue) != 13) return 12;
    if (!eq(EXPSTR(TRIPLE(,,)), "")) return 13;
    return 0;
CLOSE
