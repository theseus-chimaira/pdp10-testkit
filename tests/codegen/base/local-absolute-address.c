/* Compile-only coverage: absolute word addresses and local indexed EAs. */
int local_read(void) { return *(volatile int *)010000; }
void local_write(int value) { *(volatile int *)020000 = value; }
int local_index(volatile int *p) { return p[010000]; }
int local_indexed(int i) { return ((volatile int *)020000)[i]; }
typedef int (*local_fn)(void);
int local_call(void) { return ((local_fn)01000)(); }
