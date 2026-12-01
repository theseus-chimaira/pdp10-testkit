typedef int F(void);
int f(void) { return ((F){0})(); }
