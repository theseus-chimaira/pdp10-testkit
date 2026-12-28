/* codegen-kcc-policy-only: yes */
/* Direct local symbol addresses must not clobber reserved AC16. */
/* codegen-kcc-opt-require-regex: "(?im)^\\s*subi\\s+[0-7]+,local_symbol_array\\s*$" "(?im)^\\s*cai[a-z]+\\s+[0-7]+,local_symbol_array\\s*$" */
/* codegen-kcc-opt-forbid-regex: "(?im)^\\s*movei\\s+0?16,local_symbol_array\\s*$" */
int local_symbol_array[8];

int local_symbol_delta(int *p)
{
    return p - local_symbol_array;
}

int local_symbol_equal(int *p)
{
    return p == local_symbol_array;
}
