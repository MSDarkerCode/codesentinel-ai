#include <stdlib.h>

/* "monkey" and "keyboard" only contain the letters, they are not the word key */
int monkey_keyboard_delay(void)
{
    return rand() % 100;
}
