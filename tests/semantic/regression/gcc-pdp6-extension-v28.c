/* Exact-size conversions and physical accumulator extension.
   Compare to host-generated reference words, not target casts. */
volatile unsigned fail_id, __test_exit;
#define NI __attribute__((noinline))
typedef unsigned int U6 __attribute__((size(6)));
typedef signed int S6 __attribute__((size(6)));
static unsigned NI u6(unsigned a) {return (unsigned)(long)(U6)(a);}
static unsigned NI s6(unsigned a) {return (unsigned)(long)(S6)(a);}
static unsigned NI um6(unsigned a) {return (unsigned)(long)(U6)(a & 0177U);}
static unsigned NI sm6(unsigned a) {return (unsigned)(long)(S6)(a & 077U);}
static unsigned NI so6(unsigned a) {return (unsigned)(long)(S6)(a | 0777777777700U);}
static unsigned NI sc6(unsigned a) {return (unsigned)(long)(S6)((a & 077U) | 040U);}
typedef unsigned int U7 __attribute__((size(7)));
typedef signed int S7 __attribute__((size(7)));
static unsigned NI u7(unsigned a) {return (unsigned)(long)(U7)(a);}
static unsigned NI s7(unsigned a) {return (unsigned)(long)(S7)(a);}
static unsigned NI um7(unsigned a) {return (unsigned)(long)(U7)(a & 0377U);}
static unsigned NI sm7(unsigned a) {return (unsigned)(long)(S7)(a & 0177U);}
static unsigned NI so7(unsigned a) {return (unsigned)(long)(S7)(a | 0777777777600U);}
static unsigned NI sc7(unsigned a) {return (unsigned)(long)(S7)((a & 0177U) | 0100U);}
typedef unsigned int U8 __attribute__((size(8)));
typedef signed int S8 __attribute__((size(8)));
static unsigned NI u8(unsigned a) {return (unsigned)(long)(U8)(a);}
static unsigned NI s8(unsigned a) {return (unsigned)(long)(S8)(a);}
static unsigned NI um8(unsigned a) {return (unsigned)(long)(U8)(a & 0777U);}
static unsigned NI sm8(unsigned a) {return (unsigned)(long)(S8)(a & 0377U);}
static unsigned NI so8(unsigned a) {return (unsigned)(long)(S8)(a | 0777777777400U);}
static unsigned NI sc8(unsigned a) {return (unsigned)(long)(S8)((a & 0377U) | 0200U);}
typedef unsigned int U9 __attribute__((size(9)));
typedef signed int S9 __attribute__((size(9)));
static unsigned NI u9(unsigned a) {return (unsigned)(long)(U9)(a);}
static unsigned NI s9(unsigned a) {return (unsigned)(long)(S9)(a);}
static unsigned NI um9(unsigned a) {return (unsigned)(long)(U9)(a & 01777U);}
static unsigned NI sm9(unsigned a) {return (unsigned)(long)(S9)(a & 0777U);}
static unsigned NI so9(unsigned a) {return (unsigned)(long)(S9)(a | 0777777777000U);}
static unsigned NI sc9(unsigned a) {return (unsigned)(long)(S9)((a & 0777U) | 0400U);}
typedef unsigned int U16 __attribute__((size(16)));
typedef signed int S16 __attribute__((size(16)));
static unsigned NI u16(unsigned a) {return (unsigned)(long)(U16)(a);}
static unsigned NI s16(unsigned a) {return (unsigned)(long)(S16)(a);}
static unsigned NI um16(unsigned a) {return (unsigned)(long)(U16)(a & 0377777U);}
static unsigned NI sm16(unsigned a) {return (unsigned)(long)(S16)(a & 0177777U);}
static unsigned NI so16(unsigned a) {return (unsigned)(long)(S16)(a | 0777777600000U);}
static unsigned NI sc16(unsigned a) {return (unsigned)(long)(S16)((a & 0177777U) | 0100000U);}
typedef unsigned int U18 __attribute__((size(18)));
typedef signed int S18 __attribute__((size(18)));
static unsigned NI u18(unsigned a) {return (unsigned)(long)(U18)(a);}
static unsigned NI s18(unsigned a) {return (unsigned)(long)(S18)(a);}
static unsigned NI um18(unsigned a) {return (unsigned)(long)(U18)(a & 01777777U);}
static unsigned NI sm18(unsigned a) {return (unsigned)(long)(S18)(a & 0777777U);}
static unsigned NI so18(unsigned a) {return (unsigned)(long)(S18)(a | 0777777000000U);}
static unsigned NI sc18(unsigned a) {return (unsigned)(long)(S18)((a & 0777777U) | 0400000U);}
typedef unsigned int U32 __attribute__((size(32)));
typedef signed int S32 __attribute__((size(32)));
static unsigned NI u32(unsigned a) {return (unsigned)(long)(U32)(a);}
static unsigned NI s32(unsigned a) {return (unsigned)(long)(S32)(a);}
static unsigned NI um32(unsigned a) {return (unsigned)(long)(U32)(a & 077777777777U);}
static unsigned NI sm32(unsigned a) {return (unsigned)(long)(S32)(a & 037777777777U);}
static unsigned NI so32(unsigned a) {return (unsigned)(long)(S32)(a | 0740000000000U);}
static unsigned NI sc32(unsigned a) {return (unsigned)(long)(S32)((a & 037777777777U) | 020000000000U);}
int main(void) {
 fail_id=1; if (u6(00U) != 00U) return 1;
 fail_id=2; if (s6(00U) != 00U) return 1;
 fail_id=3; if (um6(00U) != 00U) return 1;
 fail_id=4; if (sm6(00U) != 00U) return 1;
 fail_id=5; if (so6(00U) != 00U) return 1;
 fail_id=6; if (sc6(00U) != 0777777777740U) return 1;
 fail_id=7; if (u6(01U) != 01U) return 1;
 fail_id=8; if (s6(01U) != 01U) return 1;
 fail_id=9; if (um6(01U) != 01U) return 1;
 fail_id=10; if (sm6(01U) != 01U) return 1;
 fail_id=11; if (so6(01U) != 01U) return 1;
 fail_id=12; if (sc6(01U) != 0777777777741U) return 1;
 fail_id=13; if (u6(037U) != 037U) return 1;
 fail_id=14; if (s6(037U) != 037U) return 1;
 fail_id=15; if (um6(037U) != 037U) return 1;
 fail_id=16; if (sm6(037U) != 037U) return 1;
 fail_id=17; if (so6(037U) != 037U) return 1;
 fail_id=18; if (sc6(037U) != 0777777777777U) return 1;
 fail_id=19; if (u6(040U) != 040U) return 1;
 fail_id=20; if (s6(040U) != 0777777777740U) return 1;
 fail_id=21; if (um6(040U) != 040U) return 1;
 fail_id=22; if (sm6(040U) != 0777777777740U) return 1;
 fail_id=23; if (so6(040U) != 0777777777740U) return 1;
 fail_id=24; if (sc6(040U) != 0777777777740U) return 1;
 fail_id=25; if (u6(077U) != 077U) return 1;
 fail_id=26; if (s6(077U) != 0777777777777U) return 1;
 fail_id=27; if (um6(077U) != 077U) return 1;
 fail_id=28; if (sm6(077U) != 0777777777777U) return 1;
 fail_id=29; if (so6(077U) != 0777777777777U) return 1;
 fail_id=30; if (sc6(077U) != 0777777777777U) return 1;
 fail_id=31; if (u6(0100U) != 00U) return 1;
 fail_id=32; if (s6(0100U) != 00U) return 1;
 fail_id=33; if (um6(0100U) != 00U) return 1;
 fail_id=34; if (sm6(0100U) != 00U) return 1;
 fail_id=35; if (so6(0100U) != 00U) return 1;
 fail_id=36; if (sc6(0100U) != 0777777777740U) return 1;
 fail_id=37; if (u6(0777777777777U) != 077U) return 1;
 fail_id=38; if (s6(0777777777777U) != 0777777777777U) return 1;
 fail_id=39; if (um6(0777777777777U) != 077U) return 1;
 fail_id=40; if (sm6(0777777777777U) != 0777777777777U) return 1;
 fail_id=41; if (so6(0777777777777U) != 0777777777777U) return 1;
 fail_id=42; if (sc6(0777777777777U) != 0777777777777U) return 1;
 fail_id=43; if (u6(0525252525252U) != 052U) return 1;
 fail_id=44; if (s6(0525252525252U) != 0777777777752U) return 1;
 fail_id=45; if (um6(0525252525252U) != 052U) return 1;
 fail_id=46; if (sm6(0525252525252U) != 0777777777752U) return 1;
 fail_id=47; if (so6(0525252525252U) != 0777777777752U) return 1;
 fail_id=48; if (sc6(0525252525252U) != 0777777777752U) return 1;
 fail_id=49; if (u6(0252525252525U) != 025U) return 1;
 fail_id=50; if (s6(0252525252525U) != 025U) return 1;
 fail_id=51; if (um6(0252525252525U) != 025U) return 1;
 fail_id=52; if (sm6(0252525252525U) != 025U) return 1;
 fail_id=53; if (so6(0252525252525U) != 025U) return 1;
 fail_id=54; if (sc6(0252525252525U) != 0777777777765U) return 1;
 fail_id=55; if (u7(00U) != 00U) return 1;
 fail_id=56; if (s7(00U) != 00U) return 1;
 fail_id=57; if (um7(00U) != 00U) return 1;
 fail_id=58; if (sm7(00U) != 00U) return 1;
 fail_id=59; if (so7(00U) != 00U) return 1;
 fail_id=60; if (sc7(00U) != 0777777777700U) return 1;
 fail_id=61; if (u7(01U) != 01U) return 1;
 fail_id=62; if (s7(01U) != 01U) return 1;
 fail_id=63; if (um7(01U) != 01U) return 1;
 fail_id=64; if (sm7(01U) != 01U) return 1;
 fail_id=65; if (so7(01U) != 01U) return 1;
 fail_id=66; if (sc7(01U) != 0777777777701U) return 1;
 fail_id=67; if (u7(077U) != 077U) return 1;
 fail_id=68; if (s7(077U) != 077U) return 1;
 fail_id=69; if (um7(077U) != 077U) return 1;
 fail_id=70; if (sm7(077U) != 077U) return 1;
 fail_id=71; if (so7(077U) != 077U) return 1;
 fail_id=72; if (sc7(077U) != 0777777777777U) return 1;
 fail_id=73; if (u7(0100U) != 0100U) return 1;
 fail_id=74; if (s7(0100U) != 0777777777700U) return 1;
 fail_id=75; if (um7(0100U) != 0100U) return 1;
 fail_id=76; if (sm7(0100U) != 0777777777700U) return 1;
 fail_id=77; if (so7(0100U) != 0777777777700U) return 1;
 fail_id=78; if (sc7(0100U) != 0777777777700U) return 1;
 fail_id=79; if (u7(0177U) != 0177U) return 1;
 fail_id=80; if (s7(0177U) != 0777777777777U) return 1;
 fail_id=81; if (um7(0177U) != 0177U) return 1;
 fail_id=82; if (sm7(0177U) != 0777777777777U) return 1;
 fail_id=83; if (so7(0177U) != 0777777777777U) return 1;
 fail_id=84; if (sc7(0177U) != 0777777777777U) return 1;
 fail_id=85; if (u7(0200U) != 00U) return 1;
 fail_id=86; if (s7(0200U) != 00U) return 1;
 fail_id=87; if (um7(0200U) != 00U) return 1;
 fail_id=88; if (sm7(0200U) != 00U) return 1;
 fail_id=89; if (so7(0200U) != 00U) return 1;
 fail_id=90; if (sc7(0200U) != 0777777777700U) return 1;
 fail_id=91; if (u7(0777777777777U) != 0177U) return 1;
 fail_id=92; if (s7(0777777777777U) != 0777777777777U) return 1;
 fail_id=93; if (um7(0777777777777U) != 0177U) return 1;
 fail_id=94; if (sm7(0777777777777U) != 0777777777777U) return 1;
 fail_id=95; if (so7(0777777777777U) != 0777777777777U) return 1;
 fail_id=96; if (sc7(0777777777777U) != 0777777777777U) return 1;
 fail_id=97; if (u7(0525252525252U) != 052U) return 1;
 fail_id=98; if (s7(0525252525252U) != 052U) return 1;
 fail_id=99; if (um7(0525252525252U) != 052U) return 1;
 fail_id=100; if (sm7(0525252525252U) != 052U) return 1;
 fail_id=101; if (so7(0525252525252U) != 052U) return 1;
 fail_id=102; if (sc7(0525252525252U) != 0777777777752U) return 1;
 fail_id=103; if (u7(0252525252525U) != 0125U) return 1;
 fail_id=104; if (s7(0252525252525U) != 0777777777725U) return 1;
 fail_id=105; if (um7(0252525252525U) != 0125U) return 1;
 fail_id=106; if (sm7(0252525252525U) != 0777777777725U) return 1;
 fail_id=107; if (so7(0252525252525U) != 0777777777725U) return 1;
 fail_id=108; if (sc7(0252525252525U) != 0777777777725U) return 1;
 fail_id=109; if (u8(00U) != 00U) return 1;
 fail_id=110; if (s8(00U) != 00U) return 1;
 fail_id=111; if (um8(00U) != 00U) return 1;
 fail_id=112; if (sm8(00U) != 00U) return 1;
 fail_id=113; if (so8(00U) != 00U) return 1;
 fail_id=114; if (sc8(00U) != 0777777777600U) return 1;
 fail_id=115; if (u8(01U) != 01U) return 1;
 fail_id=116; if (s8(01U) != 01U) return 1;
 fail_id=117; if (um8(01U) != 01U) return 1;
 fail_id=118; if (sm8(01U) != 01U) return 1;
 fail_id=119; if (so8(01U) != 01U) return 1;
 fail_id=120; if (sc8(01U) != 0777777777601U) return 1;
 fail_id=121; if (u8(0177U) != 0177U) return 1;
 fail_id=122; if (s8(0177U) != 0177U) return 1;
 fail_id=123; if (um8(0177U) != 0177U) return 1;
 fail_id=124; if (sm8(0177U) != 0177U) return 1;
 fail_id=125; if (so8(0177U) != 0177U) return 1;
 fail_id=126; if (sc8(0177U) != 0777777777777U) return 1;
 fail_id=127; if (u8(0200U) != 0200U) return 1;
 fail_id=128; if (s8(0200U) != 0777777777600U) return 1;
 fail_id=129; if (um8(0200U) != 0200U) return 1;
 fail_id=130; if (sm8(0200U) != 0777777777600U) return 1;
 fail_id=131; if (so8(0200U) != 0777777777600U) return 1;
 fail_id=132; if (sc8(0200U) != 0777777777600U) return 1;
 fail_id=133; if (u8(0377U) != 0377U) return 1;
 fail_id=134; if (s8(0377U) != 0777777777777U) return 1;
 fail_id=135; if (um8(0377U) != 0377U) return 1;
 fail_id=136; if (sm8(0377U) != 0777777777777U) return 1;
 fail_id=137; if (so8(0377U) != 0777777777777U) return 1;
 fail_id=138; if (sc8(0377U) != 0777777777777U) return 1;
 fail_id=139; if (u8(0400U) != 00U) return 1;
 fail_id=140; if (s8(0400U) != 00U) return 1;
 fail_id=141; if (um8(0400U) != 00U) return 1;
 fail_id=142; if (sm8(0400U) != 00U) return 1;
 fail_id=143; if (so8(0400U) != 00U) return 1;
 fail_id=144; if (sc8(0400U) != 0777777777600U) return 1;
 fail_id=145; if (u8(0777777777777U) != 0377U) return 1;
 fail_id=146; if (s8(0777777777777U) != 0777777777777U) return 1;
 fail_id=147; if (um8(0777777777777U) != 0377U) return 1;
 fail_id=148; if (sm8(0777777777777U) != 0777777777777U) return 1;
 fail_id=149; if (so8(0777777777777U) != 0777777777777U) return 1;
 fail_id=150; if (sc8(0777777777777U) != 0777777777777U) return 1;
 fail_id=151; if (u8(0525252525252U) != 0252U) return 1;
 fail_id=152; if (s8(0525252525252U) != 0777777777652U) return 1;
 fail_id=153; if (um8(0525252525252U) != 0252U) return 1;
 fail_id=154; if (sm8(0525252525252U) != 0777777777652U) return 1;
 fail_id=155; if (so8(0525252525252U) != 0777777777652U) return 1;
 fail_id=156; if (sc8(0525252525252U) != 0777777777652U) return 1;
 fail_id=157; if (u8(0252525252525U) != 0125U) return 1;
 fail_id=158; if (s8(0252525252525U) != 0125U) return 1;
 fail_id=159; if (um8(0252525252525U) != 0125U) return 1;
 fail_id=160; if (sm8(0252525252525U) != 0125U) return 1;
 fail_id=161; if (so8(0252525252525U) != 0125U) return 1;
 fail_id=162; if (sc8(0252525252525U) != 0777777777725U) return 1;
 fail_id=163; if (u9(00U) != 00U) return 1;
 fail_id=164; if (s9(00U) != 00U) return 1;
 fail_id=165; if (um9(00U) != 00U) return 1;
 fail_id=166; if (sm9(00U) != 00U) return 1;
 fail_id=167; if (so9(00U) != 00U) return 1;
 fail_id=168; if (sc9(00U) != 0777777777400U) return 1;
 fail_id=169; if (u9(01U) != 01U) return 1;
 fail_id=170; if (s9(01U) != 01U) return 1;
 fail_id=171; if (um9(01U) != 01U) return 1;
 fail_id=172; if (sm9(01U) != 01U) return 1;
 fail_id=173; if (so9(01U) != 01U) return 1;
 fail_id=174; if (sc9(01U) != 0777777777401U) return 1;
 fail_id=175; if (u9(0377U) != 0377U) return 1;
 fail_id=176; if (s9(0377U) != 0377U) return 1;
 fail_id=177; if (um9(0377U) != 0377U) return 1;
 fail_id=178; if (sm9(0377U) != 0377U) return 1;
 fail_id=179; if (so9(0377U) != 0377U) return 1;
 fail_id=180; if (sc9(0377U) != 0777777777777U) return 1;
 fail_id=181; if (u9(0400U) != 0400U) return 1;
 fail_id=182; if (s9(0400U) != 0777777777400U) return 1;
 fail_id=183; if (um9(0400U) != 0400U) return 1;
 fail_id=184; if (sm9(0400U) != 0777777777400U) return 1;
 fail_id=185; if (so9(0400U) != 0777777777400U) return 1;
 fail_id=186; if (sc9(0400U) != 0777777777400U) return 1;
 fail_id=187; if (u9(0777U) != 0777U) return 1;
 fail_id=188; if (s9(0777U) != 0777777777777U) return 1;
 fail_id=189; if (um9(0777U) != 0777U) return 1;
 fail_id=190; if (sm9(0777U) != 0777777777777U) return 1;
 fail_id=191; if (so9(0777U) != 0777777777777U) return 1;
 fail_id=192; if (sc9(0777U) != 0777777777777U) return 1;
 fail_id=193; if (u9(01000U) != 00U) return 1;
 fail_id=194; if (s9(01000U) != 00U) return 1;
 fail_id=195; if (um9(01000U) != 00U) return 1;
 fail_id=196; if (sm9(01000U) != 00U) return 1;
 fail_id=197; if (so9(01000U) != 00U) return 1;
 fail_id=198; if (sc9(01000U) != 0777777777400U) return 1;
 fail_id=199; if (u9(0777777777777U) != 0777U) return 1;
 fail_id=200; if (s9(0777777777777U) != 0777777777777U) return 1;
 fail_id=201; if (um9(0777777777777U) != 0777U) return 1;
 fail_id=202; if (sm9(0777777777777U) != 0777777777777U) return 1;
 fail_id=203; if (so9(0777777777777U) != 0777777777777U) return 1;
 fail_id=204; if (sc9(0777777777777U) != 0777777777777U) return 1;
 fail_id=205; if (u9(0525252525252U) != 0252U) return 1;
 fail_id=206; if (s9(0525252525252U) != 0252U) return 1;
 fail_id=207; if (um9(0525252525252U) != 0252U) return 1;
 fail_id=208; if (sm9(0525252525252U) != 0252U) return 1;
 fail_id=209; if (so9(0525252525252U) != 0252U) return 1;
 fail_id=210; if (sc9(0525252525252U) != 0777777777652U) return 1;
 fail_id=211; if (u9(0252525252525U) != 0525U) return 1;
 fail_id=212; if (s9(0252525252525U) != 0777777777525U) return 1;
 fail_id=213; if (um9(0252525252525U) != 0525U) return 1;
 fail_id=214; if (sm9(0252525252525U) != 0777777777525U) return 1;
 fail_id=215; if (so9(0252525252525U) != 0777777777525U) return 1;
 fail_id=216; if (sc9(0252525252525U) != 0777777777525U) return 1;
 fail_id=217; if (u16(00U) != 00U) return 1;
 fail_id=218; if (s16(00U) != 00U) return 1;
 fail_id=219; if (um16(00U) != 00U) return 1;
 fail_id=220; if (sm16(00U) != 00U) return 1;
 fail_id=221; if (so16(00U) != 00U) return 1;
 fail_id=222; if (sc16(00U) != 0777777700000U) return 1;
 fail_id=223; if (u16(01U) != 01U) return 1;
 fail_id=224; if (s16(01U) != 01U) return 1;
 fail_id=225; if (um16(01U) != 01U) return 1;
 fail_id=226; if (sm16(01U) != 01U) return 1;
 fail_id=227; if (so16(01U) != 01U) return 1;
 fail_id=228; if (sc16(01U) != 0777777700001U) return 1;
 fail_id=229; if (u16(077777U) != 077777U) return 1;
 fail_id=230; if (s16(077777U) != 077777U) return 1;
 fail_id=231; if (um16(077777U) != 077777U) return 1;
 fail_id=232; if (sm16(077777U) != 077777U) return 1;
 fail_id=233; if (so16(077777U) != 077777U) return 1;
 fail_id=234; if (sc16(077777U) != 0777777777777U) return 1;
 fail_id=235; if (u16(0100000U) != 0100000U) return 1;
 fail_id=236; if (s16(0100000U) != 0777777700000U) return 1;
 fail_id=237; if (um16(0100000U) != 0100000U) return 1;
 fail_id=238; if (sm16(0100000U) != 0777777700000U) return 1;
 fail_id=239; if (so16(0100000U) != 0777777700000U) return 1;
 fail_id=240; if (sc16(0100000U) != 0777777700000U) return 1;
 fail_id=241; if (u16(0177777U) != 0177777U) return 1;
 fail_id=242; if (s16(0177777U) != 0777777777777U) return 1;
 fail_id=243; if (um16(0177777U) != 0177777U) return 1;
 fail_id=244; if (sm16(0177777U) != 0777777777777U) return 1;
 fail_id=245; if (so16(0177777U) != 0777777777777U) return 1;
 fail_id=246; if (sc16(0177777U) != 0777777777777U) return 1;
 fail_id=247; if (u16(0200000U) != 00U) return 1;
 fail_id=248; if (s16(0200000U) != 00U) return 1;
 fail_id=249; if (um16(0200000U) != 00U) return 1;
 fail_id=250; if (sm16(0200000U) != 00U) return 1;
 fail_id=251; if (so16(0200000U) != 00U) return 1;
 fail_id=252; if (sc16(0200000U) != 0777777700000U) return 1;
 fail_id=253; if (u16(0777777777777U) != 0177777U) return 1;
 fail_id=254; if (s16(0777777777777U) != 0777777777777U) return 1;
 fail_id=255; if (um16(0777777777777U) != 0177777U) return 1;
 fail_id=256; if (sm16(0777777777777U) != 0777777777777U) return 1;
 fail_id=257; if (so16(0777777777777U) != 0777777777777U) return 1;
 fail_id=258; if (sc16(0777777777777U) != 0777777777777U) return 1;
 fail_id=259; if (u16(0525252525252U) != 0125252U) return 1;
 fail_id=260; if (s16(0525252525252U) != 0777777725252U) return 1;
 fail_id=261; if (um16(0525252525252U) != 0125252U) return 1;
 fail_id=262; if (sm16(0525252525252U) != 0777777725252U) return 1;
 fail_id=263; if (so16(0525252525252U) != 0777777725252U) return 1;
 fail_id=264; if (sc16(0525252525252U) != 0777777725252U) return 1;
 fail_id=265; if (u16(0252525252525U) != 052525U) return 1;
 fail_id=266; if (s16(0252525252525U) != 052525U) return 1;
 fail_id=267; if (um16(0252525252525U) != 052525U) return 1;
 fail_id=268; if (sm16(0252525252525U) != 052525U) return 1;
 fail_id=269; if (so16(0252525252525U) != 052525U) return 1;
 fail_id=270; if (sc16(0252525252525U) != 0777777752525U) return 1;
 fail_id=271; if (u18(00U) != 00U) return 1;
 fail_id=272; if (s18(00U) != 00U) return 1;
 fail_id=273; if (um18(00U) != 00U) return 1;
 fail_id=274; if (sm18(00U) != 00U) return 1;
 fail_id=275; if (so18(00U) != 00U) return 1;
 fail_id=276; if (sc18(00U) != 0777777400000U) return 1;
 fail_id=277; if (u18(01U) != 01U) return 1;
 fail_id=278; if (s18(01U) != 01U) return 1;
 fail_id=279; if (um18(01U) != 01U) return 1;
 fail_id=280; if (sm18(01U) != 01U) return 1;
 fail_id=281; if (so18(01U) != 01U) return 1;
 fail_id=282; if (sc18(01U) != 0777777400001U) return 1;
 fail_id=283; if (u18(0377777U) != 0377777U) return 1;
 fail_id=284; if (s18(0377777U) != 0377777U) return 1;
 fail_id=285; if (um18(0377777U) != 0377777U) return 1;
 fail_id=286; if (sm18(0377777U) != 0377777U) return 1;
 fail_id=287; if (so18(0377777U) != 0377777U) return 1;
 fail_id=288; if (sc18(0377777U) != 0777777777777U) return 1;
 fail_id=289; if (u18(0400000U) != 0400000U) return 1;
 fail_id=290; if (s18(0400000U) != 0777777400000U) return 1;
 fail_id=291; if (um18(0400000U) != 0400000U) return 1;
 fail_id=292; if (sm18(0400000U) != 0777777400000U) return 1;
 fail_id=293; if (so18(0400000U) != 0777777400000U) return 1;
 fail_id=294; if (sc18(0400000U) != 0777777400000U) return 1;
 fail_id=295; if (u18(0777777U) != 0777777U) return 1;
 fail_id=296; if (s18(0777777U) != 0777777777777U) return 1;
 fail_id=297; if (um18(0777777U) != 0777777U) return 1;
 fail_id=298; if (sm18(0777777U) != 0777777777777U) return 1;
 fail_id=299; if (so18(0777777U) != 0777777777777U) return 1;
 fail_id=300; if (sc18(0777777U) != 0777777777777U) return 1;
 fail_id=301; if (u18(01000000U) != 00U) return 1;
 fail_id=302; if (s18(01000000U) != 00U) return 1;
 fail_id=303; if (um18(01000000U) != 00U) return 1;
 fail_id=304; if (sm18(01000000U) != 00U) return 1;
 fail_id=305; if (so18(01000000U) != 00U) return 1;
 fail_id=306; if (sc18(01000000U) != 0777777400000U) return 1;
 fail_id=307; if (u18(0777777777777U) != 0777777U) return 1;
 fail_id=308; if (s18(0777777777777U) != 0777777777777U) return 1;
 fail_id=309; if (um18(0777777777777U) != 0777777U) return 1;
 fail_id=310; if (sm18(0777777777777U) != 0777777777777U) return 1;
 fail_id=311; if (so18(0777777777777U) != 0777777777777U) return 1;
 fail_id=312; if (sc18(0777777777777U) != 0777777777777U) return 1;
 fail_id=313; if (u18(0525252525252U) != 0525252U) return 1;
 fail_id=314; if (s18(0525252525252U) != 0777777525252U) return 1;
 fail_id=315; if (um18(0525252525252U) != 0525252U) return 1;
 fail_id=316; if (sm18(0525252525252U) != 0777777525252U) return 1;
 fail_id=317; if (so18(0525252525252U) != 0777777525252U) return 1;
 fail_id=318; if (sc18(0525252525252U) != 0777777525252U) return 1;
 fail_id=319; if (u18(0252525252525U) != 0252525U) return 1;
 fail_id=320; if (s18(0252525252525U) != 0252525U) return 1;
 fail_id=321; if (um18(0252525252525U) != 0252525U) return 1;
 fail_id=322; if (sm18(0252525252525U) != 0252525U) return 1;
 fail_id=323; if (so18(0252525252525U) != 0252525U) return 1;
 fail_id=324; if (sc18(0252525252525U) != 0777777652525U) return 1;
 fail_id=325; if (u32(00U) != 00U) return 1;
 fail_id=326; if (s32(00U) != 00U) return 1;
 fail_id=327; if (um32(00U) != 00U) return 1;
 fail_id=328; if (sm32(00U) != 00U) return 1;
 fail_id=329; if (so32(00U) != 00U) return 1;
 fail_id=330; if (sc32(00U) != 0760000000000U) return 1;
 fail_id=331; if (u32(01U) != 01U) return 1;
 fail_id=332; if (s32(01U) != 01U) return 1;
 fail_id=333; if (um32(01U) != 01U) return 1;
 fail_id=334; if (sm32(01U) != 01U) return 1;
 fail_id=335; if (so32(01U) != 01U) return 1;
 fail_id=336; if (sc32(01U) != 0760000000001U) return 1;
 fail_id=337; if (u32(017777777777U) != 017777777777U) return 1;
 fail_id=338; if (s32(017777777777U) != 017777777777U) return 1;
 fail_id=339; if (um32(017777777777U) != 017777777777U) return 1;
 fail_id=340; if (sm32(017777777777U) != 017777777777U) return 1;
 fail_id=341; if (so32(017777777777U) != 017777777777U) return 1;
 fail_id=342; if (sc32(017777777777U) != 0777777777777U) return 1;
 fail_id=343; if (u32(020000000000U) != 020000000000U) return 1;
 fail_id=344; if (s32(020000000000U) != 0760000000000U) return 1;
 fail_id=345; if (um32(020000000000U) != 020000000000U) return 1;
 fail_id=346; if (sm32(020000000000U) != 0760000000000U) return 1;
 fail_id=347; if (so32(020000000000U) != 0760000000000U) return 1;
 fail_id=348; if (sc32(020000000000U) != 0760000000000U) return 1;
 fail_id=349; if (u32(037777777777U) != 037777777777U) return 1;
 fail_id=350; if (s32(037777777777U) != 0777777777777U) return 1;
 fail_id=351; if (um32(037777777777U) != 037777777777U) return 1;
 fail_id=352; if (sm32(037777777777U) != 0777777777777U) return 1;
 fail_id=353; if (so32(037777777777U) != 0777777777777U) return 1;
 fail_id=354; if (sc32(037777777777U) != 0777777777777U) return 1;
 fail_id=355; if (u32(040000000000U) != 00U) return 1;
 fail_id=356; if (s32(040000000000U) != 00U) return 1;
 fail_id=357; if (um32(040000000000U) != 00U) return 1;
 fail_id=358; if (sm32(040000000000U) != 00U) return 1;
 fail_id=359; if (so32(040000000000U) != 00U) return 1;
 fail_id=360; if (sc32(040000000000U) != 0760000000000U) return 1;
 fail_id=361; if (u32(0777777777777U) != 037777777777U) return 1;
 fail_id=362; if (s32(0777777777777U) != 0777777777777U) return 1;
 fail_id=363; if (um32(0777777777777U) != 037777777777U) return 1;
 fail_id=364; if (sm32(0777777777777U) != 0777777777777U) return 1;
 fail_id=365; if (so32(0777777777777U) != 0777777777777U) return 1;
 fail_id=366; if (sc32(0777777777777U) != 0777777777777U) return 1;
 fail_id=367; if (u32(0525252525252U) != 025252525252U) return 1;
 fail_id=368; if (s32(0525252525252U) != 0765252525252U) return 1;
 fail_id=369; if (um32(0525252525252U) != 025252525252U) return 1;
 fail_id=370; if (sm32(0525252525252U) != 0765252525252U) return 1;
 fail_id=371; if (so32(0525252525252U) != 0765252525252U) return 1;
 fail_id=372; if (sc32(0525252525252U) != 0765252525252U) return 1;
 fail_id=373; if (u32(0252525252525U) != 012525252525U) return 1;
 fail_id=374; if (s32(0252525252525U) != 012525252525U) return 1;
 fail_id=375; if (um32(0252525252525U) != 012525252525U) return 1;
 fail_id=376; if (sm32(0252525252525U) != 012525252525U) return 1;
 fail_id=377; if (so32(0252525252525U) != 012525252525U) return 1;
 fail_id=378; if (sc32(0252525252525U) != 0772525252525U) return 1;
 fail_id=0;return 0;
}
