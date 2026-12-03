/* Packed signed and unsigned bit-field assignments and reads.
   Reference values are computed using host integers, not target casts.
   The 17-bit unsigned field begins at bit 20 and crosses a word. */
volatile unsigned fail_id, __test_exit;
#define NI __attribute__((noinline))
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:7; unsigned int u:7;} v7;
static int NI s7(unsigned a) {return (v7.s=(a&0177U));}
static unsigned NI u7(unsigned a) {return (v7.u=(a&0377U));}
static int NI r7(void) {return v7.s;}
static unsigned NI t7(void) {return v7.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:9; unsigned int u:9;} v9;
static int NI s9(unsigned a) {return (v9.s=(a&0777U));}
static unsigned NI u9(unsigned a) {return (v9.u=(a&01777U));}
static int NI r9(void) {return v9.s;}
static unsigned NI t9(void) {return v9.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:13; unsigned int u:13;} v13;
static int NI s13(unsigned a) {return (v13.s=(a&017777U));}
static unsigned NI u13(unsigned a) {return (v13.u=(a&037777U));}
static int NI r13(void) {return v13.s;}
static unsigned NI t13(void) {return v13.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:16; unsigned int u:16;} v16;
static int NI s16(unsigned a) {return (v16.s=(a&0177777U));}
static unsigned NI u16(unsigned a) {return (v16.u=(a&0377777U));}
static int NI r16(void) {return v16.s;}
static unsigned NI t16(void) {return v16.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:17; unsigned int u:17;} v17;
static int NI s17(unsigned a) {return (v17.s=(a&0377777U));}
static unsigned NI u17(unsigned a) {return (v17.u=(a&0777777U));}
static int NI r17(void) {return v17.s;}
static unsigned NI t17(void) {return v17.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:18; unsigned int u:18;} v18;
static int NI s18(unsigned a) {return (v18.s=(a&0777777U));}
static unsigned NI u18(unsigned a) {return (v18.u=(a&01777777U));}
static int NI r18(void) {return v18.s;}
static unsigned NI t18(void) {return v18.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:19; unsigned int u:19;} v19;
static int NI s19(unsigned a) {return (v19.s=(a&01777777U));}
static unsigned NI u19(unsigned a) {return (v19.u=(a&03777777U));}
static int NI r19(void) {return v19.s;}
static unsigned NI t19(void) {return v19.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:20; unsigned int u:20;} v20;
static int NI s20(unsigned a) {return (v20.s=(a&03777777U));}
static unsigned NI u20(unsigned a) {return (v20.u=(a&07777777U));}
static int NI r20(void) {return v20.s;}
static unsigned NI t20(void) {return v20.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:27; unsigned int u:27;} v27;
static int NI s27(unsigned a) {return (v27.s=(a&0777777777U));}
static unsigned NI u27(unsigned a) {return (v27.u=(a&01777777777U));}
static int NI r27(void) {return v27.s;}
static unsigned NI t27(void) {return v27.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:32; unsigned int u:32;} v32;
static int NI s32(unsigned a) {return (v32.s=(a&037777777777U));}
static unsigned NI u32(unsigned a) {return (v32.u=(a&077777777777U));}
static int NI r32(void) {return v32.s;}
static unsigned NI t32(void) {return v32.u;}
static volatile struct __attribute__((packed)) {unsigned int lead:3; signed int s:35; unsigned int u:35;} v35;
static int NI s35(unsigned a) {return (v35.s=(a&0377777777777U));}
static unsigned NI u35(unsigned a) {return (v35.u=(a&0777777777777U));}
static int NI r35(void) {return v35.s;}
static unsigned NI t35(void) {return v35.u;}
int main(void) {
 fail_id=1; if ((unsigned)s7(00U) != 00U) return 1;
 fail_id=2; if ((unsigned)r7() != 00U) return 1;
 fail_id=3; if ((unsigned)u7(00U) != 00U) return 1;
 fail_id=4; if ((unsigned)t7() != 00U) return 1;
 fail_id=5; if ((unsigned)s7(01U) != 01U) return 1;
 fail_id=6; if ((unsigned)r7() != 01U) return 1;
 fail_id=7; if ((unsigned)u7(01U) != 01U) return 1;
 fail_id=8; if ((unsigned)t7() != 01U) return 1;
 fail_id=9; if ((unsigned)s7(0100U) != 0777777777700U) return 1;
 fail_id=10; if ((unsigned)r7() != 0777777777700U) return 1;
 fail_id=11; if ((unsigned)u7(0100U) != 0100U) return 1;
 fail_id=12; if ((unsigned)t7() != 0100U) return 1;
 fail_id=13; if ((unsigned)s7(0177U) != 0777777777777U) return 1;
 fail_id=14; if ((unsigned)r7() != 0777777777777U) return 1;
 fail_id=15; if ((unsigned)u7(0177U) != 0177U) return 1;
 fail_id=16; if ((unsigned)t7() != 0177U) return 1;
 fail_id=17; if ((unsigned)s7(0200U) != 00U) return 1;
 fail_id=18; if ((unsigned)r7() != 00U) return 1;
 fail_id=19; if ((unsigned)u7(0200U) != 00U) return 1;
 fail_id=20; if ((unsigned)t7() != 00U) return 1;
 fail_id=21; if ((unsigned)s7(0777777777777U) != 0777777777777U) return 1;
 fail_id=22; if ((unsigned)r7() != 0777777777777U) return 1;
 fail_id=23; if ((unsigned)u7(0777777777777U) != 0177U) return 1;
 fail_id=24; if ((unsigned)t7() != 0177U) return 1;
 fail_id=25; if ((unsigned)s9(00U) != 00U) return 1;
 fail_id=26; if ((unsigned)r9() != 00U) return 1;
 fail_id=27; if ((unsigned)u9(00U) != 00U) return 1;
 fail_id=28; if ((unsigned)t9() != 00U) return 1;
 fail_id=29; if ((unsigned)s9(01U) != 01U) return 1;
 fail_id=30; if ((unsigned)r9() != 01U) return 1;
 fail_id=31; if ((unsigned)u9(01U) != 01U) return 1;
 fail_id=32; if ((unsigned)t9() != 01U) return 1;
 fail_id=33; if ((unsigned)s9(0400U) != 0777777777400U) return 1;
 fail_id=34; if ((unsigned)r9() != 0777777777400U) return 1;
 fail_id=35; if ((unsigned)u9(0400U) != 0400U) return 1;
 fail_id=36; if ((unsigned)t9() != 0400U) return 1;
 fail_id=37; if ((unsigned)s9(0777U) != 0777777777777U) return 1;
 fail_id=38; if ((unsigned)r9() != 0777777777777U) return 1;
 fail_id=39; if ((unsigned)u9(0777U) != 0777U) return 1;
 fail_id=40; if ((unsigned)t9() != 0777U) return 1;
 fail_id=41; if ((unsigned)s9(01000U) != 00U) return 1;
 fail_id=42; if ((unsigned)r9() != 00U) return 1;
 fail_id=43; if ((unsigned)u9(01000U) != 00U) return 1;
 fail_id=44; if ((unsigned)t9() != 00U) return 1;
 fail_id=45; if ((unsigned)s9(0777777777777U) != 0777777777777U) return 1;
 fail_id=46; if ((unsigned)r9() != 0777777777777U) return 1;
 fail_id=47; if ((unsigned)u9(0777777777777U) != 0777U) return 1;
 fail_id=48; if ((unsigned)t9() != 0777U) return 1;
 fail_id=49; if ((unsigned)s13(00U) != 00U) return 1;
 fail_id=50; if ((unsigned)r13() != 00U) return 1;
 fail_id=51; if ((unsigned)u13(00U) != 00U) return 1;
 fail_id=52; if ((unsigned)t13() != 00U) return 1;
 fail_id=53; if ((unsigned)s13(01U) != 01U) return 1;
 fail_id=54; if ((unsigned)r13() != 01U) return 1;
 fail_id=55; if ((unsigned)u13(01U) != 01U) return 1;
 fail_id=56; if ((unsigned)t13() != 01U) return 1;
 fail_id=57; if ((unsigned)s13(010000U) != 0777777770000U) return 1;
 fail_id=58; if ((unsigned)r13() != 0777777770000U) return 1;
 fail_id=59; if ((unsigned)u13(010000U) != 010000U) return 1;
 fail_id=60; if ((unsigned)t13() != 010000U) return 1;
 fail_id=61; if ((unsigned)s13(017777U) != 0777777777777U) return 1;
 fail_id=62; if ((unsigned)r13() != 0777777777777U) return 1;
 fail_id=63; if ((unsigned)u13(017777U) != 017777U) return 1;
 fail_id=64; if ((unsigned)t13() != 017777U) return 1;
 fail_id=65; if ((unsigned)s13(020000U) != 00U) return 1;
 fail_id=66; if ((unsigned)r13() != 00U) return 1;
 fail_id=67; if ((unsigned)u13(020000U) != 00U) return 1;
 fail_id=68; if ((unsigned)t13() != 00U) return 1;
 fail_id=69; if ((unsigned)s13(0777777777777U) != 0777777777777U) return 1;
 fail_id=70; if ((unsigned)r13() != 0777777777777U) return 1;
 fail_id=71; if ((unsigned)u13(0777777777777U) != 017777U) return 1;
 fail_id=72; if ((unsigned)t13() != 017777U) return 1;
 fail_id=73; if ((unsigned)s16(00U) != 00U) return 1;
 fail_id=74; if ((unsigned)r16() != 00U) return 1;
 fail_id=75; if ((unsigned)u16(00U) != 00U) return 1;
 fail_id=76; if ((unsigned)t16() != 00U) return 1;
 fail_id=77; if ((unsigned)s16(01U) != 01U) return 1;
 fail_id=78; if ((unsigned)r16() != 01U) return 1;
 fail_id=79; if ((unsigned)u16(01U) != 01U) return 1;
 fail_id=80; if ((unsigned)t16() != 01U) return 1;
 fail_id=81; if ((unsigned)s16(0100000U) != 0777777700000U) return 1;
 fail_id=82; if ((unsigned)r16() != 0777777700000U) return 1;
 fail_id=83; if ((unsigned)u16(0100000U) != 0100000U) return 1;
 fail_id=84; if ((unsigned)t16() != 0100000U) return 1;
 fail_id=85; if ((unsigned)s16(0177777U) != 0777777777777U) return 1;
 fail_id=86; if ((unsigned)r16() != 0777777777777U) return 1;
 fail_id=87; if ((unsigned)u16(0177777U) != 0177777U) return 1;
 fail_id=88; if ((unsigned)t16() != 0177777U) return 1;
 fail_id=89; if ((unsigned)s16(0200000U) != 00U) return 1;
 fail_id=90; if ((unsigned)r16() != 00U) return 1;
 fail_id=91; if ((unsigned)u16(0200000U) != 00U) return 1;
 fail_id=92; if ((unsigned)t16() != 00U) return 1;
 fail_id=93; if ((unsigned)s16(0777777777777U) != 0777777777777U) return 1;
 fail_id=94; if ((unsigned)r16() != 0777777777777U) return 1;
 fail_id=95; if ((unsigned)u16(0777777777777U) != 0177777U) return 1;
 fail_id=96; if ((unsigned)t16() != 0177777U) return 1;
 fail_id=97; if ((unsigned)s17(00U) != 00U) return 1;
 fail_id=98; if ((unsigned)r17() != 00U) return 1;
 fail_id=99; if ((unsigned)u17(00U) != 00U) return 1;
 fail_id=100; if ((unsigned)t17() != 00U) return 1;
 fail_id=101; if ((unsigned)s17(01U) != 01U) return 1;
 fail_id=102; if ((unsigned)r17() != 01U) return 1;
 fail_id=103; if ((unsigned)u17(01U) != 01U) return 1;
 fail_id=104; if ((unsigned)t17() != 01U) return 1;
 fail_id=105; if ((unsigned)s17(0200000U) != 0777777600000U) return 1;
 fail_id=106; if ((unsigned)r17() != 0777777600000U) return 1;
 fail_id=107; if ((unsigned)u17(0200000U) != 0200000U) return 1;
 fail_id=108; if ((unsigned)t17() != 0200000U) return 1;
 fail_id=109; if ((unsigned)s17(0377777U) != 0777777777777U) return 1;
 fail_id=110; if ((unsigned)r17() != 0777777777777U) return 1;
 fail_id=111; if ((unsigned)u17(0377777U) != 0377777U) return 1;
 fail_id=112; if ((unsigned)t17() != 0377777U) return 1;
 fail_id=113; if ((unsigned)s17(0400000U) != 00U) return 1;
 fail_id=114; if ((unsigned)r17() != 00U) return 1;
 fail_id=115; if ((unsigned)u17(0400000U) != 00U) return 1;
 fail_id=116; if ((unsigned)t17() != 00U) return 1;
 fail_id=117; if ((unsigned)s17(0777777777777U) != 0777777777777U) return 1;
 fail_id=118; if ((unsigned)r17() != 0777777777777U) return 1;
 fail_id=119; if ((unsigned)u17(0777777777777U) != 0377777U) return 1;
 fail_id=120; if ((unsigned)t17() != 0377777U) return 1;
 fail_id=121; if ((unsigned)s18(00U) != 00U) return 1;
 fail_id=122; if ((unsigned)r18() != 00U) return 1;
 fail_id=123; if ((unsigned)u18(00U) != 00U) return 1;
 fail_id=124; if ((unsigned)t18() != 00U) return 1;
 fail_id=125; if ((unsigned)s18(01U) != 01U) return 1;
 fail_id=126; if ((unsigned)r18() != 01U) return 1;
 fail_id=127; if ((unsigned)u18(01U) != 01U) return 1;
 fail_id=128; if ((unsigned)t18() != 01U) return 1;
 fail_id=129; if ((unsigned)s18(0400000U) != 0777777400000U) return 1;
 fail_id=130; if ((unsigned)r18() != 0777777400000U) return 1;
 fail_id=131; if ((unsigned)u18(0400000U) != 0400000U) return 1;
 fail_id=132; if ((unsigned)t18() != 0400000U) return 1;
 fail_id=133; if ((unsigned)s18(0777777U) != 0777777777777U) return 1;
 fail_id=134; if ((unsigned)r18() != 0777777777777U) return 1;
 fail_id=135; if ((unsigned)u18(0777777U) != 0777777U) return 1;
 fail_id=136; if ((unsigned)t18() != 0777777U) return 1;
 fail_id=137; if ((unsigned)s18(01000000U) != 00U) return 1;
 fail_id=138; if ((unsigned)r18() != 00U) return 1;
 fail_id=139; if ((unsigned)u18(01000000U) != 00U) return 1;
 fail_id=140; if ((unsigned)t18() != 00U) return 1;
 fail_id=141; if ((unsigned)s18(0777777777777U) != 0777777777777U) return 1;
 fail_id=142; if ((unsigned)r18() != 0777777777777U) return 1;
 fail_id=143; if ((unsigned)u18(0777777777777U) != 0777777U) return 1;
 fail_id=144; if ((unsigned)t18() != 0777777U) return 1;
 fail_id=145; if ((unsigned)s19(00U) != 00U) return 1;
 fail_id=146; if ((unsigned)r19() != 00U) return 1;
 fail_id=147; if ((unsigned)u19(00U) != 00U) return 1;
 fail_id=148; if ((unsigned)t19() != 00U) return 1;
 fail_id=149; if ((unsigned)s19(01U) != 01U) return 1;
 fail_id=150; if ((unsigned)r19() != 01U) return 1;
 fail_id=151; if ((unsigned)u19(01U) != 01U) return 1;
 fail_id=152; if ((unsigned)t19() != 01U) return 1;
 fail_id=153; if ((unsigned)s19(01000000U) != 0777777000000U) return 1;
 fail_id=154; if ((unsigned)r19() != 0777777000000U) return 1;
 fail_id=155; if ((unsigned)u19(01000000U) != 01000000U) return 1;
 fail_id=156; if ((unsigned)t19() != 01000000U) return 1;
 fail_id=157; if ((unsigned)s19(01777777U) != 0777777777777U) return 1;
 fail_id=158; if ((unsigned)r19() != 0777777777777U) return 1;
 fail_id=159; if ((unsigned)u19(01777777U) != 01777777U) return 1;
 fail_id=160; if ((unsigned)t19() != 01777777U) return 1;
 fail_id=161; if ((unsigned)s19(02000000U) != 00U) return 1;
 fail_id=162; if ((unsigned)r19() != 00U) return 1;
 fail_id=163; if ((unsigned)u19(02000000U) != 00U) return 1;
 fail_id=164; if ((unsigned)t19() != 00U) return 1;
 fail_id=165; if ((unsigned)s19(0777777777777U) != 0777777777777U) return 1;
 fail_id=166; if ((unsigned)r19() != 0777777777777U) return 1;
 fail_id=167; if ((unsigned)u19(0777777777777U) != 01777777U) return 1;
 fail_id=168; if ((unsigned)t19() != 01777777U) return 1;
 fail_id=169; if ((unsigned)s20(00U) != 00U) return 1;
 fail_id=170; if ((unsigned)r20() != 00U) return 1;
 fail_id=171; if ((unsigned)u20(00U) != 00U) return 1;
 fail_id=172; if ((unsigned)t20() != 00U) return 1;
 fail_id=173; if ((unsigned)s20(01U) != 01U) return 1;
 fail_id=174; if ((unsigned)r20() != 01U) return 1;
 fail_id=175; if ((unsigned)u20(01U) != 01U) return 1;
 fail_id=176; if ((unsigned)t20() != 01U) return 1;
 fail_id=177; if ((unsigned)s20(02000000U) != 0777776000000U) return 1;
 fail_id=178; if ((unsigned)r20() != 0777776000000U) return 1;
 fail_id=179; if ((unsigned)u20(02000000U) != 02000000U) return 1;
 fail_id=180; if ((unsigned)t20() != 02000000U) return 1;
 fail_id=181; if ((unsigned)s20(03777777U) != 0777777777777U) return 1;
 fail_id=182; if ((unsigned)r20() != 0777777777777U) return 1;
 fail_id=183; if ((unsigned)u20(03777777U) != 03777777U) return 1;
 fail_id=184; if ((unsigned)t20() != 03777777U) return 1;
 fail_id=185; if ((unsigned)s20(04000000U) != 00U) return 1;
 fail_id=186; if ((unsigned)r20() != 00U) return 1;
 fail_id=187; if ((unsigned)u20(04000000U) != 00U) return 1;
 fail_id=188; if ((unsigned)t20() != 00U) return 1;
 fail_id=189; if ((unsigned)s20(0777777777777U) != 0777777777777U) return 1;
 fail_id=190; if ((unsigned)r20() != 0777777777777U) return 1;
 fail_id=191; if ((unsigned)u20(0777777777777U) != 03777777U) return 1;
 fail_id=192; if ((unsigned)t20() != 03777777U) return 1;
 fail_id=193; if ((unsigned)s27(00U) != 00U) return 1;
 fail_id=194; if ((unsigned)r27() != 00U) return 1;
 fail_id=195; if ((unsigned)u27(00U) != 00U) return 1;
 fail_id=196; if ((unsigned)t27() != 00U) return 1;
 fail_id=197; if ((unsigned)s27(01U) != 01U) return 1;
 fail_id=198; if ((unsigned)r27() != 01U) return 1;
 fail_id=199; if ((unsigned)u27(01U) != 01U) return 1;
 fail_id=200; if ((unsigned)t27() != 01U) return 1;
 fail_id=201; if ((unsigned)s27(0400000000U) != 0777400000000U) return 1;
 fail_id=202; if ((unsigned)r27() != 0777400000000U) return 1;
 fail_id=203; if ((unsigned)u27(0400000000U) != 0400000000U) return 1;
 fail_id=204; if ((unsigned)t27() != 0400000000U) return 1;
 fail_id=205; if ((unsigned)s27(0777777777U) != 0777777777777U) return 1;
 fail_id=206; if ((unsigned)r27() != 0777777777777U) return 1;
 fail_id=207; if ((unsigned)u27(0777777777U) != 0777777777U) return 1;
 fail_id=208; if ((unsigned)t27() != 0777777777U) return 1;
 fail_id=209; if ((unsigned)s27(01000000000U) != 00U) return 1;
 fail_id=210; if ((unsigned)r27() != 00U) return 1;
 fail_id=211; if ((unsigned)u27(01000000000U) != 00U) return 1;
 fail_id=212; if ((unsigned)t27() != 00U) return 1;
 fail_id=213; if ((unsigned)s27(0777777777777U) != 0777777777777U) return 1;
 fail_id=214; if ((unsigned)r27() != 0777777777777U) return 1;
 fail_id=215; if ((unsigned)u27(0777777777777U) != 0777777777U) return 1;
 fail_id=216; if ((unsigned)t27() != 0777777777U) return 1;
 fail_id=217; if ((unsigned)s32(00U) != 00U) return 1;
 fail_id=218; if ((unsigned)r32() != 00U) return 1;
 fail_id=219; if ((unsigned)u32(00U) != 00U) return 1;
 fail_id=220; if ((unsigned)t32() != 00U) return 1;
 fail_id=221; if ((unsigned)s32(01U) != 01U) return 1;
 fail_id=222; if ((unsigned)r32() != 01U) return 1;
 fail_id=223; if ((unsigned)u32(01U) != 01U) return 1;
 fail_id=224; if ((unsigned)t32() != 01U) return 1;
 fail_id=225; if ((unsigned)s32(020000000000U) != 0760000000000U) return 1;
 fail_id=226; if ((unsigned)r32() != 0760000000000U) return 1;
 fail_id=227; if ((unsigned)u32(020000000000U) != 020000000000U) return 1;
 fail_id=228; if ((unsigned)t32() != 020000000000U) return 1;
 fail_id=229; if ((unsigned)s32(037777777777U) != 0777777777777U) return 1;
 fail_id=230; if ((unsigned)r32() != 0777777777777U) return 1;
 fail_id=231; if ((unsigned)u32(037777777777U) != 037777777777U) return 1;
 fail_id=232; if ((unsigned)t32() != 037777777777U) return 1;
 fail_id=233; if ((unsigned)s32(040000000000U) != 00U) return 1;
 fail_id=234; if ((unsigned)r32() != 00U) return 1;
 fail_id=235; if ((unsigned)u32(040000000000U) != 00U) return 1;
 fail_id=236; if ((unsigned)t32() != 00U) return 1;
 fail_id=237; if ((unsigned)s32(0777777777777U) != 0777777777777U) return 1;
 fail_id=238; if ((unsigned)r32() != 0777777777777U) return 1;
 fail_id=239; if ((unsigned)u32(0777777777777U) != 037777777777U) return 1;
 fail_id=240; if ((unsigned)t32() != 037777777777U) return 1;
 fail_id=241; if ((unsigned)s35(00U) != 00U) return 1;
 fail_id=242; if ((unsigned)r35() != 00U) return 1;
 fail_id=243; if ((unsigned)u35(00U) != 00U) return 1;
 fail_id=244; if ((unsigned)t35() != 00U) return 1;
 fail_id=245; if ((unsigned)s35(01U) != 01U) return 1;
 fail_id=246; if ((unsigned)r35() != 01U) return 1;
 fail_id=247; if ((unsigned)u35(01U) != 01U) return 1;
 fail_id=248; if ((unsigned)t35() != 01U) return 1;
 fail_id=249; if ((unsigned)s35(0200000000000U) != 0600000000000U) return 1;
 fail_id=250; if ((unsigned)r35() != 0600000000000U) return 1;
 fail_id=251; if ((unsigned)u35(0200000000000U) != 0200000000000U) return 1;
 fail_id=252; if ((unsigned)t35() != 0200000000000U) return 1;
 fail_id=253; if ((unsigned)s35(0377777777777U) != 0777777777777U) return 1;
 fail_id=254; if ((unsigned)r35() != 0777777777777U) return 1;
 fail_id=255; if ((unsigned)u35(0377777777777U) != 0377777777777U) return 1;
 fail_id=256; if ((unsigned)t35() != 0377777777777U) return 1;
 fail_id=257; if ((unsigned)s35(0400000000000U) != 00U) return 1;
 fail_id=258; if ((unsigned)r35() != 00U) return 1;
 fail_id=259; if ((unsigned)u35(0400000000000U) != 00U) return 1;
 fail_id=260; if ((unsigned)t35() != 00U) return 1;
 fail_id=261; if ((unsigned)s35(0777777777777U) != 0777777777777U) return 1;
 fail_id=262; if ((unsigned)r35() != 0777777777777U) return 1;
 fail_id=263; if ((unsigned)u35(0777777777777U) != 0377777777777U) return 1;
 fail_id=264; if ((unsigned)t35() != 0377777777777U) return 1;
fail_id=0;return 0;}
