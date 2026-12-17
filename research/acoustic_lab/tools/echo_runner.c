#include "acoustic_echo.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
    if (argc!=2) return 1;
    echo_mode mode;
    if (!strcmp(argv[1],"sparse")) mode=ECHO_SPARSE;
    else if (!strcmp(argv[1],"corrected")) mode=ECHO_CORRECTED;
    else if (!strcmp(argv[1],"partitioned")) mode=ECHO_PARTITIONED;
    else return 1;
    acoustic_echo *s=echo_create(mode);
    if (!s) return 1;
    int16_t frame[3*ECHO_HOP];
    double out[2*ECHO_HOP];
    int rc=0;
    for (;;) {
        size_t n=fread(frame,1,sizeof(frame),stdin);
        if (ferror(stdin)) { rc=1; break; }
        if (!n) break;
        if (n!=sizeof(frame) || echo_process(s,frame,frame+ECHO_HOP,frame+2*ECHO_HOP,ECHO_HOP,out)) {
            rc=2; break;
        }
        if (fwrite(out,1,sizeof(out),stdout)!=sizeof(out)) { rc=3; break; }
    }
    echo_stats stats;
    echo_get_stats(s,&stats);
    fprintf(stderr,"{\"bytes\":%zu,\"updates\":%" PRIu64 ",\"accepted\":%" PRIu64
            ",\"rejected\":%" PRIu64 "}\n",echo_mode_bytes(mode),stats.sparse_updates,
            stats.fir_accepted,stats.fir_rejected);
    echo_destroy(s);
    return rc ? rc : fflush(stdout)!=0;
}
