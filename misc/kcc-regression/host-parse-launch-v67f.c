#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int daimos_parse_relay_v67f;
int daimos_driver_active_v64j;
FILE *daimos_driver_stream_v64j;
char *daimos_parse_manifest_v67f(void) { return getenv("KCC_TEST_MANIFEST"); }
void daimos_driver_cleanup_v64j(void) {}
void daimos_unlink_path(char *p) { unlink(p); }
int daimos_parse_launch_v67f(char *p) {
    char arg[512]; char *v[3];
    snprintf(arg,sizeof(arg),"-J=%s",p);
    v[0]="KPARSE"; v[1]=arg; v[2]=NULL;
    execv(getenv("KCC_TEST_WORKER"),v);
    return 126;
}
int daimos_exec_image(char *p, char **av, unsigned n) {
    (void)p; (void)n;
    execv(getenv("KCC_TEST_FRONTEND"),av);
    return 126;
}
int daimos_exec_kgen(char *p, char *kp, char *out, int opt) {
    FILE *f=fopen(getenv("KCC_TEST_CHAIN"),"w");
    if (!f) return 126;
    fprintf(f,"%s\n%s\n%s\n%d\n",p,kp,out,opt);
    fclose(f);
    return 0;
}
int daimos_exec_kopt(char *p,char *o) { (void)p;(void)o;return 126; }
#ifdef TEST_CPP
extern int kcpp_main_v64j(int,char **);
extern int kcc_parse_one_v67f(char *,char *,char *,char *,int);
int main(int argc,char **argv) {
    daimos_parse_relay_v67f = !strcmp(argv[0],"KPARSE");
    if (getenv("KCC_TEST_CHAIN_NORMAL")) {
        int rc=kcpp_main_v64j(argc,argv);
        if (rc) return rc;
        return kcc_parse_one_v67f(getenv("KCC_TEST_KPT"),getenv("KCC_TEST_KIR"),
            getenv("KCC_TEST_KP"),getenv("KCC_TEST_OUT"),0);
    }
    return kcpp_main_v64j(argc,argv);
}
#endif
