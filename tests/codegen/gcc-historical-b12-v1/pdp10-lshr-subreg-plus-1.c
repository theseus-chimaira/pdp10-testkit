/* PDP-10 regression: reload must preserve the canonical low word of
   the DImode MUL result used for a logical right shift count.
   Indexed LSH is legal when the index is correctly computed.
   Check the resulting sextet rather than requiring SUBI. */

unsigned long __attribute__((noinline))
pdp10_lshr_subreg_plus_1(unsigned long word, unsigned int index)
{
  unsigned int shift;

  shift = 30U - (index % 6U) * 6U;
  return (word >> shift) & 077UL;
}

static volatile unsigned long input;
static volatile unsigned int index_input;

int
main(void)
{
  static const unsigned long sextet[6] = {01, 023, 045, 067, 010, 076};
  static const unsigned int boundary[5] = {
    0377777777777U, 0400000000000U, 0400000000001U,
    0400000000005U, 0777777777777U
  };
  static const unsigned long expected[5] = {023, 045, 067, 023, 067};
  unsigned int i, residue;

  input = 0012345671076UL;
  residue = 0;
  for (i = 0; i < 256; ++i)
    {
      index_input = i;
      if (pdp10_lshr_subreg_plus_1(input, index_input) != sextet[residue])
        return 1;
      if (++residue == 6)
        residue = 0;
    }

  /* The boundary expectations are independent of the tested modulo
     and shift calculation, including indices with the sign bit set. */
  for (i = 0; i < 5; ++i)
    {
      index_input = boundary[i];
      if (pdp10_lshr_subreg_plus_1(input, index_input) != expected[i])
        return 2;
    }
  return 0;
}
