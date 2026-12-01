/* An enclosing prototype remains visible in a nested extern redeclaration. */
int g(void)
{
    extern int f(int);
    { extern int f(); return f(1,2); }
}
