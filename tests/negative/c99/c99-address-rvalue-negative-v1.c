/* An ordinary arithmetic result is not an lvalue. */
int main(void) { int x=1; return &(x+1) != 0; }
