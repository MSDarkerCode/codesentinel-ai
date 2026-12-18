#include <unistd.h>

void launch(char *const args[])
{
    execv("/usr/bin/convert", args);
}
