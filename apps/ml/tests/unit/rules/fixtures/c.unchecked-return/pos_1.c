#include <unistd.h>

void save(int fd, const char *data, size_t n)
{
    write(fd, data, n);
}
