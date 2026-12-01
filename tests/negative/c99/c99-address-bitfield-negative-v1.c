/* A bit-field has no addressable C object representation. */
struct bits { unsigned int b:3; };
int main(void) { struct bits x; return &x.b != 0; }
