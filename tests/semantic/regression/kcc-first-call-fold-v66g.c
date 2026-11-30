/* Exercise the straight-line multi-use parameter lifetime proof. */
volatile int observed;
int sink(int a) { observed = a; return 07123; }
int later(int a,int b) { b += 3; a ^= 1; sink(a); return b+1; }
int lives(int a,int b) { a ^= 1; sink(a); return a+b; }
int nested(int a,int b) { a ^= 1; sink(sink(b)); return a; }
int indirect(int (*fn)(int),int a,int b)
{
    a ^= 1;
    fn(b);
    return a;
}
int initializer(int a,int b)
{
    int x=sink(b);
    a ^= 1;
    sink(a);
    return x+a;
}
int branch(int a,int b)
{
    if (b) a ^= 1;
    sink(a);
    return a;
}
int main(void)
{
    int a,b;
    for(a=-12;a<=12;a++)
        for(b=-3;b<=3;b++) {
            if(later(a,b)!=b+4 || observed!=(a^1)) return 1;
            if(lives(a,b)!=(a^1)+b || observed!=(a^1)) return 2;
            if(nested(a,b)!=(a^1) || observed!=07123) return 3;
            if(indirect(sink,a,b)!=(a^1) || observed!=b) return 4;
            if(initializer(a,b)!=07123+(a^1) || observed!=(a^1)) return 5;
            if(branch(a,b)!=(b?(a^1):a)) return 6;
        }
    return 0;
}
