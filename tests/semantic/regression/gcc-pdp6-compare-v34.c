/* Boolean results and branches across signed word boundaries.
   Host-computed expected masks, not target comparison expressions. */
volatile unsigned fail_id, __test_exit;
static volatile long mem;
#define NI __attribute__((noinline))
static unsigned NI reg_cmp(long a, long b)
{
    return (a == b) | ((a != b) << 1) | ((a < b) << 2)
        | ((a <= b) << 3) | ((a > b) << 4) | ((a >= b) << 5);
}
static unsigned NI zero_cmp(long a)
{
    return (a == 0) | ((a != 0) << 1) | ((a < 0) << 2)
        | ((a <= 0) << 3) | ((a > 0) << 4) | ((a >= 0) << 5);
}
static unsigned NI mem_cmp(long a)
{
    long b = mem;
    return reg_cmp(a,b);
}
static unsigned NI float_cmp(float a, float b)
{
    return (a == b) | ((a != b) << 1) | ((a < b) << 2)
        | ((a <= b) << 3) | ((a > b) << 4) | ((a >= b) << 5);
}
static unsigned NI float_zero(float a)
{
    return (a == 0.0f) | ((a != 0.0f) << 1) | ((a < 0.0f) << 2)
        | ((a <= 0.0f) << 3) | ((a > 0.0f) << 4) | ((a >= 0.0f) << 5);
}
int main(void)
{
    fail_id = 1; if (zero_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 2; if (reg_cmp((long)0400000000000UL, (long)0400000000000UL) != 41) return 1;
    fail_id = 3; mem = (long)0400000000000UL; if (mem_cmp((long)0400000000000UL) != 41) return 1;
    fail_id = 4; if (reg_cmp((long)0400000000000UL, (long)0400000000001UL) != 14) return 1;
    fail_id = 5; mem = (long)0400000000001UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 6; if (reg_cmp((long)0400000000000UL, (long)0777777000000UL) != 14) return 1;
    fail_id = 7; mem = (long)0777777000000UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 8; if (reg_cmp((long)0400000000000UL, (long)0777777777777UL) != 14) return 1;
    fail_id = 9; mem = (long)0777777777777UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 10; if (reg_cmp((long)0400000000000UL, (long)00UL) != 14) return 1;
    fail_id = 11; mem = (long)00UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 12; if (reg_cmp((long)0400000000000UL, (long)01UL) != 14) return 1;
    fail_id = 13; mem = (long)01UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 14; if (reg_cmp((long)0400000000000UL, (long)0777777UL) != 14) return 1;
    fail_id = 15; mem = (long)0777777UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 16; if (reg_cmp((long)0400000000000UL, (long)01000000UL) != 14) return 1;
    fail_id = 17; mem = (long)01000000UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 18; if (reg_cmp((long)0400000000000UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 19; mem = (long)0377777777777UL; if (mem_cmp((long)0400000000000UL) != 14) return 1;
    fail_id = 20; if (zero_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 21; if (reg_cmp((long)0400000000001UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 22; mem = (long)0400000000000UL; if (mem_cmp((long)0400000000001UL) != 50) return 1;
    fail_id = 23; if (reg_cmp((long)0400000000001UL, (long)0400000000001UL) != 41) return 1;
    fail_id = 24; mem = (long)0400000000001UL; if (mem_cmp((long)0400000000001UL) != 41) return 1;
    fail_id = 25; if (reg_cmp((long)0400000000001UL, (long)0777777000000UL) != 14) return 1;
    fail_id = 26; mem = (long)0777777000000UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 27; if (reg_cmp((long)0400000000001UL, (long)0777777777777UL) != 14) return 1;
    fail_id = 28; mem = (long)0777777777777UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 29; if (reg_cmp((long)0400000000001UL, (long)00UL) != 14) return 1;
    fail_id = 30; mem = (long)00UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 31; if (reg_cmp((long)0400000000001UL, (long)01UL) != 14) return 1;
    fail_id = 32; mem = (long)01UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 33; if (reg_cmp((long)0400000000001UL, (long)0777777UL) != 14) return 1;
    fail_id = 34; mem = (long)0777777UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 35; if (reg_cmp((long)0400000000001UL, (long)01000000UL) != 14) return 1;
    fail_id = 36; mem = (long)01000000UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 37; if (reg_cmp((long)0400000000001UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 38; mem = (long)0377777777777UL; if (mem_cmp((long)0400000000001UL) != 14) return 1;
    fail_id = 39; if (zero_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 40; if (reg_cmp((long)0777777000000UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 41; mem = (long)0400000000000UL; if (mem_cmp((long)0777777000000UL) != 50) return 1;
    fail_id = 42; if (reg_cmp((long)0777777000000UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 43; mem = (long)0400000000001UL; if (mem_cmp((long)0777777000000UL) != 50) return 1;
    fail_id = 44; if (reg_cmp((long)0777777000000UL, (long)0777777000000UL) != 41) return 1;
    fail_id = 45; mem = (long)0777777000000UL; if (mem_cmp((long)0777777000000UL) != 41) return 1;
    fail_id = 46; if (reg_cmp((long)0777777000000UL, (long)0777777777777UL) != 14) return 1;
    fail_id = 47; mem = (long)0777777777777UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 48; if (reg_cmp((long)0777777000000UL, (long)00UL) != 14) return 1;
    fail_id = 49; mem = (long)00UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 50; if (reg_cmp((long)0777777000000UL, (long)01UL) != 14) return 1;
    fail_id = 51; mem = (long)01UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 52; if (reg_cmp((long)0777777000000UL, (long)0777777UL) != 14) return 1;
    fail_id = 53; mem = (long)0777777UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 54; if (reg_cmp((long)0777777000000UL, (long)01000000UL) != 14) return 1;
    fail_id = 55; mem = (long)01000000UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 56; if (reg_cmp((long)0777777000000UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 57; mem = (long)0377777777777UL; if (mem_cmp((long)0777777000000UL) != 14) return 1;
    fail_id = 58; if (zero_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 59; if (reg_cmp((long)0777777777777UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 60; mem = (long)0400000000000UL; if (mem_cmp((long)0777777777777UL) != 50) return 1;
    fail_id = 61; if (reg_cmp((long)0777777777777UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 62; mem = (long)0400000000001UL; if (mem_cmp((long)0777777777777UL) != 50) return 1;
    fail_id = 63; if (reg_cmp((long)0777777777777UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 64; mem = (long)0777777000000UL; if (mem_cmp((long)0777777777777UL) != 50) return 1;
    fail_id = 65; if (reg_cmp((long)0777777777777UL, (long)0777777777777UL) != 41) return 1;
    fail_id = 66; mem = (long)0777777777777UL; if (mem_cmp((long)0777777777777UL) != 41) return 1;
    fail_id = 67; if (reg_cmp((long)0777777777777UL, (long)00UL) != 14) return 1;
    fail_id = 68; mem = (long)00UL; if (mem_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 69; if (reg_cmp((long)0777777777777UL, (long)01UL) != 14) return 1;
    fail_id = 70; mem = (long)01UL; if (mem_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 71; if (reg_cmp((long)0777777777777UL, (long)0777777UL) != 14) return 1;
    fail_id = 72; mem = (long)0777777UL; if (mem_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 73; if (reg_cmp((long)0777777777777UL, (long)01000000UL) != 14) return 1;
    fail_id = 74; mem = (long)01000000UL; if (mem_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 75; if (reg_cmp((long)0777777777777UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 76; mem = (long)0377777777777UL; if (mem_cmp((long)0777777777777UL) != 14) return 1;
    fail_id = 77; if (zero_cmp((long)00UL) != 41) return 1;
    fail_id = 78; if (reg_cmp((long)00UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 79; mem = (long)0400000000000UL; if (mem_cmp((long)00UL) != 50) return 1;
    fail_id = 80; if (reg_cmp((long)00UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 81; mem = (long)0400000000001UL; if (mem_cmp((long)00UL) != 50) return 1;
    fail_id = 82; if (reg_cmp((long)00UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 83; mem = (long)0777777000000UL; if (mem_cmp((long)00UL) != 50) return 1;
    fail_id = 84; if (reg_cmp((long)00UL, (long)0777777777777UL) != 50) return 1;
    fail_id = 85; mem = (long)0777777777777UL; if (mem_cmp((long)00UL) != 50) return 1;
    fail_id = 86; if (reg_cmp((long)00UL, (long)00UL) != 41) return 1;
    fail_id = 87; mem = (long)00UL; if (mem_cmp((long)00UL) != 41) return 1;
    fail_id = 88; if (reg_cmp((long)00UL, (long)01UL) != 14) return 1;
    fail_id = 89; mem = (long)01UL; if (mem_cmp((long)00UL) != 14) return 1;
    fail_id = 90; if (reg_cmp((long)00UL, (long)0777777UL) != 14) return 1;
    fail_id = 91; mem = (long)0777777UL; if (mem_cmp((long)00UL) != 14) return 1;
    fail_id = 92; if (reg_cmp((long)00UL, (long)01000000UL) != 14) return 1;
    fail_id = 93; mem = (long)01000000UL; if (mem_cmp((long)00UL) != 14) return 1;
    fail_id = 94; if (reg_cmp((long)00UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 95; mem = (long)0377777777777UL; if (mem_cmp((long)00UL) != 14) return 1;
    fail_id = 96; if (zero_cmp((long)01UL) != 50) return 1;
    fail_id = 97; if (reg_cmp((long)01UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 98; mem = (long)0400000000000UL; if (mem_cmp((long)01UL) != 50) return 1;
    fail_id = 99; if (reg_cmp((long)01UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 100; mem = (long)0400000000001UL; if (mem_cmp((long)01UL) != 50) return 1;
    fail_id = 101; if (reg_cmp((long)01UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 102; mem = (long)0777777000000UL; if (mem_cmp((long)01UL) != 50) return 1;
    fail_id = 103; if (reg_cmp((long)01UL, (long)0777777777777UL) != 50) return 1;
    fail_id = 104; mem = (long)0777777777777UL; if (mem_cmp((long)01UL) != 50) return 1;
    fail_id = 105; if (reg_cmp((long)01UL, (long)00UL) != 50) return 1;
    fail_id = 106; mem = (long)00UL; if (mem_cmp((long)01UL) != 50) return 1;
    fail_id = 107; if (reg_cmp((long)01UL, (long)01UL) != 41) return 1;
    fail_id = 108; mem = (long)01UL; if (mem_cmp((long)01UL) != 41) return 1;
    fail_id = 109; if (reg_cmp((long)01UL, (long)0777777UL) != 14) return 1;
    fail_id = 110; mem = (long)0777777UL; if (mem_cmp((long)01UL) != 14) return 1;
    fail_id = 111; if (reg_cmp((long)01UL, (long)01000000UL) != 14) return 1;
    fail_id = 112; mem = (long)01000000UL; if (mem_cmp((long)01UL) != 14) return 1;
    fail_id = 113; if (reg_cmp((long)01UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 114; mem = (long)0377777777777UL; if (mem_cmp((long)01UL) != 14) return 1;
    fail_id = 115; if (zero_cmp((long)0777777UL) != 50) return 1;
    fail_id = 116; if (reg_cmp((long)0777777UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 117; mem = (long)0400000000000UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 118; if (reg_cmp((long)0777777UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 119; mem = (long)0400000000001UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 120; if (reg_cmp((long)0777777UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 121; mem = (long)0777777000000UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 122; if (reg_cmp((long)0777777UL, (long)0777777777777UL) != 50) return 1;
    fail_id = 123; mem = (long)0777777777777UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 124; if (reg_cmp((long)0777777UL, (long)00UL) != 50) return 1;
    fail_id = 125; mem = (long)00UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 126; if (reg_cmp((long)0777777UL, (long)01UL) != 50) return 1;
    fail_id = 127; mem = (long)01UL; if (mem_cmp((long)0777777UL) != 50) return 1;
    fail_id = 128; if (reg_cmp((long)0777777UL, (long)0777777UL) != 41) return 1;
    fail_id = 129; mem = (long)0777777UL; if (mem_cmp((long)0777777UL) != 41) return 1;
    fail_id = 130; if (reg_cmp((long)0777777UL, (long)01000000UL) != 14) return 1;
    fail_id = 131; mem = (long)01000000UL; if (mem_cmp((long)0777777UL) != 14) return 1;
    fail_id = 132; if (reg_cmp((long)0777777UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 133; mem = (long)0377777777777UL; if (mem_cmp((long)0777777UL) != 14) return 1;
    fail_id = 134; if (zero_cmp((long)01000000UL) != 50) return 1;
    fail_id = 135; if (reg_cmp((long)01000000UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 136; mem = (long)0400000000000UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 137; if (reg_cmp((long)01000000UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 138; mem = (long)0400000000001UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 139; if (reg_cmp((long)01000000UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 140; mem = (long)0777777000000UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 141; if (reg_cmp((long)01000000UL, (long)0777777777777UL) != 50) return 1;
    fail_id = 142; mem = (long)0777777777777UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 143; if (reg_cmp((long)01000000UL, (long)00UL) != 50) return 1;
    fail_id = 144; mem = (long)00UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 145; if (reg_cmp((long)01000000UL, (long)01UL) != 50) return 1;
    fail_id = 146; mem = (long)01UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 147; if (reg_cmp((long)01000000UL, (long)0777777UL) != 50) return 1;
    fail_id = 148; mem = (long)0777777UL; if (mem_cmp((long)01000000UL) != 50) return 1;
    fail_id = 149; if (reg_cmp((long)01000000UL, (long)01000000UL) != 41) return 1;
    fail_id = 150; mem = (long)01000000UL; if (mem_cmp((long)01000000UL) != 41) return 1;
    fail_id = 151; if (reg_cmp((long)01000000UL, (long)0377777777777UL) != 14) return 1;
    fail_id = 152; mem = (long)0377777777777UL; if (mem_cmp((long)01000000UL) != 14) return 1;
    fail_id = 153; if (zero_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 154; if (reg_cmp((long)0377777777777UL, (long)0400000000000UL) != 50) return 1;
    fail_id = 155; mem = (long)0400000000000UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 156; if (reg_cmp((long)0377777777777UL, (long)0400000000001UL) != 50) return 1;
    fail_id = 157; mem = (long)0400000000001UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 158; if (reg_cmp((long)0377777777777UL, (long)0777777000000UL) != 50) return 1;
    fail_id = 159; mem = (long)0777777000000UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 160; if (reg_cmp((long)0377777777777UL, (long)0777777777777UL) != 50) return 1;
    fail_id = 161; mem = (long)0777777777777UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 162; if (reg_cmp((long)0377777777777UL, (long)00UL) != 50) return 1;
    fail_id = 163; mem = (long)00UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 164; if (reg_cmp((long)0377777777777UL, (long)01UL) != 50) return 1;
    fail_id = 165; mem = (long)01UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 166; if (reg_cmp((long)0377777777777UL, (long)0777777UL) != 50) return 1;
    fail_id = 167; mem = (long)0777777UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 168; if (reg_cmp((long)0377777777777UL, (long)01000000UL) != 50) return 1;
    fail_id = 169; mem = (long)01000000UL; if (mem_cmp((long)0377777777777UL) != 50) return 1;
    fail_id = 170; if (reg_cmp((long)0377777777777UL, (long)0377777777777UL) != 41) return 1;
    fail_id = 171; mem = (long)0377777777777UL; if (mem_cmp((long)0377777777777UL) != 41) return 1;
    fail_id = 172; if (float_zero(-8.0f) != 14) return 1;
    fail_id = 173; if (float_cmp(-8.0f, -8.0f) != 41) return 1;
    fail_id = 174; if (float_cmp(-8.0f, -1.0f) != 14) return 1;
    fail_id = 175; if (float_cmp(-8.0f, 0.0f) != 14) return 1;
    fail_id = 176; if (float_cmp(-8.0f, 1.0f) != 14) return 1;
    fail_id = 177; if (float_cmp(-8.0f, 8.0f) != 14) return 1;
    fail_id = 178; if (float_zero(-1.0f) != 14) return 1;
    fail_id = 179; if (float_cmp(-1.0f, -8.0f) != 50) return 1;
    fail_id = 180; if (float_cmp(-1.0f, -1.0f) != 41) return 1;
    fail_id = 181; if (float_cmp(-1.0f, 0.0f) != 14) return 1;
    fail_id = 182; if (float_cmp(-1.0f, 1.0f) != 14) return 1;
    fail_id = 183; if (float_cmp(-1.0f, 8.0f) != 14) return 1;
    fail_id = 184; if (float_zero(0.0f) != 41) return 1;
    fail_id = 185; if (float_cmp(0.0f, -8.0f) != 50) return 1;
    fail_id = 186; if (float_cmp(0.0f, -1.0f) != 50) return 1;
    fail_id = 187; if (float_cmp(0.0f, 0.0f) != 41) return 1;
    fail_id = 188; if (float_cmp(0.0f, 1.0f) != 14) return 1;
    fail_id = 189; if (float_cmp(0.0f, 8.0f) != 14) return 1;
    fail_id = 190; if (float_zero(1.0f) != 50) return 1;
    fail_id = 191; if (float_cmp(1.0f, -8.0f) != 50) return 1;
    fail_id = 192; if (float_cmp(1.0f, -1.0f) != 50) return 1;
    fail_id = 193; if (float_cmp(1.0f, 0.0f) != 50) return 1;
    fail_id = 194; if (float_cmp(1.0f, 1.0f) != 41) return 1;
    fail_id = 195; if (float_cmp(1.0f, 8.0f) != 14) return 1;
    fail_id = 196; if (float_zero(8.0f) != 50) return 1;
    fail_id = 197; if (float_cmp(8.0f, -8.0f) != 50) return 1;
    fail_id = 198; if (float_cmp(8.0f, -1.0f) != 50) return 1;
    fail_id = 199; if (float_cmp(8.0f, 0.0f) != 50) return 1;
    fail_id = 200; if (float_cmp(8.0f, 1.0f) != 50) return 1;
    fail_id = 201; if (float_cmp(8.0f, 8.0f) != 41) return 1;
    fail_id = 0; return 0;
}
