#include <unistd.h>

int save(int fd, const char *data, size_t n)
{
    ssize_t done = write(fd, data, n);
    return done < 0 ? -1 : 0;
}
