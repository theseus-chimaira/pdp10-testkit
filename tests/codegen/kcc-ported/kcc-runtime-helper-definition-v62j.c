/* codegen-forbid-regex: "(?im)^\\s*\\.extern\\s+__kcc_floatsisf\\s*$" */
/* codegen-require-symbol: __kcc_floatsisf __kcc_floatsidf __kcc_fixdfsi */
/* Compiler-generated runtime names must not enter the C lexical scope.
 * Explicit declarations before/after conversions share only external
 * assembler linkage; an internal-linkage name remains independent. */
extern float __kcc_floatsisf(int);
static volatile int input = 3;
static volatile double din = 3.0;

float as_float(int n) { return (float)n; }
double as_double(int n) { return (double)n; }
extern int source_api(int);
extern double __kcc_floatsidf(int);

static int __kcc_fixdfsi(double n)
{
    return n == 3.0 ? 19 : 0;
}
int as_int(double n) { return (int)n; }
extern int unused(void);

/* The external definition satisfies the generated single conversion. */
float __kcc_floatsisf(int n)
{
    return n == 3 ? 3.0F : 0.0F;
}
int source_api(int n) { return n; }

int main(void)
{
    if (as_float(input) != 3.0F) return 1;
    if (as_double(input) != 3.0) return 2;
    if (as_int(din) != 3) return 3;
    if (__kcc_fixdfsi(din) != 19) return 4;
    if (source_api(input) != 3) return 5;
    return 0;
}
