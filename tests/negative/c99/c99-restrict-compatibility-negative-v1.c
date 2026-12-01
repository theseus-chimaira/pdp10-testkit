/* Nested pointer qualification participates in compatibility. */
extern void f(int *restrict *);
extern void f(int **);
