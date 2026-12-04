/* Isolated RKAIQ loader/capture probe. Caller must release the Android camera HAL first. */
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#include "uAPI2/rk_aiq_user_api2_sysctl.h"

static volatile sig_atomic_t interrupted;
static void interrupt_handler(int sig) { (void)sig; interrupted = 1; }
#define API(name) __typeof__(&rk_aiq_uapi2_sysctl_##name) aiq_##name = dlsym(lib, "rk_aiq_uapi2_sysctl_" #name); \
    if (!aiq_##name) { fprintf(stderr, "Missing API: %s\n", #name); return 1; }

int main(int argc, char **argv) {
    if (argc != 2 && argc != 9) {
        fprintf(stderr, "Usage: %s LIB [SENSOR IQDIR VIDEO OUTPUT WIDTH HEIGHT FRAMES]\n", argv[0]);
        return 2;
    }
    setbuf(stdout, NULL);
    void *lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!lib) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 1; }
    API(preInit); API(init); API(prepare); API(start); API(stop); API(deinit);
    printf("RKAIQ library loaded and required APIs resolved\n");
    if (argc == 2) { dlclose(lib); return 0; }
    int width = atoi(argv[6]), height = atoi(argv[7]), frames = atoi(argv[8]);
    if (width <= 0 || height <= 0 || frames < 1 || frames > 300) return 2;
    signal(SIGTERM, interrupt_handler); signal(SIGINT, interrupt_handler);
    int rc = 1, fd = -1, aiq_started = 0, streaming = 0, buffers = 0, formatted = 0;
    rk_aiq_sys_ctx_t *ctx = NULL;
    void *mem[4] = {0}; size_t length[4] = {0};
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
    struct v4l2_format original = {.type = type}, fmt = {.type = type};
    struct v4l2_requestbuffers req = {.count=4, .type=type, .memory=V4L2_MEMORY_MMAP};
    int result = aiq_preInit(argv[2], RK_AIQ_WORKING_MODE_NORMAL,
                            "ov13850_ZC-OV13850R2A-V1_Largan-50064B31.json");
    printf("preInit=%d\n", result);
    if (result) goto cleanup;
    ctx = aiq_init(argv[2], argv[3], NULL, NULL);
    printf("init=%s\n", ctx ? "ok" : "failed");
    if (!ctx) goto cleanup;
    result = aiq_prepare(ctx, width, height, RK_AIQ_WORKING_MODE_NORMAL);
    printf("prepare=%d\n", result);
    if (result) goto cleanup;
    fd = open(argv[4], O_RDWR | O_NONBLOCK);
    if (fd < 0 || ioctl(fd, VIDIOC_G_FMT, &original)) { perror("open/G_FMT"); goto cleanup; }
    fmt.fmt.pix_mp.width = width; fmt.fmt.pix_mp.height = height;
    fmt.fmt.pix_mp.pixelformat = V4L2_PIX_FMT_NV12;
    fmt.fmt.pix_mp.field = V4L2_FIELD_NONE;
    if (ioctl(fd, VIDIOC_S_FMT, &fmt)) { perror("S_FMT"); goto cleanup; }
    formatted = 1;
    printf("capture=%ux%u fourcc=%08x planes=%u stride=%u size=%u\n",
           fmt.fmt.pix_mp.width, fmt.fmt.pix_mp.height, fmt.fmt.pix_mp.pixelformat,
           fmt.fmt.pix_mp.num_planes, fmt.fmt.pix_mp.plane_fmt[0].bytesperline,
           fmt.fmt.pix_mp.plane_fmt[0].sizeimage);
    if (fmt.fmt.pix_mp.num_planes != 1 || fmt.fmt.pix_mp.pixelformat != V4L2_PIX_FMT_NV12) goto cleanup;
    if (ioctl(fd, VIDIOC_REQBUFS, &req)) { perror("REQBUFS"); goto cleanup; }
    buffers = 1;
    if (req.count < 2 || req.count > 4) goto cleanup;
    for (unsigned i = 0; i < req.count; ++i) {
        struct v4l2_plane p = {0};
        struct v4l2_buffer b = {.type=type, .memory=V4L2_MEMORY_MMAP, .index=i, .length=1, .m.planes=&p};
        if (ioctl(fd, VIDIOC_QUERYBUF, &b)) { perror("QUERYBUF"); goto cleanup; }
        length[i] = p.length;
        mem[i] = mmap(NULL, p.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, p.m.mem_offset);
        if (mem[i] == MAP_FAILED) { mem[i]=NULL; perror("mmap"); goto cleanup; }
        if (ioctl(fd, VIDIOC_QBUF, &b)) { perror("QBUF"); goto cleanup; }
    }
    result = aiq_start(ctx); printf("start=%d\n", result);
    if (result) goto cleanup;
    aiq_started = 1;
    if (ioctl(fd, VIDIOC_STREAMON, &type)) { perror("STREAMON"); goto cleanup; }
    streaming = 1;
    for (int count = 0; count < frames && !interrupted; ++count) {
        struct pollfd event = {.fd=fd, .events=POLLIN};
        if (poll(&event, 1, 4000) <= 0) { fprintf(stderr,"frame timeout or interrupted\n"); goto cleanup; }
        struct v4l2_plane p = {0};
        struct v4l2_buffer b = {.type=type, .memory=V4L2_MEMORY_MMAP, .length=1, .m.planes=&p};
        if (ioctl(fd, VIDIOC_DQBUF, &b)) { perror("DQBUF"); goto cleanup; }
        if (b.index >= req.count || p.bytesused > length[b.index] || p.data_offset >= p.bytesused) goto cleanup;
        size_t ysize = (size_t)fmt.fmt.pix_mp.plane_fmt[0].bytesperline * fmt.fmt.pix_mp.height;
        if (ysize > p.bytesused - p.data_offset) goto cleanup;
        unsigned char *data = (unsigned char *)mem[b.index] + p.data_offset;
        if (count % 15 == 0 || count == frames - 1) {
            uint64_t sum = 0; unsigned lo = 255, hi = 0; size_t n = 0;
            for (size_t j = 0; j < ysize; j += 97) {
                unsigned v = data[j]; if (v < lo) lo = v; if (v > hi) hi = v; sum += v; ++n;
            }
            printf("frame=%d sequence=%u bytes=%u flags=%x Ymin=%u Ymax=%u Ymean=%.3f\n",
                   count, b.sequence, p.bytesused, b.flags, lo, hi, n ? (double)sum / n : 0);
        }
        if (count == frames - 1) {
            FILE *out = fopen(argv[5], "wb");
            if (!out) { perror("output"); goto cleanup; }
            size_t size = p.bytesused - p.data_offset;
            size_t written = fwrite(data, 1, size, out);
            int close_rc = fclose(out);
            if (written != size || close_rc) goto cleanup;
            rc = 0;
        }
        if (ioctl(fd, VIDIOC_QBUF, &b)) { perror("requeue"); rc=1; goto cleanup; }
    }
cleanup:
    if (streaming && ioctl(fd, VIDIOC_STREAMOFF, &type)) perror("STREAMOFF");
    if (aiq_started) printf("stop=%d\n", aiq_stop(ctx, false));
    for (unsigned i=0; i<4; ++i) if (mem[i]) munmap(mem[i], length[i]);
    if (buffers) { req.count=0; if (ioctl(fd, VIDIOC_REQBUFS, &req)) perror("release buffers"); }
    if (formatted && ioctl(fd, VIDIOC_S_FMT, &original)) perror("restore format");
    if (fd >= 0) close(fd);
    if (ctx) aiq_deinit(ctx);
    dlclose(lib);
    return rc;
}
