/* codegen-kcc-extra: "-Pgnu99" */
/* Wide Boolean fields retain Boolean values and do not damage neighbors. */
struct fields {
    unsigned int left:5;
    _Bool value:9;
    unsigned int right:5;
};
static volatile struct fields fields = { 17, -8, 23 };
int main(void)
{
    if (fields.left != 17 || fields.value != 1 || fields.right != 23)
        return 1;
    fields.value = 0;
    if (fields.value != 0 || fields.left != 17 || fields.right != 23)
        return 2;
    fields.value = 256;
    if (fields.value != 1 || fields.left != 17 || fields.right != 23)
        return 3;
    fields.value ^= 1;
    if (fields.value != 0 || fields.left != 17 || fields.right != 23)
        return 4;
    return 0;
}
