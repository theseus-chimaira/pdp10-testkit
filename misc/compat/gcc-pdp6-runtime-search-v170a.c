/* Canonical nine-bit strings: independent scalar search oracles.
 * Exercise empty strings, prefix and suffix matches, repeated
 * characters, high character bits, and all four byte alignments. */
#include <string.h>

static char a[40], b[16];
static const unsigned int lengths[] = {0, 1, 4, 7, 17};
static const unsigned int needles[] = {0, 1, 4, 7};
volatile unsigned int fail_id;

static int contains(const char *s, unsigned int c)
{
    while (*s) {
        if ((unsigned char)*s++ == c) return 1;
    }
    return 0;
}

static char *find_sub(char *s, const char *p)
{
    char *t;
    const char *q;
    for (;;) {
        t = s;
        q = p;
        while (*q && *t && *q == *t) {
            ++q;
            ++t;
        }
        if (!*q) return s;
        if (!*s) return 0;
        ++s;
    }
}

int main(void)
{
    unsigned int i, j, k, n, m, x, y, span, reject, ni, mi;
    char *s, *p, *first, *last;
    for (i = 0; i < 4; ++i) {
        for (j = 0; j < 4; ++j) {
            s = a + i;
            p = b + j;
            for (ni = 0; ni < sizeof lengths / sizeof lengths[0]; ++ni) {
                n = lengths[ni];
                for (x = 0; x < n; ++x)
                    s[x] = (char)(1U + ((x % 5U) * 97U));
                s[n] = 0;
                for (mi = 0; mi < sizeof needles / sizeof needles[0]; ++mi) {
                    m = needles[mi];
                    for (k = 0; k < 3; ++k) {
                        for (y = 0; y < m; ++y)
                            p[y] = (char)(1U + (((y+k)%5U)*97U));
                        p[m] = 0;
                        if (k == 2 && m) p[m-1] = (char)0777;
                        fail_id = 1;
                        if (strlen(s) != n || strstr(s,p) != find_sub(s,p))
                            return 1;
                        span = reject = 0;
                        while (span < n && contains(p,(unsigned char)s[span]))
                            ++span;
                        while (reject < n && !contains(p,(unsigned char)s[reject]))
                            ++reject;
                        fail_id = 2;
                        if (strspn(s,p) != span || strcspn(s,p) != reject ||
                            strpbrk(s,p) != (reject < n ? s+reject : 0))
                            return 2;
                        fail_id = 3;
                        for (x = 0; x <= 5; ++x) {
                            unsigned int c = x == 5 ? 0U : 1U+x*97U;
                            first = last = 0;
                            for (y = 0; y <= n; ++y)
                                if ((unsigned char)s[y] == c) {
                                    if (!first) first = s+y;
                                    last = s+y;
                                }
                            if (strchr(s,c) != first || strrchr(s,c) != last)
                                return 3;
                        }
                        fail_id = 4;
                        if (strcmp(s,s) || strncmp(s,p,0) ||
                            strncmp(s,s,n+1)) return 4;
                        x = 0;
                        while (s[x] && p[x] && s[x] == p[x]) ++x;
                        if ((strcmp(s,p)>0) != ((unsigned char)s[x]>(unsigned char)p[x]) ||
                            (strcmp(s,p)<0) != ((unsigned char)s[x]<(unsigned char)p[x]))
                            return 5;
                        if (strncmp(s,p,x) != 0 ||
                            (strncmp(s,p,x+1)>0) != ((unsigned char)s[x]>(unsigned char)p[x]) ||
                            (strncmp(s,p,x+1)<0) != ((unsigned char)s[x]<(unsigned char)p[x]))
                            return 6;
                    }
                }
            }
        }
    }
    fail_id = 0;
    return 0;
}
