/* Small diagnostic utility: list V4L2 sensor controls or set test pattern. */
#include <errno.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 2 && argc != 3) {
        fprintf(stderr, "usage: %s /dev/v4l-subdevN [test-pattern-0-to-4]\n", argv[0]);
        return 2;
    }
    int fd = open(argv[1], O_RDWR);
    if (fd < 0) { perror("open"); return 1; }
    if (argc == 3) {
        char *end;
        long value = strtol(argv[2], &end, 10);
        if (*end || value < 0 || value > 4) return 2;
        struct v4l2_control c = {.id = V4L2_CID_TEST_PATTERN, .value = value};
        if (ioctl(fd, VIDIOC_S_CTRL, &c)) { perror("set test pattern"); return 1; }
    }
    struct v4l2_queryctrl q = {.id = V4L2_CTRL_FLAG_NEXT_CTRL};
    while (!ioctl(fd, VIDIOC_QUERYCTRL, &q)) {
        struct v4l2_control c = {.id = q.id};
        int rc = ioctl(fd, VIDIOC_G_CTRL, &c);
        printf("0x%08x %s value=%d rc=%d range=%d..%d step=%d default=%d flags=0x%x\n",
            q.id, q.name, c.value, rc, q.minimum, q.maximum, q.step, q.default_value, q.flags);
        q.id |= V4L2_CTRL_FLAG_NEXT_CTRL;
    }
    close(fd);
    return 0;
}
