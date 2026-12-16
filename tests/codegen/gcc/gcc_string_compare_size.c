/* codegen-require-symbol: strcmp strncmp */
/* codegen-forbid-regex: '(?i)\bmemcmp\b' */

/* A size-optimized target should not replace a small string call with
   a larger memory-comparison member and extra length setup. */
#include <string.h>

int
equal_topic(const char *text)
{
        return strcmp(text, "BRACKET") == 0;
}

int
equal_prefix(const char *text, size_t count)
{
        return strncmp(text, "OPTIONS", count) == 0;
}
