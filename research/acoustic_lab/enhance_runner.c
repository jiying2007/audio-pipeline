#include "acoustic_enhancer.h"
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc>2 || (argc==2 && strcmp(argv[1],"partitioned"))) return 1;
    acoustic_enhancer *s=enhancer_create(argc==2 ? ECHO_PARTITIONED : ECHO_CORRECTED);
    if (!s) return 1;
    int16_t in[3*ECHO_HOP], out[ECHO_HOP];
    int rc=0;
    for (;;) {
        size_t n=fread(in,1,sizeof(in),stdin);
        if (ferror(stdin)) { rc=1; break; }
        if (!n) break;
        if (n!=sizeof(in) || enhancer_process(s,in,in+ECHO_HOP,in+2*ECHO_HOP,ECHO_HOP,out)) {
            rc=2; break;
        }
        if (fwrite(out,1,sizeof(out),stdout)!=sizeof(out)) { rc=3; break; }
    }
    enhancer_destroy(s);
    return rc ? rc : fflush(stdout)!=0;
}
