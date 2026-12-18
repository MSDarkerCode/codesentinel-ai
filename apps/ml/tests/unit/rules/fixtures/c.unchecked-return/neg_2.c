#include <unistd.h>

void best_effort(int fd, const char *data, size_t n)
{
    (void)write(fd, data, n);
}
