/* Require a real backward branch, not a particular loop instruction.
   Conditional JUMP/AOJ/SOJ and AOBJ branches can replace JRST. */
/* codegen-require-regex: '(?ms)^gcc_constant_loop_backedge:[ \t]*\n.*?^(%L[0-9]+):[ \t]*\n.*?^[ \t]*(?:jrst[ \t]+|(?:jump|aoj|soj)(?:l|e|le|a|ge|n|g)[ \t]+[0-7]+[ \t]*,[ \t]*|aobj[pn][ \t]+[0-7]+[ \t]*,[ \t]*)\1[ \t]*(?:;[^\n]*)?\n.*?^[ \t]*popj[ \t]+17,[ \t]*(?:;[^\n]*)?$' */

struct four_words {
        unsigned int count;
        unsigned long words[4];
};

void
gcc_constant_loop_backedge(struct four_words *value)
{
        unsigned int i;

        value->count = 0;
        for (i = 0; i < 4; i++)
                value->words[i] = 0;
}
