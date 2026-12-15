#include <stdio.h>
#include <stdlib.h>
#include "sevc_api.h"

int main(int argc, char **argv) {
    if (argc != 4 || !argv[1][0] || argv[1][1] || argv[1][0]<'A' || argv[1][0]>'C') return 1;
    int nn = argv[1][0]=='C', agc = argv[1][0]!='B';
    U32 n = SEVC_API_MemSizeGet(NULL,16000,!nn,nn,agc);
    S8 *mem = calloc(1,n);
    if (!mem || !n) return 2;
    void *s = SEVC_API_New(NULL,mem,n,16000,!nn,nn,agc);
    if (!s || SEVC_API_FrameSize(s)!=256 || SEVC_API_MicNum(s)!=2 || SEVC_API_WavChan(s)!=3) return 3;
    FILE *in = fopen(argv[2],"rb"), *out = fopen(argv[3],"wb");
    if (!in || !out) return 4;
    S16 *x = SEVC_API_FrameBuffer(s), *y = SEVC_API_FrameOut(s);
    if (!x || !y) return 5;
    size_t bytes;
    while ((bytes=fread(x,1,1536,in))) {
        if (bytes!=1536) return 6;
        SEVC_API_FeedProcess(s);
        if (fwrite(y,2,256,out)!=256) return 7;
    }
    fprintf(stderr,"arena=%u\n",n);
    SEVC_API_Delete(s);
    free(mem);
    return ferror(in) || fclose(out);
}
