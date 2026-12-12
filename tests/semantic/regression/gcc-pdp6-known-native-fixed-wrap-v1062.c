/* Fixed native slots: all in-word advances and Y wrap boundaries. */
typedef unsigned int u16 __attribute__((mode(HI)));
unsigned char *fixed9_0_1(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0331100000000UL); return p + 1; }
unsigned char *fixed9_0_2(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0331100000000UL); return p + 2; }
unsigned char *fixed9_0_3(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0331100000000UL); return p + 3; }
unsigned char *fixed9_1_1(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0221100000000UL); return p + 1; }
unsigned char *fixed9_1_2(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0221100000000UL); return p + 2; }
unsigned char *fixed9_1_3(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0221100000000UL); return p + 3; }
unsigned char *fixed9_2_1(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0111100000000UL); return p + 1; }
unsigned char *fixed9_2_2(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0111100000000UL); return p + 2; }
unsigned char *fixed9_2_3(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0111100000000UL); return p + 3; }
unsigned char *fixed9_3_1(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0001100000000UL); return p + 1; }
unsigned char *fixed9_3_2(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0001100000000UL); return p + 2; }
unsigned char *fixed9_3_3(unsigned long raw, int dummy) { unsigned char *p = (unsigned char *)((raw & 0777777UL) | 0001100000000UL); return p + 3; }
u16 *fixed16_0_1(unsigned long raw, int dummy) { u16 *p = (u16 *)((raw & 0777777UL) | 0242000000000UL); return p + 1; }
u16 *fixed16_1_1(unsigned long raw, int dummy) { u16 *p = (u16 *)((raw & 0777777UL) | 0042000000000UL); return p + 1; }
unsigned short *fixed18_0_1(unsigned long raw, int dummy) { unsigned short *p = (unsigned short *)((raw & 0777777UL) | 0222200000000UL); return p + 1; }
unsigned short *fixed18_1_1(unsigned long raw, int dummy) { unsigned short *p = (unsigned short *)((raw & 0777777UL) | 0002200000000UL); return p + 1; }
