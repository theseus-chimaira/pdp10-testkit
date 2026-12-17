/* Copy constant-size BLKmode objects via word, native 9-bit and native
 * 18-bit pointers. Each range crosses a section boundary. The host checks
 * the exact raw source, destination and neighboring guard words. */
#define NI __attribute__((noinline))
struct word_record { unsigned pre:9; unsigned word; unsigned post:9; }
    __attribute__((packed));
struct byte_record { unsigned char data[5]; } __attribute__((packed));
struct half_record { unsigned short data[3]; } __attribute__((packed));
volatile unsigned fail_id;
static void NI word_copy(struct word_record *dst, const struct word_record *src)
{ *dst = *src; }
static void NI byte_copy(struct byte_record *dst, const struct byte_record *src)
{ *dst = *src; }
static void NI half_copy(struct half_record *dst, const struct half_record *src)
{ *dst = *src; }
int main(void)
{
    /* Word-addressed six-byte record. */
    fail_id=1;
    word_copy((struct word_record *)06777777U,
              (const struct word_record *)05777777U);
    /* Global byte selectors 073 (last byte) and 072 (third byte). */
    fail_id=2;
    byte_copy((struct byte_record *)0730007777777U,
              (const struct byte_record *)0720011777777U);
    /* Global halfword selectors 076 (second) and 075 (first). */
    fail_id=3;
    half_copy((struct half_record *)0760013777777U,
              (const struct half_record *)0750015777777U);
    fail_id=0;
    return 0;
}
