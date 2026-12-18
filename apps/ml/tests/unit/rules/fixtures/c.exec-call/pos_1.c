#include <unistd.h>

void launch(const char *program, char *const args[])
{
    execv(program, args);
}
