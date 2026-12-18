/* Test-framework and macro-wrapped headers: the name sits inside the parentheses. */
#include <check.h>

START_TEST(parses_empty_list)
{
    int count;
    count = 0;
    count = count + 1;
}

DISAS_INSN(add_word)
{
    int reg;
    reg = 1;
    reg = reg + 2;
    return;
}

static int helper(int a)
{
    int b;
    b = a;
    return b;
}
