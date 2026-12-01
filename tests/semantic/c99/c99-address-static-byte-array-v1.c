static char a[2][3]={{1,2,3},{4,5,6}};
static short b[2][3]={{7,8,9},{10,11,12}};
static char (*pa)[2][3]=&a;
static short (*pb)[2][3]=&b;
static char (*ra)[3]=&a[1];
static short (*rb)[3]=&b[1];
int main(void) {
    if ((*pa)[0][0]!=1 || (*pa)[1][2]!=6) return 1;
    if ((*pb)[0][0]!=7 || (*pb)[1][2]!=12) return 2;
    if (ra!=&a[1] || rb!=&b[1]) return 3;
    if ((*ra)[2]!=6 || (*rb)[2]!=12) return 4;
    return 0;
}
