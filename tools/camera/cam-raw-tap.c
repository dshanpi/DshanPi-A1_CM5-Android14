/* Capture one frame from the CIF diagnostic tap without changing the main graph. */
#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    int fd = open(argv[1], O_RDWR | O_NONBLOCK), rc = 1, streaming = 0;
    void *mem[3] = {0}; size_t len[3] = {0};
    if (fd < 0) { perror("open"); return 1; }
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
    struct v4l2_format fmt = {.type = type};
    if (ioctl(fd, VIDIOC_S_FMT, &fmt)) { perror("S_FMT tap"); goto done; }
    printf("%ux%u fourcc=%c%c%c%c planes=%u stride=%u size=%u\n",
        fmt.fmt.pix_mp.width, fmt.fmt.pix_mp.height,
        fmt.fmt.pix_mp.pixelformat & 255, (fmt.fmt.pix_mp.pixelformat >> 8) & 255,
        (fmt.fmt.pix_mp.pixelformat >> 16) & 255, fmt.fmt.pix_mp.pixelformat >> 24,
        fmt.fmt.pix_mp.num_planes, fmt.fmt.pix_mp.plane_fmt[0].bytesperline,
        fmt.fmt.pix_mp.plane_fmt[0].sizeimage);
    if (fmt.fmt.pix_mp.num_planes != 1) goto done;
    struct v4l2_requestbuffers req = {.count=3, .type=type, .memory=V4L2_MEMORY_MMAP};
    if (ioctl(fd, VIDIOC_REQBUFS, &req)) { perror("REQBUFS"); goto done; }
    if (req.count > 3) goto done;
    for (unsigned i=0; i<req.count; i++) {
        struct v4l2_plane p = {0};
        struct v4l2_buffer b = {.index=i, .type=type, .memory=V4L2_MEMORY_MMAP, .length=1, .m.planes=&p};
        if (ioctl(fd, VIDIOC_QUERYBUF, &b)) { perror("QUERYBUF"); goto done; }
        len[i]=p.length;
        mem[i]=mmap(NULL,p.length,PROT_READ|PROT_WRITE,MAP_SHARED,fd,p.m.mem_offset);
        if (mem[i] == MAP_FAILED) { mem[i]=NULL; perror("mmap"); goto done; }
        if (ioctl(fd, VIDIOC_QBUF, &b)) { perror("QBUF"); goto done; }
    }
    if (ioctl(fd, VIDIOC_STREAMON, &type)) { perror("STREAMON"); goto done; }
    streaming=1;
    struct pollfd pollfd = {.fd=fd, .events=POLLIN};
    if (poll(&pollfd,1,3000) <= 0) { fprintf(stderr,"capture timeout\n"); goto done; }
    struct v4l2_plane p = {0};
    struct v4l2_buffer b = {.type=type,.memory=V4L2_MEMORY_MMAP,.length=1,.m.planes=&p};
    if (ioctl(fd,VIDIOC_DQBUF,&b)) { perror("DQBUF"); goto done; }
    printf("sequence=%u bytesused=%u flags=0x%x\n",b.sequence,p.bytesused,b.flags);
    if (b.index >= req.count || p.bytesused > len[b.index] || !p.bytesused) goto done;
    FILE *f=fopen(argv[2],"wb");
    if (!f) { perror("output"); goto done; }
    if (fwrite(mem[b.index],1,p.bytesused,f) == p.bytesused) rc=0;
    fclose(f);
done:
    if (streaming && ioctl(fd,VIDIOC_STREAMOFF,&type)) perror("STREAMOFF");
    for (unsigned i=0;i<3;i++) if (mem[i]) munmap(mem[i],len[i]);
    close(fd);
    return rc;
}
