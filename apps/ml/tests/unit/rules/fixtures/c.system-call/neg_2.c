#include <unistd.h>

void run(const char *file)
{
    execl("/bin/cat", "cat", file, (char *)0);
}
