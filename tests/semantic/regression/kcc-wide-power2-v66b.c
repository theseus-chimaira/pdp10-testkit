/* Exact Python integer reference values, including the signed minimum.
 * No signed left shift into the sign bit and no minimum/-1 overflow. */
typedef unsigned long long U;
typedef long long S;
static volatile S x;
static volatile U y;
S qp1(S a) { return a / 2LL; }
S rp1(S a) { return a % 2LL; }
S qp34(S a) { return a / 17179869184LL; }
S rp34(S a) { return a % 17179869184LL; }
S qp35(S a) { return a / 34359738368LL; }
S rp35(S a) { return a % 34359738368LL; }
S qp36(S a) { return a / 68719476736LL; }
S rp36(S a) { return a % 68719476736LL; }
S qn1(S a) { return a / -2LL; }
S rn1(S a) { return a % -2LL; }
S qn34(S a) { return a / -17179869184LL; }
S rn34(S a) { return a % -17179869184LL; }
S qn35(S a) { return a / -34359738368LL; }
S rn35(S a) { return a % -34359738368LL; }
S qn36(S a) { return a / -68719476736LL; }
S rn36(S a) { return a % -68719476736LL; }
S qn70(S a) { return a / (-1180591620717411303423LL-1LL); }
S rn70(S a) { return a % (-1180591620717411303423LL-1LL); }
U qu1(U a) { return a / 2ULL; }
U ru1(U a) { return a % 2ULL; }
U qu34(U a) { return a / 17179869184ULL; }
U ru34(U a) { return a % 17179869184ULL; }
U qu35(U a) { return a / 34359738368ULL; }
U ru35(U a) { return a % 34359738368ULL; }
U qu36(U a) { return a / 68719476736ULL; }
U ru36(U a) { return a % 68719476736ULL; }
U qu70(U a) { return a / 1180591620717411303424ULL; }
U ru70(U a) { return a % 1180591620717411303424ULL; }

static int check_p1(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qp1(x)!=-590295810358705651712LL || rp1(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qp1(x)!=-590295810358705651711LL || rp1(x)!=-1LL) return 1;
    x=-68719476743LL;
    if (qp1(x)!=-34359738371LL || rp1(x)!=-1LL) return 1;
    x=-34359738368LL;
    if (qp1(x)!=-17179869184LL || rp1(x)!=0LL) return 1;
    x=-5LL;
    if (qp1(x)!=-2LL || rp1(x)!=-1LL) return 1;
    x=-1LL;
    if (qp1(x)!=0LL || rp1(x)!=-1LL) return 1;
    x=0LL;
    if (qp1(x)!=0LL || rp1(x)!=0LL) return 1;
    x=1LL;
    if (qp1(x)!=0LL || rp1(x)!=1LL) return 1;
    x=2LL;
    if (qp1(x)!=1LL || rp1(x)!=0LL) return 1;
    x=3LL;
    if (qp1(x)!=1LL || rp1(x)!=1LL) return 1;
    x=5LL;
    if (qp1(x)!=2LL || rp1(x)!=1LL) return 1;
    x=34359738368LL;
    if (qp1(x)!=17179869184LL || rp1(x)!=0LL) return 1;
    x=68719476743LL;
    if (qp1(x)!=34359738371LL || rp1(x)!=1LL) return 1;
    x=1180591620717411303423LL;
    if (qp1(x)!=590295810358705651711LL || rp1(x)!=1LL) return 1;
    return 0;
}
static int check_p34(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qp34(x)!=-68719476736LL || rp34(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qp34(x)!=-68719476735LL || rp34(x)!=-17179869183LL) return 1;
    x=-68719476743LL;
    if (qp34(x)!=-4LL || rp34(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qp34(x)!=-2LL || rp34(x)!=0LL) return 1;
    x=-5LL;
    if (qp34(x)!=0LL || rp34(x)!=-5LL) return 1;
    x=-1LL;
    if (qp34(x)!=0LL || rp34(x)!=-1LL) return 1;
    x=0LL;
    if (qp34(x)!=0LL || rp34(x)!=0LL) return 1;
    x=1LL;
    if (qp34(x)!=0LL || rp34(x)!=1LL) return 1;
    x=5LL;
    if (qp34(x)!=0LL || rp34(x)!=5LL) return 1;
    x=17179869183LL;
    if (qp34(x)!=0LL || rp34(x)!=17179869183LL) return 1;
    x=17179869184LL;
    if (qp34(x)!=1LL || rp34(x)!=0LL) return 1;
    x=17179869185LL;
    if (qp34(x)!=1LL || rp34(x)!=1LL) return 1;
    x=34359738368LL;
    if (qp34(x)!=2LL || rp34(x)!=0LL) return 1;
    x=68719476743LL;
    if (qp34(x)!=4LL || rp34(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qp34(x)!=68719476735LL || rp34(x)!=17179869183LL) return 1;
    return 0;
}
static int check_p35(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qp35(x)!=-34359738368LL || rp35(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qp35(x)!=-34359738367LL || rp35(x)!=-34359738367LL) return 1;
    x=-68719476743LL;
    if (qp35(x)!=-2LL || rp35(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qp35(x)!=-1LL || rp35(x)!=0LL) return 1;
    x=-5LL;
    if (qp35(x)!=0LL || rp35(x)!=-5LL) return 1;
    x=-1LL;
    if (qp35(x)!=0LL || rp35(x)!=-1LL) return 1;
    x=0LL;
    if (qp35(x)!=0LL || rp35(x)!=0LL) return 1;
    x=1LL;
    if (qp35(x)!=0LL || rp35(x)!=1LL) return 1;
    x=5LL;
    if (qp35(x)!=0LL || rp35(x)!=5LL) return 1;
    x=34359738367LL;
    if (qp35(x)!=0LL || rp35(x)!=34359738367LL) return 1;
    x=34359738368LL;
    if (qp35(x)!=1LL || rp35(x)!=0LL) return 1;
    x=34359738369LL;
    if (qp35(x)!=1LL || rp35(x)!=1LL) return 1;
    x=68719476743LL;
    if (qp35(x)!=2LL || rp35(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qp35(x)!=34359738367LL || rp35(x)!=34359738367LL) return 1;
    return 0;
}
static int check_p36(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qp36(x)!=-17179869184LL || rp36(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qp36(x)!=-17179869183LL || rp36(x)!=-68719476735LL) return 1;
    x=-68719476743LL;
    if (qp36(x)!=-1LL || rp36(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qp36(x)!=0LL || rp36(x)!=-34359738368LL) return 1;
    x=-5LL;
    if (qp36(x)!=0LL || rp36(x)!=-5LL) return 1;
    x=-1LL;
    if (qp36(x)!=0LL || rp36(x)!=-1LL) return 1;
    x=0LL;
    if (qp36(x)!=0LL || rp36(x)!=0LL) return 1;
    x=1LL;
    if (qp36(x)!=0LL || rp36(x)!=1LL) return 1;
    x=5LL;
    if (qp36(x)!=0LL || rp36(x)!=5LL) return 1;
    x=34359738368LL;
    if (qp36(x)!=0LL || rp36(x)!=34359738368LL) return 1;
    x=68719476735LL;
    if (qp36(x)!=0LL || rp36(x)!=68719476735LL) return 1;
    x=68719476736LL;
    if (qp36(x)!=1LL || rp36(x)!=0LL) return 1;
    x=68719476737LL;
    if (qp36(x)!=1LL || rp36(x)!=1LL) return 1;
    x=68719476743LL;
    if (qp36(x)!=1LL || rp36(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qp36(x)!=17179869183LL || rp36(x)!=68719476735LL) return 1;
    return 0;
}
static int check_n1(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qn1(x)!=590295810358705651712LL || rn1(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qn1(x)!=590295810358705651711LL || rn1(x)!=-1LL) return 1;
    x=-68719476743LL;
    if (qn1(x)!=34359738371LL || rn1(x)!=-1LL) return 1;
    x=-34359738368LL;
    if (qn1(x)!=17179869184LL || rn1(x)!=0LL) return 1;
    x=-5LL;
    if (qn1(x)!=2LL || rn1(x)!=-1LL) return 1;
    x=-1LL;
    if (qn1(x)!=0LL || rn1(x)!=-1LL) return 1;
    x=0LL;
    if (qn1(x)!=0LL || rn1(x)!=0LL) return 1;
    x=1LL;
    if (qn1(x)!=0LL || rn1(x)!=1LL) return 1;
    x=2LL;
    if (qn1(x)!=-1LL || rn1(x)!=0LL) return 1;
    x=3LL;
    if (qn1(x)!=-1LL || rn1(x)!=1LL) return 1;
    x=5LL;
    if (qn1(x)!=-2LL || rn1(x)!=1LL) return 1;
    x=34359738368LL;
    if (qn1(x)!=-17179869184LL || rn1(x)!=0LL) return 1;
    x=68719476743LL;
    if (qn1(x)!=-34359738371LL || rn1(x)!=1LL) return 1;
    x=1180591620717411303423LL;
    if (qn1(x)!=-590295810358705651711LL || rn1(x)!=1LL) return 1;
    return 0;
}
static int check_n34(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qn34(x)!=68719476736LL || rn34(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qn34(x)!=68719476735LL || rn34(x)!=-17179869183LL) return 1;
    x=-68719476743LL;
    if (qn34(x)!=4LL || rn34(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qn34(x)!=2LL || rn34(x)!=0LL) return 1;
    x=-5LL;
    if (qn34(x)!=0LL || rn34(x)!=-5LL) return 1;
    x=-1LL;
    if (qn34(x)!=0LL || rn34(x)!=-1LL) return 1;
    x=0LL;
    if (qn34(x)!=0LL || rn34(x)!=0LL) return 1;
    x=1LL;
    if (qn34(x)!=0LL || rn34(x)!=1LL) return 1;
    x=5LL;
    if (qn34(x)!=0LL || rn34(x)!=5LL) return 1;
    x=17179869183LL;
    if (qn34(x)!=0LL || rn34(x)!=17179869183LL) return 1;
    x=17179869184LL;
    if (qn34(x)!=-1LL || rn34(x)!=0LL) return 1;
    x=17179869185LL;
    if (qn34(x)!=-1LL || rn34(x)!=1LL) return 1;
    x=34359738368LL;
    if (qn34(x)!=-2LL || rn34(x)!=0LL) return 1;
    x=68719476743LL;
    if (qn34(x)!=-4LL || rn34(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qn34(x)!=-68719476735LL || rn34(x)!=17179869183LL) return 1;
    return 0;
}
static int check_n35(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qn35(x)!=34359738368LL || rn35(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qn35(x)!=34359738367LL || rn35(x)!=-34359738367LL) return 1;
    x=-68719476743LL;
    if (qn35(x)!=2LL || rn35(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qn35(x)!=1LL || rn35(x)!=0LL) return 1;
    x=-5LL;
    if (qn35(x)!=0LL || rn35(x)!=-5LL) return 1;
    x=-1LL;
    if (qn35(x)!=0LL || rn35(x)!=-1LL) return 1;
    x=0LL;
    if (qn35(x)!=0LL || rn35(x)!=0LL) return 1;
    x=1LL;
    if (qn35(x)!=0LL || rn35(x)!=1LL) return 1;
    x=5LL;
    if (qn35(x)!=0LL || rn35(x)!=5LL) return 1;
    x=34359738367LL;
    if (qn35(x)!=0LL || rn35(x)!=34359738367LL) return 1;
    x=34359738368LL;
    if (qn35(x)!=-1LL || rn35(x)!=0LL) return 1;
    x=34359738369LL;
    if (qn35(x)!=-1LL || rn35(x)!=1LL) return 1;
    x=68719476743LL;
    if (qn35(x)!=-2LL || rn35(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qn35(x)!=-34359738367LL || rn35(x)!=34359738367LL) return 1;
    return 0;
}
static int check_n36(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qn36(x)!=17179869184LL || rn36(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qn36(x)!=17179869183LL || rn36(x)!=-68719476735LL) return 1;
    x=-68719476743LL;
    if (qn36(x)!=1LL || rn36(x)!=-7LL) return 1;
    x=-34359738368LL;
    if (qn36(x)!=0LL || rn36(x)!=-34359738368LL) return 1;
    x=-5LL;
    if (qn36(x)!=0LL || rn36(x)!=-5LL) return 1;
    x=-1LL;
    if (qn36(x)!=0LL || rn36(x)!=-1LL) return 1;
    x=0LL;
    if (qn36(x)!=0LL || rn36(x)!=0LL) return 1;
    x=1LL;
    if (qn36(x)!=0LL || rn36(x)!=1LL) return 1;
    x=5LL;
    if (qn36(x)!=0LL || rn36(x)!=5LL) return 1;
    x=34359738368LL;
    if (qn36(x)!=0LL || rn36(x)!=34359738368LL) return 1;
    x=68719476735LL;
    if (qn36(x)!=0LL || rn36(x)!=68719476735LL) return 1;
    x=68719476736LL;
    if (qn36(x)!=-1LL || rn36(x)!=0LL) return 1;
    x=68719476737LL;
    if (qn36(x)!=-1LL || rn36(x)!=1LL) return 1;
    x=68719476743LL;
    if (qn36(x)!=-1LL || rn36(x)!=7LL) return 1;
    x=1180591620717411303423LL;
    if (qn36(x)!=-17179869183LL || rn36(x)!=68719476735LL) return 1;
    return 0;
}
static int check_n70(void)
{
    x=(-1180591620717411303423LL-1LL);
    if (qn70(x)!=1LL || rn70(x)!=0LL) return 1;
    x=-1180591620717411303423LL;
    if (qn70(x)!=0LL || rn70(x)!=-1180591620717411303423LL) return 1;
    x=-68719476743LL;
    if (qn70(x)!=0LL || rn70(x)!=-68719476743LL) return 1;
    x=-34359738368LL;
    if (qn70(x)!=0LL || rn70(x)!=-34359738368LL) return 1;
    x=-5LL;
    if (qn70(x)!=0LL || rn70(x)!=-5LL) return 1;
    x=-1LL;
    if (qn70(x)!=0LL || rn70(x)!=-1LL) return 1;
    x=0LL;
    if (qn70(x)!=0LL || rn70(x)!=0LL) return 1;
    x=1LL;
    if (qn70(x)!=0LL || rn70(x)!=1LL) return 1;
    x=5LL;
    if (qn70(x)!=0LL || rn70(x)!=5LL) return 1;
    x=34359738368LL;
    if (qn70(x)!=0LL || rn70(x)!=34359738368LL) return 1;
    x=68719476743LL;
    if (qn70(x)!=0LL || rn70(x)!=68719476743LL) return 1;
    x=1180591620717411303423LL;
    if (qn70(x)!=0LL || rn70(x)!=1180591620717411303423LL) return 1;
    return 0;
}
static int check_u1(void)
{
    y=0ULL;
    if (qu1(y)!=0ULL || ru1(y)!=0ULL) return 1;
    y=1ULL;
    if (qu1(y)!=0ULL || ru1(y)!=1ULL) return 1;
    y=2ULL;
    if (qu1(y)!=1ULL || ru1(y)!=0ULL) return 1;
    y=3ULL;
    if (qu1(y)!=1ULL || ru1(y)!=1ULL) return 1;
    y=34359738367ULL;
    if (qu1(y)!=17179869183ULL || ru1(y)!=1ULL) return 1;
    y=34359738368ULL;
    if (qu1(y)!=17179869184ULL || ru1(y)!=0ULL) return 1;
    y=68719476743ULL;
    if (qu1(y)!=34359738371ULL || ru1(y)!=1ULL) return 1;
    y=1180591620717411303423ULL;
    if (qu1(y)!=590295810358705651711ULL || ru1(y)!=1ULL) return 1;
    y=1180591620717411303424ULL;
    if (qu1(y)!=590295810358705651712ULL || ru1(y)!=0ULL) return 1;
    y=1180591620717411303425ULL;
    if (qu1(y)!=590295810358705651712ULL || ru1(y)!=1ULL) return 1;
    y=2361183241434822606847ULL;
    if (qu1(y)!=1180591620717411303423ULL || ru1(y)!=1ULL) return 1;
    return 0;
}
static int check_u34(void)
{
    y=0ULL;
    if (qu34(y)!=0ULL || ru34(y)!=0ULL) return 1;
    y=1ULL;
    if (qu34(y)!=0ULL || ru34(y)!=1ULL) return 1;
    y=17179869183ULL;
    if (qu34(y)!=0ULL || ru34(y)!=17179869183ULL) return 1;
    y=17179869184ULL;
    if (qu34(y)!=1ULL || ru34(y)!=0ULL) return 1;
    y=17179869185ULL;
    if (qu34(y)!=1ULL || ru34(y)!=1ULL) return 1;
    y=34359738367ULL;
    if (qu34(y)!=1ULL || ru34(y)!=17179869183ULL) return 1;
    y=34359738368ULL;
    if (qu34(y)!=2ULL || ru34(y)!=0ULL) return 1;
    y=68719476743ULL;
    if (qu34(y)!=4ULL || ru34(y)!=7ULL) return 1;
    y=1180591620717411303423ULL;
    if (qu34(y)!=68719476735ULL || ru34(y)!=17179869183ULL) return 1;
    y=1180591620717411303424ULL;
    if (qu34(y)!=68719476736ULL || ru34(y)!=0ULL) return 1;
    y=1180591620717411303425ULL;
    if (qu34(y)!=68719476736ULL || ru34(y)!=1ULL) return 1;
    y=2361183241434822606847ULL;
    if (qu34(y)!=137438953471ULL || ru34(y)!=17179869183ULL) return 1;
    return 0;
}
static int check_u35(void)
{
    y=0ULL;
    if (qu35(y)!=0ULL || ru35(y)!=0ULL) return 1;
    y=1ULL;
    if (qu35(y)!=0ULL || ru35(y)!=1ULL) return 1;
    y=34359738367ULL;
    if (qu35(y)!=0ULL || ru35(y)!=34359738367ULL) return 1;
    y=34359738368ULL;
    if (qu35(y)!=1ULL || ru35(y)!=0ULL) return 1;
    y=34359738369ULL;
    if (qu35(y)!=1ULL || ru35(y)!=1ULL) return 1;
    y=68719476743ULL;
    if (qu35(y)!=2ULL || ru35(y)!=7ULL) return 1;
    y=1180591620717411303423ULL;
    if (qu35(y)!=34359738367ULL || ru35(y)!=34359738367ULL) return 1;
    y=1180591620717411303424ULL;
    if (qu35(y)!=34359738368ULL || ru35(y)!=0ULL) return 1;
    y=1180591620717411303425ULL;
    if (qu35(y)!=34359738368ULL || ru35(y)!=1ULL) return 1;
    y=2361183241434822606847ULL;
    if (qu35(y)!=68719476735ULL || ru35(y)!=34359738367ULL) return 1;
    return 0;
}
static int check_u36(void)
{
    y=0ULL;
    if (qu36(y)!=0ULL || ru36(y)!=0ULL) return 1;
    y=1ULL;
    if (qu36(y)!=0ULL || ru36(y)!=1ULL) return 1;
    y=34359738367ULL;
    if (qu36(y)!=0ULL || ru36(y)!=34359738367ULL) return 1;
    y=34359738368ULL;
    if (qu36(y)!=0ULL || ru36(y)!=34359738368ULL) return 1;
    y=68719476735ULL;
    if (qu36(y)!=0ULL || ru36(y)!=68719476735ULL) return 1;
    y=68719476736ULL;
    if (qu36(y)!=1ULL || ru36(y)!=0ULL) return 1;
    y=68719476737ULL;
    if (qu36(y)!=1ULL || ru36(y)!=1ULL) return 1;
    y=68719476743ULL;
    if (qu36(y)!=1ULL || ru36(y)!=7ULL) return 1;
    y=1180591620717411303423ULL;
    if (qu36(y)!=17179869183ULL || ru36(y)!=68719476735ULL) return 1;
    y=1180591620717411303424ULL;
    if (qu36(y)!=17179869184ULL || ru36(y)!=0ULL) return 1;
    y=1180591620717411303425ULL;
    if (qu36(y)!=17179869184ULL || ru36(y)!=1ULL) return 1;
    y=2361183241434822606847ULL;
    if (qu36(y)!=34359738367ULL || ru36(y)!=68719476735ULL) return 1;
    return 0;
}
static int check_u70(void)
{
    y=0ULL;
    if (qu70(y)!=0ULL || ru70(y)!=0ULL) return 1;
    y=1ULL;
    if (qu70(y)!=0ULL || ru70(y)!=1ULL) return 1;
    y=34359738367ULL;
    if (qu70(y)!=0ULL || ru70(y)!=34359738367ULL) return 1;
    y=34359738368ULL;
    if (qu70(y)!=0ULL || ru70(y)!=34359738368ULL) return 1;
    y=68719476743ULL;
    if (qu70(y)!=0ULL || ru70(y)!=68719476743ULL) return 1;
    y=1180591620717411303423ULL;
    if (qu70(y)!=0ULL || ru70(y)!=1180591620717411303423ULL) return 1;
    y=1180591620717411303424ULL;
    if (qu70(y)!=1ULL || ru70(y)!=0ULL) return 1;
    y=1180591620717411303425ULL;
    if (qu70(y)!=1ULL || ru70(y)!=1ULL) return 1;
    y=2361183241434822606847ULL;
    if (qu70(y)!=1ULL || ru70(y)!=1180591620717411303423ULL) return 1;
    return 0;
}
int main(void)
{
    if (check_p1()) return 1;
    if (check_p34()) return 2;
    if (check_p35()) return 3;
    if (check_p36()) return 4;
    if (check_n1()) return 5;
    if (check_n34()) return 6;
    if (check_n35()) return 7;
    if (check_n36()) return 8;
    if (check_n70()) return 9;
    if (check_u1()) return 10;
    if (check_u34()) return 11;
    if (check_u35()) return 12;
    if (check_u36()) return 13;
    if (check_u70()) return 14;
    return 0;
}
